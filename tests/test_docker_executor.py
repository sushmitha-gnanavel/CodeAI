
import asyncio
from pathlib import Path
from unittest.mock import patch

from app.sandbox.docker_executor import DockerSandboxExecutor
from app.sandbox.executor import SandboxResult
from app.sandbox.policy import SandboxPolicy


def test_missing_project_directory():
    executor = DockerSandboxExecutor(SandboxPolicy())

    result = asyncio.run(
        executor.execute("directory_that_does_not_exist_12345")
    )

    assert result.success is False
    assert result.timed_out is False
    assert "does not exist" in result.stderr


def test_missing_main_file(tmp_path: Path):
    executor = DockerSandboxExecutor(SandboxPolicy())

    result = asyncio.run(executor.execute(str(tmp_path)))

    assert result.success is False
    assert result.timed_out is False
    assert "main.py" in result.stderr


def test_docker_cli_missing(tmp_path: Path):
    (tmp_path / "main.py").write_text(
        'print("hello")',
        encoding="utf-8",
    )

    executor = DockerSandboxExecutor(SandboxPolicy())

    with patch(
        "app.sandbox.docker_executor.shutil.which",
        return_value=None,
    ):
        result = asyncio.run(executor.execute(str(tmp_path)))

    assert result.success is False
    assert "Docker CLI was not found" in result.stderr


def test_successful_execution():
    result = SandboxResult(
        success=True,
        exit_code=0,
        stdout="Hello from the CodeAI sandbox\n",
        stderr="",
        timed_out=False,
    )

    assert result.success is True
    assert result.exit_code == 0
    assert "Hello" in result.stdout
    assert result.timed_out is False


def test_timeout_result():
    result = SandboxResult(
        success=False,
        exit_code=None,
        stdout="",
        stderr="Execution timed out.",
        timed_out=True,
    )

    assert result.success is False
    assert result.timed_out is True
    assert "timed out" in result.stderr


def test_output_limit_result():
    result = SandboxResult(
        success=False,
        exit_code=137,
        stdout="some output",
        stderr="Combined output limit exceeded.",
        timed_out=False,
    )

    assert result.success is False
    assert result.timed_out is False
    assert "output limit" in result.stderr



def test_docker_command_applies_security_limits(tmp_path: Path):
    (tmp_path / "main.py").write_text(
        'print("hello")',
        encoding="utf-8",
    )

    executor = DockerSandboxExecutor(SandboxPolicy())

    with (
        patch(
            "app.sandbox.docker_executor.shutil.which",
            return_value="docker",
        ),
        patch(
            "app.sandbox.docker_executor.subprocess.Popen",
        ) as mock_popen,
        patch(
            "app.sandbox.docker_executor.subprocess.run",
        ),
    ):
        mock_process = mock_popen.return_value
        mock_process.stdout.read.side_effect = [b"hello\n", b""]
        mock_process.stderr.read.side_effect = [b"", b""]
        mock_process.poll.side_effect = [0, 0]
        mock_process.returncode = 0

        result = asyncio.run(executor.execute(str(tmp_path)))

    command = mock_popen.call_args.args[0]

    assert result.success is True
    assert "--network" in command
    assert command[command.index("--network") + 1] == "none"
    assert "--memory" in command
    assert "256m" in command
    assert "--cpus" in command
    assert "0.5" in command
    assert "--pids-limit" in command
    assert "10" in command
    assert "--read-only" in command
    assert "--cap-drop" in command
    assert "ALL" in command
    assert "--security-opt" in command
    assert "no-new-privileges" in command
    assert "--user" in command
    assert "10001:10001" in command

#testing Reject a missing tests directory
def test_execute_tests_missing_directory(tmp_path: Path):
    executor = DockerSandboxExecutor(SandboxPolicy())

    result = asyncio.run(
        executor.execute_tests(str(tmp_path))
    )

    assert result.success is False
    assert "tests directory" in result.stderr
#Test 2: Reject an empty tests directory
def test_execute_tests_no_test_files(tmp_path: Path):
    (tmp_path / "tests").mkdir()

    executor = DockerSandboxExecutor(SandboxPolicy())

    result = asyncio.run(
        executor.execute_tests(str(tmp_path))
    )

    assert result.success is False
    assert "No Python test files" in result.stderr
#Test 3: Verify the Docker test command and security restrictions
def test_execute_tests_uses_secure_docker_command(tmp_path: Path):
    test_dir = tmp_path / "tests"
    test_dir.mkdir()

    (test_dir / "test_sample.py").write_text(
        "import unittest\n"
        "\n"
        "class SampleTest(unittest.TestCase):\n"
        "    def test_example(self):\n"
        "        self.assertEqual(1, 1)\n",
        encoding="utf-8",
    )

    executor = DockerSandboxExecutor(SandboxPolicy())

    with (
        patch(
            "app.sandbox.docker_executor.shutil.which",
            return_value="docker",
        ),
        patch(
            "app.sandbox.docker_executor.subprocess.Popen",
        ) as mock_popen,
        patch(
            "app.sandbox.docker_executor.subprocess.run",
        ),
    ):
        mock_process = mock_popen.return_value
        mock_process.stdout.read.side_effect = [b"OK\n", b""]
        mock_process.stderr.read.side_effect = [b"", b""]
        mock_process.poll.side_effect = [0, 0]
        mock_process.returncode = 0

        result = asyncio.run(
            executor.execute_tests(str(tmp_path))
        )

    command = mock_popen.call_args.args[0]

    assert result.success is True

    assert "unittest" in command
    assert "discover" in command
    assert "/workspace/tests" in command
    assert "test_*.py" in command

    assert "--network" in command
    assert command[command.index("--network") + 1] == "none"

    assert "--read-only" in command
    assert "--cap-drop" in command
    assert "ALL" in command
    assert "--user" in command
    assert "10001:10001" in command
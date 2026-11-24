
import asyncio
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path

from app.sandbox.executor import SandboxExecutor, SandboxResult


class DockerSandboxExecutor(SandboxExecutor):
    """Local-development Docker executor for Python projects."""

    async def execute(self, project_path: str) -> SandboxResult:
     """Execute the project's main.py file."""
     return await asyncio.to_thread(
        self._execute_sync, project_path, False
    )


    async def execute_tests(self, project_path: str) -> SandboxResult:
     """Execute generated unittest files inside the Docker sandbox."""
     return await asyncio.to_thread(
        self._execute_sync, project_path, True
    )

    def _execute_sync(self, project_path: str, run_tests: bool = False,) -> SandboxResult:
        docker = shutil.which("docker")

        if not docker:
            return SandboxResult(
                False, None, "", "Docker CLI was not found.", False
            )

        project = Path(project_path).resolve()

        if not project.is_dir():
            return SandboxResult(
                False, None, "", "Project directory does not exist.", False
            )

        if run_tests:
          test_dir = project / "tests"

          if not test_dir.is_dir():
            return SandboxResult(
              False, None, "", "Project must contain a tests directory.", False
        )

          test_files = list(test_dir.glob("test_*.py"))

          if not test_files:
           return SandboxResult(
              False, None, "", "No Python test files were found.", False
        )

        else:
          if not (project / "main.py").is_file():
            return SandboxResult(
             False, None, "", "Project must contain main.py.", False
        ) 
          
        container_name = f"codeai-job-{uuid.uuid4().hex[:12]}"
        limit = self.policy.max_output_bytes
        timeout = self.policy.timeout_seconds

        # Writes, when enabled, go to a temporary directory only.
        output_dir = None

        if self.policy.allow_filesystem_write:
            output_dir = tempfile.mkdtemp(
                prefix="codeai-sandbox-output-"
            )

        network_mode = (
            "bridge" if self.policy.allow_network else "none"
        )

        command = [
            docker,
            "run",
            "--name", container_name,
            "--network", network_mode,
            "--memory", f"{self.policy.memory_limit_mb}m",
            "--cpus", "0.5",
            "--ulimit",
            f"cpu={self.policy.cpu_limit_seconds}:"
            f"{self.policy.cpu_limit_seconds}",
            "--pids-limit", str(self.policy.max_processes),
            "--read-only",
            "--security-opt", "no-new-privileges",
            "--cap-drop", "ALL",
            "--user", "10001:10001",
            "--mount",
            f"type=bind,source={project},target=/workspace,readonly",
        ]

        # Writable scratch space is opt-in and isolated from project files.
        if output_dir:
            command.extend([
                "--mount",
                f"type=bind,source={output_dir},"
                "target=/workspace-output",
                "--tmpfs",
                "/tmp:rw,noexec,nosuid,size=16m",
            ])

        command.append("codeai-sandbox:local")

        if run_tests:
              command.extend([
        "python",
        "-u",
        "-m",
        "unittest",
        "discover",
        "-s",
        "/workspace/tests",
        "-t",
        "/workspace",
        "-p",
        "test_*.py",
        "-v",
    ])
        else:
            command.extend([
        "python",
        "-u",
        "/workspace/main.py",
    ])

        stdout_data = bytearray()
        stderr_data = bytearray()
        total_output = 0
        output_limited = threading.Event()
        output_lock = threading.Lock()
        timed_out = False
        process = None
        stdout_thread = None
        stderr_thread = None

        def read_stream(stream, destination):
            nonlocal total_output

            try:
                while True:
                    chunk = stream.read(4096)

                    if not chunk:
                        break

                    with output_lock:
                        remaining = max(0, limit - total_output)
                        destination.extend(chunk[:remaining])
                        total_output += min(len(chunk), remaining)

                        if len(chunk) > remaining:
                            output_limited.set()
            except (OSError, ValueError):
                pass
            finally:
                try:
                    stream.close()
                except (OSError, ValueError):
                    pass

        def remove_container():
            try:
                subprocess.run(
                    [docker, "rm", "-f", container_name],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                pass

        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            stdout_thread = threading.Thread(
                target=read_stream,
                args=(process.stdout, stdout_data),
                daemon=True,
            )
            stderr_thread = threading.Thread(
                target=read_stream,
                args=(process.stderr, stderr_data),
                daemon=True,
            )

            stdout_thread.start()
            stderr_thread.start()

            deadline = time.monotonic() + timeout

            while process.poll() is None:
                if output_limited.is_set():
                    break

                if time.monotonic() >= deadline:
                    timed_out = True
                    break

                time.sleep(0.05)

            if timed_out or output_limited.is_set():
                remove_container()

                if process.poll() is None:
                    process.kill()

            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

        except OSError as exc:
            return SandboxResult(
                False, None, "", f"Could not start Docker: {exc}", False
            )

        finally:
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()

            for thread in (stdout_thread, stderr_thread):
                if thread is not None:
                    thread.join(timeout=3)

            remove_container()

            if output_dir:
                shutil.rmtree(output_dir, ignore_errors=True)

        stdout_text = stdout_data.decode("utf-8", errors="replace")
        stderr_text = stderr_data.decode("utf-8", errors="replace")

        if timed_out:
            return SandboxResult(
                False, None, stdout_text,
                "Execution timed out.", True
            )

        if output_limited.is_set():
            return SandboxResult(
                False, process.returncode, stdout_text,
                "Combined output limit exceeded.", False
            )

        return SandboxResult(
            process.returncode == 0,
            process.returncode,
            stdout_text,
            stderr_text,
            False,
        )

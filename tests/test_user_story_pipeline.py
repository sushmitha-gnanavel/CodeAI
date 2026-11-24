
import io
import json
import zipfile
from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.api import generate


class FakeQwenClient:
    async def generate(self, prompt, context):
        return '''**hello.py**

```python
print("Hello from CodeAI")
```'''


class FakeDockerExecutor:
    calls = 0
    result = None

    async def execute_tests(self, project_path):
        type(self).calls += 1

        assert project_path
        assert project_path.endswith("")

        return type(self).result


async def fake_scenario_generation(adapter, user_story, project):
    return {
        "report_type": "user_story_test_scenarios",
        "execution_status": "not_executed",
        "user_story": user_story,
        "scenario_count": 1,
        "scenarios": [
            {
                "scenario_id": "TS001",
                "title": "Check generated project",
                "priority": "high",
                "preconditions": [],
                "steps": ["Run the project"],
                "expected_result": "Project runs successfully",
            }
        ],
    }


async def fake_test_generation(adapter, scenarios, project):
    return {
        "report_type": "generated_test_files",
        "file_count": 1,
        "files": [
            {
                "path": "tests/test_user_story.py",
                "language": "python",
                "content": (
                    "import unittest\n\n"
                    "class TestUserStory(unittest.TestCase):\n"
                    "    def test_example(self):\n"
                    "        self.assertEqual(1 + 1, 2)\n"
                ),
            }
        ],
    }


def configure_mocks(monkeypatch):
    monkeypatch.setattr(
        generate,
        "get_model_adapter",
        lambda: FakeQwenClient(),
    )

    monkeypatch.setattr(
        generate.UserStoryScenarioGenerator,
        "generate",
        fake_scenario_generation,
    )

    monkeypatch.setattr(
        generate.TestGenerator,
        "generate",
        fake_test_generation,
    )

    monkeypatch.setattr(
        generate,
        "DockerSandboxExecutor",
        FakeDockerExecutor,
    )

    FakeDockerExecutor.calls = 0


async def send_request(run_tests):
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        return await client.post(
            "/api/v1/generate",
            data={
                "prompt": "Create a simple Python hello world program",
                "language": "python",
                "need_user_story": "true",
                "run_tests": str(run_tests).lower(),
                "user_story": (
                    "As a user, I want the application "
                    "to display a greeting."
                ),
            },
        )


def read_zip_report(response, report_name):
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        report_path = (
            "generated_project/" + report_name
        )

        assert report_path in archive.namelist()

        return json.loads(
            archive.read(report_path).decode("utf-8")
        )


@pytest.mark.asyncio
async def test_user_story_generates_scenarios_and_tests(monkeypatch):
    configure_mocks(monkeypatch)

    response = await send_request(run_tests=False)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"

    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        names = archive.namelist()

        assert (
            "generated_project/codeai_user_story_report.json"
            in names
        )

        assert (
            "generated_project/codeai_test_generation_report.json"
            in names
        )

        assert (
            "generated_project/tests/test_user_story.py"
            in names
        )

    scenario_report = read_zip_report(
        response,
        "codeai_user_story_report.json",
    )

    assert scenario_report["scenario_count"] == 1

    test_report = read_zip_report(
        response,
        "codeai_test_generation_report.json",
    )

    assert test_report["file_count"] == 1

    # Test execution was disabled.
    assert FakeDockerExecutor.calls == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("success", "exit_code", "expected_status"),
    [
        (True, 0, "passed"),
        (False, 1, "failed"),
    ],
)
async def test_docker_test_execution_report(
    monkeypatch,
    success,
    exit_code,
    expected_status,
):
    configure_mocks(monkeypatch)

    FakeDockerExecutor.result = SimpleNamespace(
        success=success,
        exit_code=exit_code,
        stdout="Test output",
        stderr="",
        timed_out=False,
    )

    response = await send_request(run_tests=True)

    assert response.status_code == 200

    report = read_zip_report(
        response,
        "codeai_test_execution_report.json",
    )

    assert report["execution_status"] == expected_status
    assert report["success"] is success
    assert report["exit_code"] == exit_code

    assert FakeDockerExecutor.calls == 1

import asyncio
import pytest
from app.services import workflow_orchestrator as orchestrator_module
from app.services.workflow_orchestrator import WorkflowOrchestrator
from app.services.workflow_orchestrator import (
    WorkflowOrchestrationError,
)

PROJECT = {
    "files": [
        {
            "path": "main.py",
            "language": "python",
            "content": "def add(a, b):\n    return a + b\n",
        }
    ]
}


class FakeCodeGenerator:

    def __init__(self, model_adapter):
        pass

    async def generate_project(self, **kwargs):
        return {
            "project": {
                "name": "test_project",
                "files": [dict(item) for item in PROJECT["files"]],
            },
            "validation": {"valid": True},
        }


class FakeTestGenerator:

    @classmethod
    async def generate(cls, adapter, scenarios, project):
        return {
            "file_count": 1,
            "files": [
                {
                    "path": "tests/test_add.py",
                    "language": "python",
                    "content": (
                        "import unittest\n"
                        "from main import add\n\n"
                        "class AddTest(unittest.TestCase):\n"
                        "    def test_add(self):\n"
                        "        self.assertEqual(add(2, 3), 5)\n"
                    ),
                }
            ],
        }


def test_generate_python_project_with_tests(monkeypatch):

    monkeypatch.setattr(
        orchestrator_module,
        "WorkflowCodeGenerator",
        FakeCodeGenerator,
    )

    monkeypatch.setattr(
        orchestrator_module,
        "TestGenerator",
        FakeTestGenerator,
    )

    orchestrator = WorkflowOrchestrator(
        model_adapter=object(),
        sandbox_executor=object(),
    )

    result = asyncio.run(
        orchestrator.generate_project(
            requirements="Create an addition program.",
            programming_language="python",
            technology_stack={},
            development_plan={},
            user_stories=[],
            test_scenarios=[{"title": "Test addition"}],
        )
    )

    project_paths = [
        item["path"] for item in result["project"]["files"]
    ]

    assert "main.py" in project_paths
    assert "tests/test_add.py" in project_paths
    assert result["validation"]["valid"] is True
    assert result["reports"]["test_generation"]["execution_status"] == "generated"
    assert result["reports"]["test_generation"]["file_count"] == 1
    assert "codeai_test_generation_report.json" in project_paths


def test_skip_test_generation_for_non_python(monkeypatch):

    monkeypatch.setattr(
        orchestrator_module,
        "WorkflowCodeGenerator",
        FakeCodeGenerator,
    )

    orchestrator = WorkflowOrchestrator(
        model_adapter=object(),
        sandbox_executor=object(),
    )

    result = asyncio.run(
        orchestrator.generate_project(
            requirements="Create a Java project.",
            programming_language="java",
            technology_stack={},
            development_plan={},
            user_stories=[],
            test_scenarios=[],
        )
    )

    assert result["reports"]["test_generation"]["execution_status"] == "skipped"
    assert len(result["project"]["files"]) == 2


class FakeSandboxResult:

    def __init__(self):
        self.success = True
        self.exit_code = 0
        self.stdout = "Execution successful"
        self.stderr = ""
        self.timed_out = False


class FakeSandboxExecutor:

    def __init__(self):
        self.test_calls = 0
        self.execute_calls = 0

    async def execute_tests(self, project_path):
        self.test_calls += 1
        return FakeSandboxResult()

    async def execute(self, project_path):
        self.execute_calls += 1
        return FakeSandboxResult()


def test_run_tests_and_execute_project(monkeypatch):

    monkeypatch.setattr(
        orchestrator_module,
        "WorkflowCodeGenerator",
        FakeCodeGenerator,
    )

    monkeypatch.setattr(
        orchestrator_module,
        "TestGenerator",
        FakeTestGenerator,
    )

    sandbox = FakeSandboxExecutor()

    orchestrator = WorkflowOrchestrator(
        model_adapter=object(),
        sandbox_executor=sandbox,
    )

    result = asyncio.run(
        orchestrator.generate_project(
            requirements="Create an addition program.",
            programming_language="python",
            technology_stack={},
            development_plan={},
            user_stories=[],
            test_scenarios=[{"title": "Test addition"}],
            generate_tests=True,
            run_tests=True,
            execute=True,
        )
    )

    assert sandbox.test_calls == 1
    assert sandbox.execute_calls == 1

    assert result["reports"]["test_execution"]["execution_status"] == "passed"
    assert result["reports"]["execution"]["execution_status"] == "passed"

    project_paths = [
        item["path"] for item in result["project"]["files"]
    ]

    assert "codeai_test_execution_report.json" in project_paths
    assert "codeai_execution_result.json" in project_paths


class FailingTestGenerator:

    @classmethod
    async def generate(cls, adapter, scenarios, project):
        raise orchestrator_module.TestGenerationError(
            "Simulated test generation failure"
        )


def test_test_generation_failure_does_not_stop_project(monkeypatch):

    monkeypatch.setattr(
        orchestrator_module,
        "WorkflowCodeGenerator",
        FakeCodeGenerator,
    )

    monkeypatch.setattr(
        orchestrator_module,
        "TestGenerator",
        FailingTestGenerator,
    )

    orchestrator = WorkflowOrchestrator(
        model_adapter=object(),
        sandbox_executor=object(),
    )

    result = asyncio.run(
        orchestrator.generate_project(
            requirements="Create an addition program.",
            programming_language="python",
            technology_stack={},
            development_plan={},
            user_stories=[],
            test_scenarios=[{"title": "Test addition"}],
        )
    )

    assert result["project"]["files"][0]["path"] == "main.py"
    assert result["reports"]["test_generation"]["execution_status"] == "failed"

    assert any(
        item["path"] == "codeai_test_generation_report.json"
        for item in result["project"]["files"]
    )

def test_reject_path_traversal():

    project = {"files": []}

    with pytest.raises(WorkflowOrchestrationError):
        WorkflowOrchestrator._add_project_file(
            project,
            "../outside.py",
            "malicious content",
            "python",
        )


def test_reject_absolute_path():

    project = {"files": []}

    with pytest.raises(WorkflowOrchestrationError):
        WorkflowOrchestrator._add_project_file(
            project,
            "C:/outside.py",
            "malicious content",
            "python",
        )


def test_reject_duplicate_project_file():

    project = {
        "files": [
            {
                "path": "main.py",
                "language": "python",
                "content": "print('hello')",
            }
        ]
    }

    with pytest.raises(WorkflowOrchestrationError):
        WorkflowOrchestrator._add_project_file(
            project,
            "main.py",
            "print('another file')",
            "python",
        )
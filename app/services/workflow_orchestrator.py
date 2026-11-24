
import json
import tempfile

from pathlib import Path
from typing import Any

from app.ai.model_adapter import ModelAdapter
from app.sandbox.docker_executor import DockerSandboxExecutor
from app.services.project_assembler import (
    ProjectAssembler,
    ProjectAssemblyError,
)
from app.services.test_generator import (
    TestGenerator,
    TestGenerationError,
)
from app.services.workflow_code_generator import (
    WorkflowCodeGenerator,
    WorkflowCodeGenerationError,
)


class WorkflowOrchestrationError(RuntimeError):
    """Raised when the workflow orchestration cannot be completed."""


class WorkflowOrchestrator:
    """
    Coordinates project generation, test generation,
    sandbox execution, and project reports.
    """

    def __init__(
        self,
        model_adapter: ModelAdapter,
        sandbox_executor=None,
    ):
        self.model_adapter = model_adapter
        self.code_generator = WorkflowCodeGenerator(
            model_adapter=model_adapter
        )
        self.sandbox_executor = (
            sandbox_executor or DockerSandboxExecutor()
        )

    @staticmethod
    def _is_python_project(
        programming_language: str,
    ) -> bool:
        normalized = programming_language.strip().lower()

        return normalized in {
            "python",
            "python3",
            "py",
        }

    @staticmethod
    def _add_project_file(
        project: dict[str, Any],
        path: str,
        content: str,
        language: str,
    ) -> None:
        """Add a validated file without allowing duplicate paths."""

        try:
           safe_path = ProjectAssembler._validate_path(path)
        except ProjectAssemblyError as exc:
            raise WorkflowOrchestrationError(
        "Invalid project file path."
          ) from exc

        if not isinstance(content, str):
            raise WorkflowOrchestrationError(
                "Project file content must be text."
            )

        if len(content.encode("utf-8")) > ProjectAssembler.MAX_FILE_SIZE:
            raise WorkflowOrchestrationError(
                "Project file exceeds the maximum allowed size."
            )

        files = project.get("files")

        if not isinstance(files, list):
            raise WorkflowOrchestrationError(
                "Invalid project file structure."
            )

        if any(
            entry.get("path") == safe_path
            for entry in files
            if isinstance(entry, dict)
        ):
            raise WorkflowOrchestrationError(
                f"Duplicate project file path: {safe_path}"
            )

        if len(files) >= ProjectAssembler.MAX_FILES:
            raise WorkflowOrchestrationError(
                "Project exceeds the maximum allowed file count."
            )

        files.append({
            "path": safe_path,
            "language": language,
            "content": content,
        })

    @classmethod
    def _add_json_report(
        cls,
        project: dict[str, Any],
        path: str,
        report: dict[str, Any],
    ) -> None:
        cls._add_project_file(
            project=project,
            path=path,
            content=json.dumps(
                report,
                indent=2,
                ensure_ascii=False,
            ),
            language="json",
        )

    @staticmethod
    def _write_project_to_directory(
        project: dict[str, Any],
        project_path: str,
    ) -> None:
        """Safely write project files into a temporary directory."""

        root = Path(project_path).resolve()
        files = project.get("files")

        if not isinstance(files, list):
            raise WorkflowOrchestrationError(
                "Invalid project file structure."
            )

        for entry in files:
            if not isinstance(entry, dict):
                raise WorkflowOrchestrationError(
                    "Invalid project file entry."
                )

            try:
                relative_path = ProjectAssembler._validate_path(
                entry.get("path")
    )
            except ProjectAssemblyError as exc:
                raise WorkflowOrchestrationError(
                "Invalid project file path."
             ) from exc

            content = entry.get("content")

            if not isinstance(content, str):
                raise WorkflowOrchestrationError(
                    "Project file content must be text."
                )

            destination = root.joinpath(
                *relative_path.split("/")
            ).resolve()

            if root not in destination.parents:
                raise WorkflowOrchestrationError(
                    "Project file path is outside the project directory."
                )

            destination.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            destination.write_text(
                content,
                encoding="utf-8",
            )

    @staticmethod
    def _sandbox_result_report(result) -> dict[str, Any]:
        """Convert a sandbox result into a JSON-compatible report."""

        return {
            "success": result.success,
            "exit_code": result.exit_code,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "timed_out": result.timed_out,
        }

    async def generate_project(
        self,
        requirements: str,
        programming_language: str,
        technology_stack: Any,
        development_plan: Any,
        user_stories: list[dict[str, Any]],
        test_scenarios: list[dict[str, Any]],
        project_name: str = "generated_project",
        generate_tests: bool = True,
        run_tests: bool = False,
        execute: bool = False,
    ) -> dict[str, Any]:
        """Generate a workflow project and optionally generate tests."""

        generated = await self.code_generator.generate_project(
            requirements=requirements,
            programming_language=programming_language,
            technology_stack=technology_stack,
            development_plan=development_plan,
            user_stories=user_stories,
            test_scenarios=test_scenarios,
            project_name=project_name,
        )

        project = generated["project"]
        validation = generated["validation"]

        reports: dict[str, Any] = {
            "test_generation": None,
            "test_execution": None,
            "execution": None,
        }

        is_python = self._is_python_project(
            programming_language
        )

        if generate_tests and is_python:
            try:
                test_report = await TestGenerator.generate(
                    adapter=self.model_adapter,
                    scenarios={
                        "scenarios": test_scenarios,
                    },
                    project=project,
                )

                added_files = []

                for entry in test_report.get("files", []):
                    self._add_project_file(
                        project=project,
                        path=entry["path"],
                        content=entry["content"],
                        language=entry.get("language", "python"),
                    )
                    added_files.append(entry["path"])

                reports["test_generation"] = {
                    "report_type": "workflow_test_generation",
                    "execution_status": "generated",
                    "file_count": len(added_files),
                    "files": added_files,
                }

            except TestGenerationError:
                reports["test_generation"] = {
                    "report_type": "workflow_test_generation",
                    "execution_status": "failed",
                    "file_count": 0,
                    "files": [],
                    "message": "Test generation could not be completed.",
                }

        elif generate_tests:
            reports["test_generation"] = {
                "report_type": "workflow_test_generation",
                "execution_status": "skipped",
                "reason": "Automatic test generation is currently supported only for Python projects.",
            }

        if run_tests and is_python:
            test_files = [
                entry
                for entry in project.get("files", [])
                if isinstance(entry, dict)
                and entry.get("path", "").replace("\\", "/").startswith("tests/")
                and entry.get("path", "").endswith(".py")
                and entry.get("path", "").split("/")[-1].startswith("test_")
            ]

            if not test_files:
                reports["test_execution"] = {
                    "report_type": "workflow_test_execution",
                    "execution_status": "skipped",
                    "message": "No Python test files were found.",
                }
            else:
                try:
                    with tempfile.TemporaryDirectory() as temp_dir:
                        self._write_project_to_directory(
                            project,
                            temp_dir,
                        )

                        tests_init = Path(temp_dir) / "tests" / "__init__.py"
                        tests_init.parent.mkdir(
                            parents=True,
                            exist_ok=True,
                        )
                        tests_init.touch(exist_ok=True)

                        result = await self.sandbox_executor.execute_tests(
                            temp_dir
                        )

                        reports["test_execution"] = {
                            "report_type": "workflow_test_execution",
                            "execution_status": (
                                "passed" if result.success
                                else "timed_out" if result.timed_out
                                else "failed"
                            ),
                            **self._sandbox_result_report(result),
                        }

                except Exception:
                    reports["test_execution"] = {
                        "report_type": "workflow_test_execution",
                        "execution_status": "failed",
                        "message": "Test execution could not be completed.",
                    }

        elif run_tests:
            reports["test_execution"] = {
                "report_type": "workflow_test_execution",
                "execution_status": "skipped",
                "message": "Test execution is currently supported only for Python projects.",
            }

        if execute and is_python:
            has_main = any(
                isinstance(entry, dict)
                and entry.get("path", "").replace("\\", "/") == "main.py"
                for entry in project.get("files", [])
            )

            if not has_main:
                reports["execution"] = {
                    "report_type": "workflow_execution",
                    "execution_status": "skipped",
                    "message": "The project does not contain a root main.py file.",
                }
            else:
                try:
                    with tempfile.TemporaryDirectory() as temp_dir:
                        self._write_project_to_directory(
                            project,
                            temp_dir,
                        )

                        result = await self.sandbox_executor.execute(
                            temp_dir
                        )

                        reports["execution"] = {
                            "report_type": "workflow_execution",
                            "execution_status": (
                                "passed" if result.success
                                else "timed_out" if result.timed_out
                                else "failed"
                            ),
                            **self._sandbox_result_report(result),
                        }

                except Exception:
                    reports["execution"] = {
                        "report_type": "workflow_execution",
                        "execution_status": "failed",
                        "message": "Application execution could not be completed.",
                    }

        elif execute:
            reports["execution"] = {
                "report_type": "workflow_execution",
                "execution_status": "skipped",
                "message": "Application execution is currently supported only for Python projects.",
            }

        report_files = {
            "test_generation": "codeai_test_generation_report.json",
            "test_execution": "codeai_test_execution_report.json",
            "execution": "codeai_execution_result.json",
        }

        for report_key, report_path in report_files.items():
            report = reports.get(report_key)

            if report is not None:
                self._add_json_report(
                    project=project,
                    path=report_path,
                    report=report,
                )
        
        return {
            "project": project,
            "validation": validation,
            "reports": reports,
        }
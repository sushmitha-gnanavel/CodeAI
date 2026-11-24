
import json
from typing import Any

from app.ai.model_adapter import ModelAdapter, ModelGenerationError
from app.services.output_parser import OutputParser, OutputParseError
from app.services.code_block_extractor import (
    CodeBlockExtractor,
    CodeBlockExtractionError,
)
from app.services.generated_code_security import GeneratedCodeSecurity
from app.services.dependency_security import DependencySecurity
from app.services.generated_code_policy import GeneratedCodePolicy
from app.services.project_assembler import (
    ProjectAssembler,
    ProjectAssemblyError,
)


class WorkflowCodeGenerationError(Exception):
    """Raised when workflow project generation or validation fails."""

    def __init__(
        self,
        message: str,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.details = details or {}


class WorkflowCodeGenerator:
    """
    Generates a complete project using an approved workflow plan
    and the existing CodeAI security services.

    This service does not write files to disk or execute generated code.
    """

    
    DEPENDENCY_MANIFESTS = {
        # Python
        "pyproject.toml",
        "pipfile",
        "pipfile.lock",
        "poetry.lock",
        "uv.lock",
        "setup.py",
        "setup.cfg",
        "environment.yml",
        "environment.yaml",

        # JavaScript / TypeScript
        "package.json",
        "package-lock.json",
        "npm-shrinkwrap.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "bun.lock",
        "bun.lockb",

        # Java / Kotlin
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",

        # Rust
        "cargo.toml",
        "cargo.lock",

        # Go
        "go.mod",
        "go.sum",

        # PHP
        "composer.json",
        "composer.lock",

        # Ruby
        "gemfile",
        "gemfile.lock",

        # Dart / Flutter
        "pubspec.yaml",
        "pubspec.lock",

        # .NET / NuGet
        "packages.config",
        "directory.packages.props",
    }

    SUPPORTED_DEPENDENCY_MANIFESTS = {
        "requirements.txt",
        "package.json",
        "pom.xml",
        "packages.config",
        "build.gradle",
        "build.gradle.kts",
    }

    def __init__(self, model_adapter: ModelAdapter):
        self.model_adapter = model_adapter

    @staticmethod
    def _to_plain_data(value: Any) -> Any:
        """Convert Pydantic models and other values into JSON-compatible data."""

        if hasattr(value, "model_dump"):
            return value.model_dump(mode="json")

        return value

    @classmethod
    def _build_prompt(
        cls,
        requirements: str,
        programming_language: str,
        technology_stack: Any,
        development_plan: Any,
        user_stories: Any,
        test_scenarios: Any,
    ) -> str:
        stack_data = cls._to_plain_data(technology_stack)
        plan_data = cls._to_plain_data(development_plan)
        stories_data = cls._to_plain_data(user_stories)
        scenarios_data = cls._to_plain_data(test_scenarios)

        context = {
            "requirements": requirements,
            "programming_language": programming_language,
            "technology_stack": stack_data,
            "approved_development_plan": plan_data,
            "approved_user_stories": stories_data,
            "approved_test_scenarios": scenarios_data,
        }

        return f"""
You are the software development engine of CodeAI.

Generate a complete, runnable software project using the
approved requirements, technology stack, development plan,
user stories, and test scenarios supplied below.

PROJECT CONTEXT:
{json.dumps(context, indent=2, ensure_ascii=False, default=str)}

STRICT IMPLEMENTATION RULES:

1. Follow the approved technology stack exactly.
2. Do not replace explicitly selected technologies.
3. Do not introduce technologies marked as not_required.
4. Do not silently choose technologies that remain unspecified.
5. Follow the approved development plan and architecture.
6. Implement the approved user stories and their acceptance criteria.
7. Implement appropriate input validation and error handling.
8. Include required configuration and dependency manifest files.
9. Include database models, migrations, APIs, and frontend files
   wherever required by the approved plan.
10. Include useful setup and execution instructions in README.md.
11. Include tests where required by the approved test scenarios.
12. Do not include placeholder implementations or pseudocode.
13. Do not include secrets, API keys, or real credentials.
14. Do not omit required project files merely to shorten the response.

OUTPUT FORMAT:

For EVERY generated file, provide its filename on a separate
Markdown line immediately before its fenced code block.

Example:

**src/main.py**
```python
print("Application started")
```

**README.md**
```markdown
# Project
Setup instructions...
```

The filename must include its relative project path where needed.

Do not put multiple files inside one code block.
Do not omit filenames.
Do not generate explanations inside code blocks.
Return all project files in this format.
""".strip()

    @classmethod
    def _find_unsupported_dependency_manifests(
        cls,
        code_blocks: list[dict[str, Any]],
    ) -> list[str]:
        unsupported = []

        for block in code_blocks:
            filename = block.get("filename")

            if not isinstance(filename, str):
                continue

            normalized = filename.replace("\\", "/").lower()
            basename = normalized.rsplit("/", 1)[-1]

            is_dependency_manifest = (
                basename in cls.DEPENDENCY_MANIFESTS
                or basename in cls.SUPPORTED_DEPENDENCY_MANIFESTS
                or basename.startswith("requirements-")
                or basename.endswith((".csproj", ".fsproj"))
            )

            is_supported = (
                basename in cls.SUPPORTED_DEPENDENCY_MANIFESTS
                or basename.endswith(".csproj")
            )

            if is_dependency_manifest and not is_supported:
                unsupported.append(filename)

        return sorted(set(unsupported))

    async def generate_project(
        self,
        *,
        requirements: str,
        programming_language: str,
        technology_stack: Any,
        development_plan: Any,
        user_stories: Any,
        test_scenarios: Any,
        project_name: str = "generated_project",
    ) -> dict[str, Any]:
        """
        Generate, validate, and assemble a complete project.

        Returns the assembled project and validation reports.
        """

        prompt = self._build_prompt(
            requirements=requirements,
            programming_language=programming_language,
            technology_stack=technology_stack,
            development_plan=development_plan,
            user_stories=user_stories,
            test_scenarios=test_scenarios,
        )

        try:
            raw_output = await self.model_adapter.generate(
                prompt,
                context={},
            )

            parsed_output = OutputParser().parse(raw_output)

            extraction_result = CodeBlockExtractor.extract(
                parsed_output
            )

            code_blocks = extraction_result["code_blocks"]

            if not code_blocks:
                raise WorkflowCodeGenerationError(
                    "The model did not generate any project files."
                )

            # Stage 1: Generated code and secret security.
            security_result = GeneratedCodeSecurity.scan(
                code_blocks
            )

            if not security_result["allowed"]:
                raise WorkflowCodeGenerationError(
                    "Generated code failed security validation.",
                    details={
                        "security": security_result,
                    },
                )

            # Stage 2: Dependency security.
            dependency_result = DependencySecurity.scan(
                code_blocks
            )

            if not dependency_result["allowed"]:
                raise WorkflowCodeGenerationError(
                    "Generated dependencies failed security validation.",
                    details={
                        "dependency_security": dependency_result,
                    },
                )

            # Stage 3: Organization coding policies.
            policy_result = GeneratedCodePolicy.check(
                code_blocks
            )

            if not policy_result["allowed"]:
                raise WorkflowCodeGenerationError(
                    "Generated code failed coding-policy validation.",
                    details={
                        "policy": policy_result,
                    },
                )

            # Stage 4: Identify manifests not covered by the
            # current Python-only dependency scanning pipeline.
            unsupported_manifests = (
                self._find_unsupported_dependency_manifests(
                    code_blocks
                )
            )

            dependency_review_required = bool(
                unsupported_manifests
            )

            # Stage 5: Validate paths and assemble project in memory.
            project = ProjectAssembler.assemble(
                code_blocks,
                project_name=project_name,
            )

            return {
                "project": project,
                "validation": {
                    "code_security": security_result,
                    "dependency_security": dependency_result,
                    "coding_policy": policy_result,
                    "dependency_review_required": (
                        dependency_review_required
                    ),
                    "unsupported_dependency_manifests": (
                        unsupported_manifests
                    ),
                },
            }

        except WorkflowCodeGenerationError:
            raise

        except (
            ModelGenerationError,
            OutputParseError,
            CodeBlockExtractionError,
            ProjectAssemblyError,
            ValueError,
        ) as exc:
            raise WorkflowCodeGenerationError(
                f"Workflow project generation failed: {exc}"
            ) from exc

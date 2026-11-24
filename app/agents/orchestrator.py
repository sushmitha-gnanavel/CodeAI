import json
import re
from typing import Any
from pydantic import ValidationError
from app.ai.model_adapter import ModelAdapter, ModelGenerationError
from app.schemas.agent import DevelopmentPlan
from app.schemas.technology_stack import TechnologyStack
class OrchestratorError(Exception):
    pass
class AIOrchestrator:
    """
    Coordinates AI planning for an approved CodeAI workflow.
    """
    MAX_ATTEMPTS = 2

    def __init__(self, adapter: ModelAdapter):
        self.adapter = adapter

    @staticmethod
    def _build_prompt(
        workflow: dict[str, Any],
        stories: list[dict[str, Any]],
        scenarios: list[dict[str, Any]],
    ) -> str:

        planning_context = {
            "workflow": {
                "requirements": workflow["requirements"],
                "programming_language": workflow["programming_language"],
                "approved_technology_stack": workflow.get(
                    "technology_stack"
                ),
            },
            "approved_user_stories": stories,
            "approved_test_scenarios": scenarios,
        }

        return f"""
You are the planning agent of CodeAI.

Create a practical development plan using the supplied approved
technology stack.

PROJECT CONTEXT:
{json.dumps(planning_context, indent=2)}

TECHNOLOGY RULES:

1. The approved technology stack is the source of truth.
2. Never replace an explicit or approved inferred technology.
3. Never introduce a technology marked not_required.
4. Never choose a technology marked unspecified.
5. Do not silently introduce additional frameworks, databases or ORMs.
6. Declare every selected technology in the technology_stack object.
7. The technology_stack object must accurately describe the technologies
   used throughout the development plan.
8. Use the approved architecture.
9. Respect all approved user stories and test scenarios.
10. Do not generate source code.

Return ONLY valid JSON with exactly this structure:

{{
    "project_title": "Project name",
    "project_summary": "Short project summary",
    "architecture": "Description of the architecture",
    "technology_stack": {{
        "backend_language": "Approved backend language or null",
        "backend_framework": "Approved backend framework or null",
        "frontend_framework": "Approved frontend framework or null",
        "frontend_technologies": ["Approved frontend technology"],
        "database": "Approved database or null",
        "orm": "Approved ORM or null",
        "architecture": "Approved architecture or null"
    }},
    "backend_modules": ["module 1"],
    "frontend_modules": ["module 1"],
    "api_endpoints": ["endpoint 1"],
    "database_entities": ["entity 1"],
    "implementation_phases": [
        {{
            "phase": "Phase 1",
            "objective": "Objective",
            "tasks": ["task 1"]
        }}
    ],
    "dependencies": ["dependency 1"],
    "risks": ["risk 1"]
}}

For technologies marked unspecified or not_required, use null.
For frontend_technologies, include only approved named technologies.
"""

    @staticmethod
    def _parse_response(raw_response: str) -> DevelopmentPlan:

        if not isinstance(raw_response, str) or not raw_response.strip():
            raise OrchestratorError(
                "The AI returned an empty development plan."
            )

        cleaned = raw_response.strip()

        cleaned = re.sub(
            r"^```(?:json)?\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(r"\s*```$", "", cleaned)

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            start = cleaned.find("{")
            end = cleaned.rfind("}")

            if start == -1 or end <= start:
                raise OrchestratorError(
                    "The AI did not return a valid JSON development plan."
                )

            try:
                data = json.loads(cleaned[start:end + 1])
            except json.JSONDecodeError as exc:
                raise OrchestratorError(
                    "The AI returned invalid JSON."
                ) from exc

        try:
            return DevelopmentPlan.model_validate(data)
        except ValidationError as exc:
            raise OrchestratorError(
                "The AI development plan did not match the required structure."
            ) from exc

    @staticmethod
    def _normalize(value: str | None) -> str | None:
        if value is None:
            return None

        return " ".join(value.casefold().split())


    @classmethod
    def _canonical_technology(cls, value: str) -> str:
        normalized = cls._normalize(value) or ""

        aliases = {
            "postgres": "postgresql",
            "postgresql": "postgresql",
            "mssql": "sql server",
            "microsoft sql server": "sql server",
            "js": "javascript",
            "node": "node.js",
            "nodejs": "node.js",
            "django orm": "django orm",
            "sqlalchemy": "sqlalchemy",
            "entity framework": "entity framework",
            "ef core": "entity framework",
        }

        return aliases.get(normalized, normalized)

    @classmethod
    def _validate_plan_mentions(
        cls,
        approved_stack_data: dict[str, Any],
        plan: DevelopmentPlan,
    ) -> list[str]:

        approved_stack = TechnologyStack.model_validate(
            approved_stack_data
        ).model_dump(mode="json")

        approved_names = set()

        choices = [
            approved_stack["backend"]["language"],
            approved_stack["backend"]["framework"],
            approved_stack["frontend"]["framework"],
            approved_stack["database"],
            approved_stack["orm"],
            approved_stack["architecture"],
            *approved_stack["frontend"]["technologies"],
        ]

        for choice in choices:
            if choice["source"] in ("explicit", "inferred"):
                approved_names.add(
                    cls._canonical_technology(choice["name"])
                )

        # Common technologies that should not be introduced
        # without being included in the approved stack.
        known_technologies = [
            "Python", "Java", "C#", "JavaScript", "TypeScript",
            "PHP", "Ruby", "Go", "Rust",
            "Django", "Flask", "FastAPI", "Spring Boot",
            "ASP.NET Core", "Express.js", "NestJS",
            "React", "Angular", "Vue.js", "Bootstrap",
            "Next.js", "Nuxt",
            "PostgreSQL", "MySQL", "SQLite", "MongoDB",
            "Microsoft SQL Server", "Oracle Database",
            "Redis",
            "SQLAlchemy", "Django ORM", "Prisma",
            "Sequelize", "Entity Framework", "Hibernate",
        ]

        plan_data = plan.model_dump(mode="json")

        def collect_text(value: Any) -> list[str]:
            if isinstance(value, str):
                return [value]

            if isinstance(value, list):
                return [
                    text
                    for item in value
                    for text in collect_text(item)
                ]

            if isinstance(value, dict):
                return [
                    text
                    for item in value.values()
                    for text in collect_text(item)
                ]

            return []

        combined_text = "\n".join(collect_text(plan_data))
        errors = []

        for technology in known_technologies:
            pattern = (
                r"(?<![A-Za-z0-9])"
                + re.escape(technology)
                + r"(?![A-Za-z0-9])"
            )

            if not re.search(
                pattern,
                combined_text,
                flags=re.IGNORECASE,
            ):
                continue

            canonical = cls._canonical_technology(technology)

            if canonical not in approved_names:
                errors.append(
                    f"The plan mentions unapproved technology "
                    f"'{technology}'. Add it to the approved stack "
                    f"or remove it from the plan."
                )

        return errors



    @classmethod
    def _validate_choice(
        cls,
        label: str,
        approved_choice: dict[str, Any],
        planned_value: str | None,
    ) -> list[str]:

        source = approved_choice["source"]
        approved_name = approved_choice["name"]
        errors = []

        if source in ("explicit", "inferred"):
            if cls._normalize(planned_value) != cls._normalize(
                approved_name
            ):
                errors.append(
                    f"{label} must be '{approved_name}', "
                    f"but the plan declared '{planned_value}'."
                )

        elif planned_value is not None:
            errors.append(
                f"{label} must be null because its approved source "
                f"is '{source}'. The plan declared '{planned_value}'."
            )

        return errors

    @classmethod
    def _validate_technology_stack(
        cls,
        approved_stack_data: dict[str, Any],
        plan: DevelopmentPlan,
    ) -> list[str]:

        try:
            approved_stack = TechnologyStack.model_validate(
                approved_stack_data
            )
        except ValidationError as exc:
            raise OrchestratorError(
                "The workflow contains an invalid approved technology stack."
            ) from exc

        if not approved_stack.approved:
            raise OrchestratorError(
                "The technology stack has not been approved."
            )

        if approved_stack.requires_confirmation:
            raise OrchestratorError(
                "The technology stack still requires confirmation."
            )

        approved = approved_stack.model_dump(mode="json")
        planned = plan.technology_stack.model_dump(mode="json")

        errors = []

        choice_fields = [
            ("Backend language", approved["backend"]["language"],
             planned["backend_language"]),
            ("Backend framework", approved["backend"]["framework"],
             planned["backend_framework"]),
            ("Frontend framework", approved["frontend"]["framework"],
             planned["frontend_framework"]),
            ("Database", approved["database"], planned["database"]),
            ("ORM", approved["orm"], planned["orm"]),
            ("Architecture", approved["architecture"],
             planned["architecture"]),
        ]

        for label, approved_choice, planned_value in choice_fields:
            errors.extend(
                cls._validate_choice(
                    label,
                    approved_choice,
                    planned_value,
                )
            )

        expected_frontend = {
            cls._normalize(item["name"])
            for item in approved["frontend"]["technologies"]
            if item["source"] in ("explicit", "inferred")
        }

        actual_frontend = [
            cls._normalize(item)
            for item in planned["frontend_technologies"]
        ]

        if len(actual_frontend) != len(set(actual_frontend)):
            errors.append(
                "The frontend technology list contains duplicates."
            )

        if set(actual_frontend) != expected_frontend:
            errors.append(
                "Frontend technologies do not match the approved stack. "
                f"Expected: {sorted(expected_frontend)}. "
                f"Received: {sorted(actual_frontend)}."
            )

        return errors

    async def create_development_plan(
        self,
        workflow: dict[str, Any],
        stories: list[dict[str, Any]],
        scenarios: list[dict[str, Any]],
    ) -> DevelopmentPlan:

        if not stories:
            raise OrchestratorError(
                "No approved user stories were supplied."
            )

        if not scenarios:
            raise OrchestratorError(
                "No approved test scenarios were supplied."
            )

        approved_stack = workflow.get("technology_stack")

        if not approved_stack:
            raise OrchestratorError(
                "The workflow has no approved technology stack."
            )

        try:
            validated_stack = TechnologyStack.model_validate(
                approved_stack
            )
        except ValidationError as exc:
            raise OrchestratorError(
                "The workflow contains an invalid approved technology stack."
            ) from exc

        if not validated_stack.approved:
            raise OrchestratorError(
                "The technology stack has not been approved."
            )

        if validated_stack.requires_confirmation:
            raise OrchestratorError(
                "The technology stack still requires confirmation."
            )

        approved_stack = validated_stack.model_dump(mode="json")

        prompt = self._build_prompt(
            workflow=workflow,
            stories=stories,
            scenarios=scenarios,
        )

        last_error = None

        for attempt in range(self.MAX_ATTEMPTS):

            try:
                raw_response = await self.adapter.generate(
                    prompt=prompt,
                    context={},
                )

                development_plan = self._parse_response(raw_response)

                validation_errors = self._validate_technology_stack(
                    approved_stack,
                    development_plan,
                )

                validation_errors.extend(
                    self._validate_plan_mentions(
                        approved_stack,
                        development_plan
                    )
                )

                if not validation_errors:
                    return development_plan

                last_error = "; ".join(validation_errors)

            except OrchestratorError as exc:
                last_error = str(exc)

            except ModelGenerationError as exc:
                raise OrchestratorError(
                    "The AI planning request failed."
                ) from exc

            if attempt < self.MAX_ATTEMPTS - 1:
                prompt += f"""

CORRECTION REQUIRED:

Your previous response failed validation:
{last_error}

Generate the complete development plan again.
Correct every reported problem.
Follow the approved technology stack exactly.
Return only valid JSON using the required structure.
"""

        raise OrchestratorError(
            "The AI could not generate a plan matching the approved "
            f"technology stack after {self.MAX_ATTEMPTS} attempts. "
            f"Validation details: {last_error}"
        )


import asyncio
import json

import pytest

from app.agents.orchestrator import AIOrchestrator, OrchestratorError


def get_approved_stack():
    return {
        "backend": {
            "language": {
                "name": "Python",
                "source": "explicit",
                "reason": "Specified by the user",
            },
            "framework": {
                "name": "Django",
                "source": "inferred",
                "reason": "Suitable backend framework",
            },
        },
        "frontend": {
            "framework": {
                "name": "Bootstrap",
                "source": "inferred",
                "reason": "Suitable frontend framework",
            },
            "technologies": [
                {"name": "HTML", "source": "inferred"},
                {"name": "CSS", "source": "inferred"},
                {"name": "JavaScript", "source": "inferred"},
            ],
        },
        "database": {
            "name": "PostgreSQL",
            "source": "inferred",
        },
        "orm": {
            "name": "Django ORM",
            "source": "inferred",
        },
        "architecture": {
            "name": "MVC",
            "source": "inferred",
        },
        "conflicts": [],
        "clarifications": [],
        "requires_confirmation": False,
        "approved": True,
    }


def get_valid_plan():
    return {
        "project_title": "Student Management System",
        "project_summary": "A student management application.",
        "architecture": "MVC architecture using Django.",
        "technology_stack": {
            "backend_language": "Python",
            "backend_framework": "Django",
            "frontend_framework": "Bootstrap",
            "frontend_technologies": [
                "HTML",
                "CSS",
                "JavaScript",
            ],
            "database": "PostgreSQL",
            "orm": "Django ORM",
            "architecture": "MVC",
        },
        "backend_modules": ["Student management"],
        "frontend_modules": ["Student forms"],
        "api_endpoints": ["/api/students"],
        "database_entities": ["Student"],
        "implementation_phases": [
            {
                "phase": "Phase 1",
                "objective": "Create the project foundation.",
                "tasks": ["Configure Django"],
            }
        ],
        "dependencies": ["Django"],
        "risks": [],
    }


def plan_response(plan):
    return json.dumps(plan)


class FakeModelAdapter:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    async def generate(self, prompt, context=None):
        self.calls.append(prompt)

        if not self.responses:
            raise RuntimeError("No more fake responses configured")

        return self.responses.pop(0)


def get_workflow():
    return {
        "requirements": "Create a student management system.",
        "programming_language": "Python",
        "technology_stack": get_approved_stack(),
    }



def run_plan(adapter, stack=None):
    orchestrator = AIOrchestrator(adapter)

    return asyncio.run(
        orchestrator.create_development_plan(
            workflow={
                **get_workflow(),
                "technology_stack": (
                    stack if stack is not None else get_approved_stack()
                ),
            },
            stories=[{"title": "Manage students"}],
            scenarios=[{"title": "Create a student"}],
        )
    )



def test_valid_plan_matches_approved_stack():
    adapter = FakeModelAdapter([
        plan_response(get_valid_plan())
    ])

    result = run_plan(adapter).model_dump()

    assert result["technology_stack"]["backend_framework"] == "Django"
    assert len(adapter.calls) == 1


def test_incorrect_framework_is_retried():
    incorrect_plan = get_valid_plan()
    incorrect_plan["technology_stack"]["backend_framework"] = "Flask"

    adapter = FakeModelAdapter([
        plan_response(incorrect_plan),
        plan_response(get_valid_plan()),
    ])

    result = run_plan(adapter).model_dump()

    assert result["technology_stack"]["backend_framework"] == "Django"
    assert len(adapter.calls) == 2


def test_unapproved_technology_in_description_is_rejected():
    incorrect_plan = get_valid_plan()
    incorrect_plan["project_summary"] = (
        "A student management application built using Flask."
    )

    adapter = FakeModelAdapter([
        plan_response(incorrect_plan),
        plan_response(incorrect_plan),
    ])

    with pytest.raises(OrchestratorError):
        run_plan(adapter)

    assert len(adapter.calls) == 2


def test_unapproved_stack_fails_without_calling_ai():
    invalid_stack = get_approved_stack()
    invalid_stack["approved"] = False

    adapter = FakeModelAdapter([])

    with pytest.raises(OrchestratorError):
        run_plan(adapter, invalid_stack)

    assert len(adapter.calls) == 0


def test_corrected_response_succeeds_on_second_attempt():
    incorrect_plan = get_valid_plan()
    incorrect_plan["technology_stack"]["database"] = "MySQL"

    adapter = FakeModelAdapter([
        plan_response(incorrect_plan),
        plan_response(get_valid_plan()),
    ])

    result = run_plan(adapter).model_dump()

    assert result["technology_stack"]["database"] == "PostgreSQL"
    assert len(adapter.calls) == 2


import asyncio
import json

import pytest

from app.ai.model_adapter import ModelAdapter
from app.services.user_story_scenarios import (
    UserStoryScenarioError,
    UserStoryScenarioGenerator,
)


VALID_RESPONSE = {
    "scenarios": [
        {
            "scenario_id": "US-TEST-01",
            "title": "Successful login",
            "priority": "high",
            "preconditions": ["A registered user exists"],
            "steps": [
                "Enter valid credentials",
                "Click the login button",
            ],
            "expected_result": "The user reaches the dashboard",
        }
    ]
}


class FakeModelAdapter(ModelAdapter):
    def __init__(self, response):
        self.response = response

    async def generate(self, prompt, context):
        return self.response


PROJECT = {
    "project_name": "generated_project",
    "files": [
        {
            "path": "main.py",
            "language": "python",
            "content": "print('Hello')",
        }
    ],
}


def test_generates_valid_scenarios():
    adapter = FakeModelAdapter(json.dumps(VALID_RESPONSE))

    report = asyncio.run(
        UserStoryScenarioGenerator.generate(
            adapter=adapter,
            user_story="As a user, I want to log in.",
            project=PROJECT,
        )
    )

    assert report["scenario_count"] == 1
    assert report["execution_status"] == "not_executed"
    assert report["scenarios"][0]["scenario_id"] == "US-TEST-01"
    assert report["scenarios"][0]["execution_status"] == "not_executed"


def test_accepts_json_inside_markdown_fence():
    response = "```json\n" + json.dumps(VALID_RESPONSE) + "\n```"
    adapter = FakeModelAdapter(response)

    report = asyncio.run(
        UserStoryScenarioGenerator.generate(
            adapter=adapter,
            user_story="As a user, I want to log in.",
            project=PROJECT,
        )
    )

    assert report["scenario_count"] == 1


def test_rejects_empty_user_story():
    adapter = FakeModelAdapter(json.dumps(VALID_RESPONSE))

    with pytest.raises(UserStoryScenarioError):
        asyncio.run(
            UserStoryScenarioGenerator.generate(
                adapter=adapter,
                user_story="   ",
                project=PROJECT,
            )
        )


def test_rejects_invalid_json():
    adapter = FakeModelAdapter("This is not JSON")

    with pytest.raises(UserStoryScenarioError):
        asyncio.run(
            UserStoryScenarioGenerator.generate(
                adapter=adapter,
                user_story="As a user, I want to log in.",
                project=PROJECT,
            )
        )


def test_rejects_scenario_without_steps():
    invalid_response = {
        "scenarios": [
            {
                **VALID_RESPONSE["scenarios"][0],
                "steps": [],
            }
        ]
    }
    adapter = FakeModelAdapter(json.dumps(invalid_response))

    with pytest.raises(UserStoryScenarioError):
        asyncio.run(
            UserStoryScenarioGenerator.generate(
                adapter=adapter,
                user_story="As a user, I want to log in.",
                project=PROJECT,
            )
        )


def test_rejects_duplicate_scenario_ids():
    scenario = VALID_RESPONSE["scenarios"][0]
    duplicate_response = {
        "scenarios": [scenario, scenario]
    }
    adapter = FakeModelAdapter(json.dumps(duplicate_response))

    with pytest.raises(UserStoryScenarioError):
        asyncio.run(
            UserStoryScenarioGenerator.generate(
                adapter=adapter,
                user_story="As a user, I want to log in.",
                project=PROJECT,
            )
        )


def test_rejects_too_many_scenarios():
    scenario = VALID_RESPONSE["scenarios"][0]
    oversized_response = {
        "scenarios": [
            {
                **scenario,
                "scenario_id": f"US-TEST-{index:02d}",
            }
            for index in range(1, 12)
        ]
    }
    adapter = FakeModelAdapter(json.dumps(oversized_response))

    with pytest.raises(UserStoryScenarioError):
        asyncio.run(
            UserStoryScenarioGenerator.generate(
                adapter=adapter,
                user_story="As a user, I want to log in.",
                project=PROJECT,
            )
        )


def test_model_failure_does_not_create_a_report():
    class FailingModelAdapter(ModelAdapter):
        async def generate(self, prompt, context):
            raise RuntimeError("Simulated model failure")

    with pytest.raises(UserStoryScenarioError):
        asyncio.run(
            UserStoryScenarioGenerator.generate(
                adapter=FailingModelAdapter(),
                user_story="As a user, I want to log in.",
                project=PROJECT,
            )
        )

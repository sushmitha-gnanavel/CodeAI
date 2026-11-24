
import asyncio
import json

import pytest

from app.services.test_generator import (
    TestGenerator,
    TestGenerationError as GenerationError,
)


class FakeModelAdapter:

    def __init__(self, response):
        self.response = response

    async def generate(self, prompt, context):
        return self.response


SCENARIOS = {
    "user_story": "A user can add two numbers.",
    "scenarios": [
        {
            "scenario_id": "US-01",
            "title": "Add two numbers",
            "priority": "high",
            "preconditions": [],
            "steps": ["Enter two numbers"],
            "expected_result": "The sum is displayed.",
        }
    ],
}


PROJECT = {
    "files": [
        {
            "path": "main.py",
            "language": "python",
            "content": (
                "def add(a, b):\n"
                "    return a + b\n"
            ),
        }
    ]
}


VALID_TEST_CODE = (
    "import unittest\n"
    "from main import add\n"
    "\n"
    "class AdditionTest(unittest.TestCase):\n"
    "    def test_add(self):\n"
    "        self.assertEqual(add(2, 3), 5)\n"
)


def valid_response():
    return json.dumps({
        "files": [
            {
                "path": "tests/test_user_story.py",
                "content": VALID_TEST_CODE,
            }
        ]
    })


def test_generate_valid_test_file():

    adapter = FakeModelAdapter(valid_response())

    result = asyncio.run(
        TestGenerator.generate(
            adapter,
            SCENARIOS,
            PROJECT,
        )
    )

    assert result["file_count"] == 1
    assert result["files"][0]["path"] == (
        "tests/test_user_story.py"
    )
    assert result["files"][0]["language"] == "python"


def test_reject_invalid_json():

    adapter = FakeModelAdapter("not valid json")

    with pytest.raises(GenerationError):
        asyncio.run(
            TestGenerator.generate(
                adapter,
                SCENARIOS,
                PROJECT,
            )
        )


def test_reject_empty_scenarios():

    adapter = FakeModelAdapter(valid_response())

    with pytest.raises(GenerationError):
        asyncio.run(
            TestGenerator.generate(
                adapter,
                {"scenarios": []},
                PROJECT,
            )
        )


def test_reject_path_traversal():

    with pytest.raises(GenerationError):
        TestGenerator._validate_test_path(
            "tests/../../main.py"
        )


def test_reject_path_outside_tests():

    with pytest.raises(GenerationError):
        TestGenerator._validate_test_path(
            "main.py"
        )


def test_reject_duplicate_test_files():

    response = json.dumps({
        "files": [
            {
                "path": "tests/test_one.py",
                "content": VALID_TEST_CODE,
            },
            {
                "path": "tests/test_one.py",
                "content": VALID_TEST_CODE,
            },
        ]
    })

    adapter = FakeModelAdapter(response)

    with pytest.raises(GenerationError):
        asyncio.run(
            TestGenerator.generate(
                adapter,
                SCENARIOS,
                PROJECT,
            )
        )


def test_reject_existing_project_file():

    project = {
        "files": [
            *PROJECT["files"],
            {
                "path": "tests/test_user_story.py",
                "language": "python",
                "content": "# Existing test",
            },
        ]
    }

    adapter = FakeModelAdapter(valid_response())

    with pytest.raises(GenerationError):
        asyncio.run(
            TestGenerator.generate(
                adapter,
                SCENARIOS,
                project,
            )
        )


def test_reject_unsafe_import():

    unsafe_code = (
        "import unittest\n"
        "import subprocess\n"
        "\n"
        "class UnsafeTest(unittest.TestCase):\n"
        "    def test_example(self):\n"
        "        self.assertEqual(1, 1)\n"
    )

    with pytest.raises(GenerationError):
        TestGenerator._validate_test_code(
            unsafe_code,
            "tests/test_unsafe.py",
        )


def test_reject_test_without_assertion():

    code = (
        "import unittest\n"
        "\n"
        "class EmptyTest(unittest.TestCase):\n"
        "    def test_example(self):\n"
        "        result = 1 + 1\n"
    )

    with pytest.raises(GenerationError):
        TestGenerator._validate_test_code(
            code,
            "tests/test_empty.py",
        )


def test_reject_invalid_python_syntax():

    code = (
        "import unittest\n"
        "\n"
        "class BrokenTest(unittest.TestCase):\n"
        "    def test_example(self)\n"
        "        self.assertEqual(1, 1)\n"
    )

    with pytest.raises(GenerationError):
        TestGenerator._validate_test_code(
            code,
            "tests/test_broken.py",
        )


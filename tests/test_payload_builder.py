from app.services.payload_builder import PayloadBuilder


def test_build_includes_project_context():

    project_context = {
        "project_name": "test_project",
        "file_paths": [
            "requirements.txt",
            "src/app/main.py",
        ],
        "file_count": 2,
        "structure": (
            "├── requirements.txt\n"
            "└── src\n"
            "    └── app\n"
            "        └── main.py"
        ),
    }

    result = PayloadBuilder.build(
        request_id="test-request",
        extracted_content={
            "prompt": "Modify the project",
        },
        uploaded_files=[],
        project_context=project_context,
    )

    assert result["project_context"] == project_context


def test_build_project_context_defaults_to_none():

    result = PayloadBuilder.build(
        request_id="test-request",
        extracted_content={
            "prompt": "Generate code",
        },
        uploaded_files=[],
    )

    assert result["project_context"] is None


def test_existing_project_and_context_are_preserved():

    existing_project = {
        "project_name": "existing_project",
        "files": [
            {
                "path": "app/main.py",
                "language": "python",
                "content": "print('hello')",
            }
        ],
        "file_count": 1,
    }

    project_context = {
        "project_name": "existing_project",
        "file_paths": [
            "app/main.py",
        ],
        "file_count": 1,
        "structure": "└── app\n    └── main.py",
    }

    result = PayloadBuilder.build(
        request_id="test-request",
        extracted_content={
            "prompt": "Modify the project",
        },
        uploaded_files=[],
        existing_project=existing_project,
        project_context=project_context,
    )

    assert result["existing_project"] == existing_project
    assert result["project_context"] == project_context
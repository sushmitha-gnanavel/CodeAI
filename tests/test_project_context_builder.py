from app.services.project_context_builder import ProjectContextBuilder


def test_build_project_context():

    project = {
        "project_name": "test_project",
        "files": [
            {
                "path": "src/app/main.py",
                "language": "python",
                "content": "print('hello')",
            },
            {
                "path": "src/app/utils.py",
                "language": "python",
                "content": "def test(): pass",
            },
            {
                "path": "requirements.txt",
                "language": "text",
                "content": "fastapi",
            },
        ],
        "file_count": 3,
    }

    result = ProjectContextBuilder.build(project)

    assert result["project_name"] == "test_project"
    assert result["file_count"] == 3

    assert result["file_paths"] == [
        "requirements.txt",
        "src/app/main.py",
        "src/app/utils.py",
    ]

    assert "requirements.txt" in result["structure"]
    assert "src" in result["structure"]
    assert "main.py" in result["structure"]
    assert "utils.py" in result["structure"]


def test_build_project_context_normalizes_paths():

    project = {
        "project_name": "test_project",
        "files": [
            {
                "path": "src\\app\\main.py",
                "language": "python",
                "content": "print('hello')",
            }
        ],
    }

    result = ProjectContextBuilder.build(project)

    assert result["file_paths"] == [
        "src/app/main.py"
    ]


def test_empty_project_files_produce_empty_context():

    project = {
        "project_name": "test_project",
        "files": [],
    }

    result = ProjectContextBuilder.build(project)

    assert result["file_count"] == 0
    assert result["file_paths"] == []
    assert result["structure"] == ""

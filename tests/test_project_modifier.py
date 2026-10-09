import pytest

from app.services.project_modifier import (
    ProjectModifier,
    ProjectModificationError,
)


def test_modify_existing_file():
    existing = {
        "project_name": "myapp",
        "files": [
            {
                "path": "app.py",
                "content": 'print("old")',
            },
            {
                "path": "config.py",
                "content": 'DEBUG = True',
            },
        ],
    }

    generated = {
        "project_name": "myapp",
        "files": [
            {
                "path": "app.py",
                "language": "python",
                "content": 'print("new")',
            }
        ],
    }

    result = ProjectModifier.merge(
        existing,
        generated,
    )

    assert result["file_count"] == 2
    assert result["files"][0]["content"] == 'print("new")'


def test_add_new_file():
    existing = {
        "project_name": "myapp",
        "files": [
            {
                "path": "app.py",
                "content": 'print("hello")',
            }
        ],
    }

    generated = {
        "project_name": "myapp",
        "files": [
            {
                "path": "utils.py",
                "language": "python",
                "content": "def hello():\n    pass",
            }
        ],
    }

    result = ProjectModifier.merge(
        existing,
        generated,
    )

    assert result["file_count"] == 2

    paths = {
        file["path"]
        for file in result["files"]
    }

    assert paths == {
        "app.py",
        "utils.py",
    }


def test_preserve_existing_files():
    existing = {
        "project_name": "myapp",
        "files": [
            {
                "path": "app.py",
                "content": "old app",
            },
            {
                "path": "config.py",
                "content": "old config",
            },
        ],
    }

    generated = {
        "project_name": "myapp",
        "files": [
            {
                "path": "app.py",
                "content": "new app",
            }
        ],
    }

    result = ProjectModifier.merge(
        existing,
        generated,
    )

    config = next(
        file
        for file in result["files"]
        if file["path"] == "config.py"
    )

    assert config["content"] == "old config"


def test_duplicate_generated_paths_rejected():
    existing = {
        "project_name": "myapp",
        "files": [],
    }

    generated = {
        "project_name": "myapp",
        "files": [
            {
                "path": "app.py",
                "content": "one",
            },
            {
                "path": "app.py",
                "content": "two",
            },
        ],
    }

    with pytest.raises(ProjectModificationError):
        ProjectModifier.merge(
            existing,
            generated,
        )


def test_empty_generated_project_is_allowed():
    existing = {
        "project_name": "myapp",
        "files": [
            {
                "path": "app.py",
                "content": "print('hello')",
            }
        ],
    }

    generated = {
        "project_name": "myapp",
        "files": [],
    }

    result = ProjectModifier.merge(
        existing,
        generated,
    )

    assert result["file_count"] == 1


@pytest.mark.parametrize(
    "unsafe_path",
    [
        "../evil.py",
        "../../evil.py",
        "app/../../evil.py",
        "/absolute/path.py",
        "C:/evil.py",
        r"C:\evil.py",
    ],
)
def test_unsafe_generated_paths_are_rejected(unsafe_path):
    existing = {
        "project_name": "myapp",
        "files": [],
    }

    generated = {
        "project_name": "myapp",
        "files": [
            {
                "path": unsafe_path,
                "content": "malicious content",
            }
        ],
    }

    with pytest.raises(ProjectModificationError):
        ProjectModifier.merge(
            existing,
            generated,
        )


@pytest.mark.parametrize(
    "unsafe_path",
    [
        "../evil.py",
        "../../evil.py",
        "app/../../evil.py",
        "/absolute/path.py",
        "C:/evil.py",
        r"C:\evil.py",
    ],
)
def test_unsafe_existing_paths_are_rejected(unsafe_path):
    existing = {
        "project_name": "myapp",
        "files": [
            {
                "path": unsafe_path,
                "content": "unsafe content",
            }
        ],
    }

    generated = {
        "project_name": "myapp",
        "files": [],
    }

    with pytest.raises(ProjectModificationError):
        ProjectModifier.merge(
            existing,
            generated,
        )


@pytest.mark.parametrize(
    "safe_path",
    [
        "app/main.py",
        "src/utils.py",
        "README.md",
        "config/settings.py",
    ],
)
def test_safe_paths_are_allowed(safe_path):
    existing = {
        "project_name": "myapp",
        "files": [
            {
                "path": safe_path,
                "content": "safe content",
            }
        ],
    }

    generated = {
        "project_name": "myapp",
        "files": [],
    }

    result = ProjectModifier.merge(
        existing,
        generated,
    )

    assert result["file_count"] == 1
    assert result["files"][0]["path"] == safe_path
import pytest

from app.services.existing_project_builder import (
    ExistingProjectBuilder,
    ExistingProjectBuilderError,
)


def make_archive(files):
    return {
        "filename": "project.zip",
        "extension": ".zip",
        "file_count": len(files),
        "files": files,
    }


def test_build_existing_project():
    archive = make_archive(
        [
            {
                "path": "app/main.py",
                "extension": ".py",
                "size": 20,
                "content": "print('hello')",
            },
            {
                "path": "src/utils.py",
                "extension": ".py",
                "size": 20,
                "content": "def add(a, b):\n    return a + b",
            },
        ]
    )

    project = ExistingProjectBuilder.build(
        archive,
        project_name="my_project",
    )

    assert project["project_name"] == "my_project"
    assert project["file_count"] == 2

    assert project["files"][0] == {
        "path": "app/main.py",
        "language": "python",
        "content": "print('hello')",
    }

    assert project["files"][1]["path"] == "src/utils.py"
    assert project["files"][1]["language"] == "python"


def test_build_supports_multiple_languages():
    archive = make_archive(
        [
            {
                "path": "app/main.py",
                "extension": ".py",
                "content": "print('hello')",
            },
            {
                "path": "src/app.js",
                "extension": ".js",
                "content": "console.log('hello');",
            },
            {
                "path": "src/app.ts",
                "extension": ".ts",
                "content": "const x: number = 1;",
            },
        ]
    )

    project = ExistingProjectBuilder.build(archive)

    languages = [
        file["language"]
        for file in project["files"]
    ]

    assert languages == [
        "python",
        "javascript",
        "typescript",
    ]


def test_empty_archive_files_are_rejected():
    archive = make_archive([])

    with pytest.raises(
        ExistingProjectBuilderError,
        match="no supported source files",
    ):
        ExistingProjectBuilder.build(archive)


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
def test_unsafe_paths_are_rejected(unsafe_path):
    archive = make_archive(
        [
            {
                "path": unsafe_path,
                "extension": ".py",
                "content": "print('evil')",
            }
        ]
    )

    with pytest.raises(ExistingProjectBuilderError):
        ExistingProjectBuilder.build(archive)


@pytest.mark.parametrize(
    "safe_path",
    [
        "app/main.py",
        "src/utils.py",
        "README.md",
        "config/settings.py",
    ],
)
def test_safe_paths_are_accepted(safe_path):
    archive = make_archive(
        [
            {
                "path": safe_path,
                "extension": ".py",
                "content": "print('hello')",
            }
        ]
    )

    project = ExistingProjectBuilder.build(archive)

    assert project["files"][0]["path"] == safe_path


def test_windows_separators_are_normalized():
    archive = make_archive(
        [
            {
                "path": r"src\utils.py",
                "extension": ".py",
                "content": "print('hello')",
            }
        ]
    )

    project = ExistingProjectBuilder.build(archive)

    assert project["files"][0]["path"] == "src/utils.py"


def test_duplicate_paths_are_rejected():
    archive = make_archive(
        [
            {
                "path": "app/main.py",
                "extension": ".py",
                "content": "version 1",
            },
            {
                "path": "app/main.py",
                "extension": ".py",
                "content": "version 2",
            },
        ]
    )

    with pytest.raises(
        ExistingProjectBuilderError,
        match="Duplicate archive file path",
    ):
        ExistingProjectBuilder.build(archive)


def test_project_name_is_preserved():
    archive = make_archive(
        [
            {
                "path": "app/main.py",
                "extension": ".py",
                "content": "print('hello')",
            }
        ]
    )

    project = ExistingProjectBuilder.build(
        archive,
        project_name="existing_app",
    )

    assert project["project_name"] == "existing_app"
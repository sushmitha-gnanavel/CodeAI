from app.services.workflow_code_generator import WorkflowCodeGenerator


def test_supported_dependency_manifests_are_not_flagged():
    filenames = [
        "requirements.txt",
        "package.json",
        "pom.xml",
        "packages.config",
        "Example.csproj",
    ]

    result = WorkflowCodeGenerator._find_unsupported_dependency_manifests([
        {"filename": filename, "code": ""}
        for filename in filenames
    ])

    assert result == []


def test_detects_unhandled_python_manifests():
    filenames = [
        "pyproject.toml",
        "Pipfile",
        "Pipfile.lock",
        "poetry.lock",
        "uv.lock",
        "setup.py",
        "setup.cfg",
        "environment.yml",
    ]

    result = WorkflowCodeGenerator._find_unsupported_dependency_manifests([
        {"filename": filename, "code": ""}
        for filename in filenames
    ])

    assert result == sorted(filenames)


def test_detects_major_unsupported_ecosystem_manifests():
    filenames = [
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "Cargo.toml",
        "Cargo.lock",
        "go.mod",
        "go.sum",
        "composer.json",
        "Gemfile",
        "Gemfile.lock",
        "pubspec.yaml",
        "pubspec.lock",
        "Example.fsproj",
        "Directory.Packages.props",
    ]

    result = WorkflowCodeGenerator._find_unsupported_dependency_manifests([
        {"filename": filename, "code": ""}
        for filename in filenames
    ])

    assert result == sorted(filenames)


def test_detects_requirements_variants():
    filenames = [
        "requirements-dev.txt",
        "requirements-test.txt",
    ]

    result = WorkflowCodeGenerator._find_unsupported_dependency_manifests([
        {"filename": filename, "code": ""}
        for filename in filenames
    ])

    assert result == sorted(filenames)


def test_detects_nested_manifest_paths():
    filenames = [
        "backend/pyproject.toml",
        "services/api/go.mod",
    ]

    result = WorkflowCodeGenerator._find_unsupported_dependency_manifests([
        {"filename": filename, "code": ""}
        for filename in filenames
    ])

    assert result == sorted(filenames)


def test_detects_windows_manifest_paths():
    result = WorkflowCodeGenerator._find_unsupported_dependency_manifests([
        {"filename": "frontend\\package.json", "code": ""},
        {"filename": "backend\\Pipfile", "code": ""},
    ])

    assert result == ["backend\\Pipfile"]


def test_detects_nested_csproj_as_supported():
    result = WorkflowCodeGenerator._find_unsupported_dependency_manifests([
        {"filename": "backend\\Example.csproj", "code": ""}
    ])

    assert result == []


def test_ignores_normal_source_files():
    result = WorkflowCodeGenerator._find_unsupported_dependency_manifests([
        {"filename": "main.py", "code": "print('hello')"},
        {"filename": "src/App.jsx", "code": ""},
        {"filename": "README.md", "code": ""},
    ])

    assert result == []
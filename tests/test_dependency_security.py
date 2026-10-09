from app.services.dependency_security import DependencySecurity


def test_invalid_code_blocks_input():
    try:
        DependencySecurity.scan(None)

        assert False, "Expected ValueError"

    except ValueError as exc:
        assert str(exc) == "Code blocks must be a list"


def test_no_dependencies():
    result = DependencySecurity.scan(
        [
            {
                "filename": "main.py",
                "code": """
print("Hello")
""",
            }
        ]
    )

    assert result["allowed"] is True
    assert result["dependencies"] == []
    assert result["findings"] == []


def test_invalid_requirement_blocks_pipeline():
    result = DependencySecurity.scan(
        [
            {
                "filename": "requirements.txt",
                "code": """
fastapi==0.141.1
this is invalid
""",
            }
        ]
    )

    assert result["allowed"] is False

    assert any(
        finding["rule"] == "invalid_requirement"
        for finding in result["findings"]
    )


def test_hallucinated_package_blocks_pipeline(monkeypatch):
    monkeypatch.setattr(
        "app.services.dependency_security.PackageVerifier.verify",
        lambda dependencies: {
            "allowed": False,
            "findings": [
                {
                    "type": "dependency",
                    "rule": "package_not_found",
                    "severity": "high",
                    "package": "fake-package",
                    "version": "1.0.0",
                }
            ],
        },
    )

    result = DependencySecurity.scan(
        [
            {
                "filename": "requirements.txt",
                "code": """
fake-package==1.0.0
""",
            }
        ]
    )

    assert result["allowed"] is False

    assert any(
        finding["rule"] == "package_not_found"
        for finding in result["findings"]
    )


def test_vulnerable_package_blocks_pipeline(monkeypatch):
    monkeypatch.setattr(
        "app.services.dependency_security.PackageVerifier.verify",
        lambda dependencies: {
            "allowed": True,
            "findings": [],
        },
    )

    monkeypatch.setattr(
        "app.services.dependency_security.VulnerabilityScanner.scan",
        lambda dependencies: {
            "allowed": False,
            "findings": [
                {
                    "type": "vulnerability",
                    "package": "example-package",
                    "version": "1.0.0",
                    "id": "TEST-2026-0001",
                    "summary": "Test vulnerability",
                    "severity": "HIGH",
                }
            ],
        },
    )

    result = DependencySecurity.scan(
        [
            {
                "filename": "requirements.txt",
                "code": """
example-package==1.0.0
""",
            }
        ]
    )

    assert result["allowed"] is False

    assert any(
        finding["type"] == "vulnerability"
        for finding in result["findings"]
    )


def test_safe_dependencies_pass(monkeypatch):
    monkeypatch.setattr(
        "app.services.dependency_security.PackageVerifier.verify",
        lambda dependencies: {
            "allowed": True,
            "findings": [],
        },
    )

    monkeypatch.setattr(
        "app.services.dependency_security.VulnerabilityScanner.scan",
        lambda dependencies: {
            "allowed": True,
            "findings": [],
        },
    )

    result = DependencySecurity.scan(
        [
            {
                "filename": "requirements.txt",
                "code": """
fastapi==0.141.1
uvicorn==0.52.4
""",
            }
        ]
    )

    assert result["allowed"] is True
    assert result["findings"] == []

    assert result["dependencies"] == [
        {
            "name": "fastapi",
            "version": "0.141.1",
        },
        {
            "name": "uvicorn",
            "version": "0.52.4",
        },
    ]
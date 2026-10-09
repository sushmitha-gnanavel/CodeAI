from app.security.package_verifier import PackageVerifier


def test_invalid_dependencies_input():
    try:
        PackageVerifier.verify(None)

        assert False, "Expected ValueError"

    except ValueError as exc:
        assert str(exc) == "Dependencies must be a list"


def test_empty_dependencies():
    result = PackageVerifier.verify([])

    assert result["allowed"] is True
    assert result["findings"] == []


def test_safe_existing_package(monkeypatch):
    monkeypatch.setattr(
        PackageVerifier,
        "_package_version_exists",
        lambda package_name, version: True,
    )

    result = PackageVerifier.verify(
        [
            {
                "name": "fastapi",
                "version": "0.141.1",
            }
        ]
    )

    assert result["allowed"] is True
    assert result["findings"] == []


def test_hallucinated_package(monkeypatch):
    monkeypatch.setattr(
        PackageVerifier,
        "_package_version_exists",
        lambda package_name, version: False,
    )

    result = PackageVerifier.verify(
        [
            {
                "name": "completely-made-up-package",
                "version": "1.0.0",
            }
        ]
    )

    assert result["allowed"] is False
    assert len(result["findings"]) == 1

    finding = result["findings"][0]

    assert finding["type"] == "dependency"
    assert finding["rule"] == "package_not_found"
    assert finding["severity"] == "high"
    assert finding["package"] == "completely-made-up-package"
    assert finding["version"] == "1.0.0"


def test_missing_dependency_fields():
    result = PackageVerifier.verify(
        [
            {
                "name": "fastapi",
            },
            {
                "version": "0.141.1",
            },
            {},
        ]
    )

    assert result["allowed"] is True
    assert result["findings"] == []
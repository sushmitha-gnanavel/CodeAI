from app.security.package_verifier import PackageVerifier

from urllib.error import HTTPError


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


def test_package_not_found_on_http_404(monkeypatch):
    def mock_urlopen(*args, **kwargs):
        raise HTTPError(
            url="https://pypi.org",
            code=404,
            msg="Not Found",
            hdrs=None,
            fp=None,
        )

    monkeypatch.setattr(
        "app.security.package_verifier.urlopen",
        mock_urlopen,
    )

    result = PackageVerifier.verify([
        {
            "name": "missing-package",
            "version": "1.0.0",
        }
    ])

    assert result["allowed"] is False
    assert result["status"] == "blocked"
    assert result["findings"][0]["rule"] == "package_not_found"


def test_package_verification_unavailable_on_server_error(monkeypatch):
    def mock_urlopen(*args, **kwargs):
        raise HTTPError(
            url="https://pypi.org",
            code=503,
            msg="Service Unavailable",
            hdrs=None,
            fp=None,
        )

    monkeypatch.setattr(
        "app.security.package_verifier.urlopen",
        mock_urlopen,
    )

    result = PackageVerifier.verify([
        {
            "name": "fastapi",
            "version": "0.141.1",
        }
    ])

    assert result["allowed"] is False
    assert result["status"] == "incomplete"
    assert (
        result["findings"][0]["rule"]
        == "package_verification_unavailable"
    )


def test_package_verification_unavailable_on_timeout(monkeypatch):
    def mock_urlopen(*args, **kwargs):
        raise TimeoutError("Request timed out")

    monkeypatch.setattr(
        "app.security.package_verifier.urlopen",
        mock_urlopen,
    )

    result = PackageVerifier.verify([
        {
            "name": "fastapi",
            "version": "0.141.1",
        }
    ])

    assert result["allowed"] is False
    assert result["status"] == "incomplete"


def test_safe_existing_npm_package(monkeypatch):
    monkeypatch.setattr(
        PackageVerifier,
        "_npm_package_version_exists",
        lambda package_name, version: True,
    )

    result = PackageVerifier.verify([
        {
            "name": "express",
            "version": "4.18.2",
            "ecosystem": "npm",
        }
    ])

    assert result["allowed"] is True
    assert result["status"] == "verified"
    assert result["findings"] == []


def test_hallucinated_npm_package(monkeypatch):
    monkeypatch.setattr(
        PackageVerifier,
        "_npm_package_version_exists",
        lambda package_name, version: False,
    )

    result = PackageVerifier.verify([
        {
            "name": "missing-npm-package",
            "version": "1.0.0",
            "ecosystem": "npm",
        }
    ])

    assert result["allowed"] is False
    assert result["status"] == "blocked"
    assert result["findings"][0]["rule"] == "package_not_found"


def test_npm_verification_uses_registry_request(monkeypatch):
    import json

    class MockResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def read(self):
            return json.dumps({
                "name": "express",
                "version": "4.18.2",
            }).encode("utf-8")

    captured = {}

    def mock_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        return MockResponse()

    monkeypatch.setattr(
        "app.security.package_verifier.urlopen",
        mock_urlopen,
    )

    result = PackageVerifier._npm_package_version_exists(
        "express",
        "4.18.2",
    )

    assert result is True
    assert captured["url"] == (
        "https://registry.npmjs.org/express/4.18.2"
    )
    assert captured["timeout"] == 10

def test_safe_existing_maven_package(monkeypatch):
    monkeypatch.setattr(
        PackageVerifier,
        "_maven_package_version_exists",
        lambda package_name, version: True,
    )

    result = PackageVerifier.verify([
        {
            "name": "org.springframework:spring-core",
            "version": "6.1.5",
            "ecosystem": "Maven",
        }
    ])

    assert result["allowed"] is True
    assert result["status"] == "verified"
    assert result["findings"] == []

    

def test_hallucinated_maven_package(monkeypatch):
    monkeypatch.setattr(
        PackageVerifier,
        "_maven_package_version_exists",
        lambda package_name, version: False,
    )

    result = PackageVerifier.verify([
        {
            "name": "fake.group:missing-artifact",
            "version": "1.0.0",
            "ecosystem": "Maven",
        }
    ])

    assert result["allowed"] is False
    assert result["status"] == "blocked"
    assert result["findings"][0]["rule"] == "package_not_found"


def test_maven_verification_uses_central_request(monkeypatch):
    import json

    class MockResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def read(self):
            return json.dumps({
                "response": {
                    "numFound": 1,
                    "docs": [
                        {
                            "g": "org.springframework",
                            "a": "spring-core",
                            "v": "6.1.5",
                        }
                    ],
                }
            }).encode("utf-8")

    captured = {}

    def mock_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        return MockResponse()

    monkeypatch.setattr(
        "app.security.package_verifier.urlopen",
        mock_urlopen,
    )

    result = PackageVerifier._maven_package_version_exists(
        "org.springframework:spring-core",
        "6.1.5",
    )

    assert result is True
    assert "search.maven.org/solrsearch/select" in captured["url"]
    assert "g%3Aorg.springframework" in captured["url"]
    assert "a%3Aspring-core" in captured["url"]
    assert "v%3A6.1.5" in captured["url"]
    assert captured["timeout"] == 10

def test_invalid_maven_coordinates():
    result = PackageVerifier._maven_package_version_exists(
        "invalid-coordinate",
        "1.0.0",
    )

    assert result is None


def test_safe_existing_nuget_package(monkeypatch):
    monkeypatch.setattr(
        PackageVerifier,
        "_nuget_package_version_exists",
        lambda package_name, version: True,
    )

    result = PackageVerifier.verify([
        {
            "name": "Newtonsoft.Json",
            "version": "13.0.3",
            "ecosystem": "NuGet",
        }
    ])

    assert result["allowed"] is True
    assert result["status"] == "verified"
    assert result["findings"] == []


def test_hallucinated_nuget_package(monkeypatch):
    monkeypatch.setattr(
        PackageVerifier,
        "_nuget_package_version_exists",
        lambda package_name, version: False,
    )

    result = PackageVerifier.verify([
        {
            "name": "Missing.Package",
            "version": "1.0.0",
            "ecosystem": "NuGet",
        }
    ])

    assert result["allowed"] is False
    assert result["status"] == "blocked"
    assert result["findings"][0]["rule"] == "package_not_found"


def test_nuget_verification_uses_registry_request(monkeypatch):
    import json

    class MockResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def read(self):
            return json.dumps({
                "catalogEntry": {
                    "id": "Newtonsoft.Json",
                    "version": "13.0.3",
                }
            }).encode("utf-8")

    captured = {}

    def mock_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        return MockResponse()

    monkeypatch.setattr(
        "app.security.package_verifier.urlopen",
        mock_urlopen,
    )

    result = PackageVerifier._nuget_package_version_exists(
        "Newtonsoft.Json",
        "13.0.3",
    )

    assert result is True
    assert captured["url"] == (
        "https://api.nuget.org/v3/registration5-gz-semver2/"
        "newtonsoft.json/13.0.3.json"
    )
    assert captured["timeout"] == 10


def test_nuget_verification_handles_invalid_metadata(monkeypatch):
    class MockResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def read(self):
            return b'{"invalid": "metadata"}'

    def mock_urlopen(request, timeout):
        return MockResponse()

    monkeypatch.setattr(
        "app.security.package_verifier.urlopen",
        mock_urlopen,
    )

    result = PackageVerifier._nuget_package_version_exists(
        "Newtonsoft.Json",
        "13.0.3",
    )

    assert result is None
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
            "ecosystem": "PyPI"
        },
        {
            "name": "uvicorn",
            "version": "0.52.4",
            "ecosystem": "PyPI"
        },
    ]



def test_package_verification_unavailable_blocks_pipeline(monkeypatch):
    monkeypatch.setattr(
        "app.services.dependency_security.PackageVerifier.verify",
        lambda dependencies: {
            "allowed": False,
            "status": "incomplete",
            "findings": [
                {
                    "type": "verification",
                    "rule": "package_verification_unavailable",
                    "severity": "medium",
                    "package": "fastapi",
                    "version": "0.141.1",
                }
            ],
        },
    )

    result = DependencySecurity.scan([
        {
            "filename": "requirements.txt",
            "code": "fastapi==0.141.1",
        }
    ])

    assert result["allowed"] is False
    assert result["status"] == "incomplete"
    assert any(
        finding["rule"] == "package_verification_unavailable"
        for finding in result["findings"]
    )


def test_vulnerability_scan_unavailable_blocks_pipeline(monkeypatch):
    monkeypatch.setattr(
        "app.services.dependency_security.PackageVerifier.verify",
        lambda dependencies: {
            "allowed": True,
            "status": "verified",
            "findings": [],
        },
    )

    monkeypatch.setattr(
        "app.services.dependency_security.VulnerabilityScanner.scan",
        lambda dependencies: {
            "allowed": False,
            "status": "incomplete",
            "findings": [
                {
                    "type": "verification",
                    "rule": "vulnerability_scan_unavailable",
                    "severity": "medium",
                    "package": "fastapi",
                    "version": "0.141.1",
                }
            ],
        },
    )

    result = DependencySecurity.scan([
        {
            "filename": "requirements.txt",
            "code": "fastapi==0.141.1",
        }
    ])

    assert result["allowed"] is False
    assert result["status"] == "incomplete"
    assert any(
        finding["rule"] == "vulnerability_scan_unavailable"
        for finding in result["findings"]
    )

def test_npm_dependencies_reach_vulnerability_scanner(monkeypatch):
    captured = {}

    def mock_package_verify(dependencies):
        captured["package_dependencies"] = dependencies

        return {
            "allowed": True,
            "status": "verified",
            "findings": [],
        }

    def mock_vulnerability_scan(dependencies):
        captured["vulnerability_dependencies"] = dependencies

        return {
            "allowed": True,
            "status": "verified",
            "findings": [],
        }

    monkeypatch.setattr(
        "app.services.dependency_security.PackageVerifier.verify",
        mock_package_verify,
    )

    monkeypatch.setattr(
        "app.services.dependency_security.VulnerabilityScanner.scan",
        mock_vulnerability_scan,
    )

    result = DependencySecurity.scan([
        {
            "filename": "package.json",
            "code": """
{
    "dependencies": {
        "express": "4.18.2"
    }
}
""",
        }
    ])

    expected = [
        {
            "name": "express",
            "version": "4.18.2",
            "ecosystem": "npm",
        }
    ]

    assert result["allowed"] is True
    assert result["status"] == "verified"

    assert captured["package_dependencies"] == expected
    assert captured["vulnerability_dependencies"] == expected

def test_maven_dependencies_reach_vulnerability_scanner(monkeypatch):
    captured = {}

    def mock_package_verify(dependencies):
        captured["package_dependencies"] = dependencies

        return {
            "allowed": True,
            "status": "verified",
            "findings": [],
        }

    def mock_vulnerability_scan(dependencies):
        captured["vulnerability_dependencies"] = dependencies

        return {
            "allowed": True,
            "status": "verified",
            "findings": [],
        }

    monkeypatch.setattr(
        "app.services.dependency_security.PackageVerifier.verify",
        mock_package_verify,
    )

    monkeypatch.setattr(
        "app.services.dependency_security.VulnerabilityScanner.scan",
        mock_vulnerability_scan,
    )

    result = DependencySecurity.scan([
        {
            "filename": "pom.xml",
            "code": """
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>demo</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-core</artifactId>
            <version>6.1.5</version>
        </dependency>
    </dependencies>
</project>
""",
        }
    ])

    expected = [
        {
            "name": "org.springframework:spring-core",
            "version": "6.1.5",
            "ecosystem": "Maven",
        }
    ]

    assert result["allowed"] is True
    assert result["status"] == "verified"

    assert captured["package_dependencies"] == expected
    assert captured["vulnerability_dependencies"] == expected

def test_nuget_dependencies_reach_security_scanners(monkeypatch):
    captured = {}

    def mock_package_verify(dependencies):
        captured["package_dependencies"] = dependencies

        return {
            "allowed": True,
            "status": "verified",
            "findings": [],
        }

    def mock_vulnerability_scan(dependencies):
        captured["vulnerability_dependencies"] = dependencies

        return {
            "allowed": True,
            "status": "verified",
            "findings": [],
        }

    monkeypatch.setattr(
        "app.services.dependency_security.PackageVerifier.verify",
        mock_package_verify,
    )

    monkeypatch.setattr(
        "app.services.dependency_security.VulnerabilityScanner.scan",
        mock_vulnerability_scan,
    )

    result = DependencySecurity.scan([
        {
            "filename": "Demo.csproj",
            "code": """
<Project Sdk="Microsoft.NET.Sdk">
    <PropertyGroup>
        <TargetFramework>net10.0</TargetFramework>
    </PropertyGroup>

    <ItemGroup>
        <PackageReference Include="Newtonsoft.Json" Version="13.0.3" />
    </ItemGroup>
</Project>
""",
        }
    ])

    expected = [
        {
            "name": "Newtonsoft.Json",
            "version": "13.0.3",
            "ecosystem": "NuGet",
        }
    ]

    assert result["allowed"] is True
    assert result["status"] == "verified"

    assert captured["package_dependencies"] == expected
    assert captured["vulnerability_dependencies"] == expected
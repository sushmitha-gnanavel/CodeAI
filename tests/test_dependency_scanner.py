from app.security.dependency_scanner import DependencyScanner


def test_extracts_requirements():
    code_blocks = [
        {
            "filename": "requirements.txt",
            "code": """
fastapi==0.141.1
uvicorn==0.52.4
pydantic==2.13.4
""",
        }
    ]

    result = DependencyScanner.scan(code_blocks)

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
        {
            "name": "pydantic",
            "version": "2.13.4",
            "ecosystem": "PyPI"
        },
    ]


def test_ignores_comments_and_empty_lines():
    code_blocks = [
        {
            "filename": "requirements.txt",
            "code": """
# Web framework

fastapi==0.141.1

# Server
uvicorn==0.52.4
""",
        }
    ]

    result = DependencyScanner.scan(code_blocks)

    assert result["allowed"] is True
    assert len(result["dependencies"]) == 2


def test_detects_invalid_requirement():
    code_blocks = [
        {
            "filename": "requirements.txt",
            "code": """
fastapi==0.141.1
this is not a valid requirement
uvicorn==0.52.4
""",
        }
    ]

    result = DependencyScanner.scan(code_blocks)

    assert result["allowed"] is False

    assert any(
        finding["rule"] == "invalid_requirement"
        for finding in result["findings"]
    )


def test_ignores_unsupported_files():
    code_blocks = [
        {
            "filename": "main.py",
            "code": """
import fastapi
print("Hello")
""",
        }
    ]

    result = DependencyScanner.scan(code_blocks)

    assert result["allowed"] is True
    assert result["dependencies"] == []
    assert result["findings"] == []


def test_empty_code_blocks():
    result = DependencyScanner.scan([])

    assert result["allowed"] is True
    assert result["dependencies"] == []
    assert result["findings"] == []


def test_invalid_input_type():
    try:
        DependencyScanner.scan(None)

        assert False, "Expected ValueError"

    except ValueError as exc:
        assert str(exc) == "Code blocks must be a list"


def test_detects_python_ecosystem_for_nested_manifest():
    result = DependencyScanner.scan([
        {
            "filename": "backend/requirements.txt",
            "code": "fastapi==0.141.1",
        }
    ])

    assert result["allowed"] is True
    assert result["dependencies"] == [
        {
            "name": "fastapi",
            "version": "0.141.1",
            "ecosystem": "PyPI",
        }
    ]

def test_extracts_npm_dependencies():
    result = DependencyScanner.scan([
        {
            "filename": "package.json",
            "code": """
{
    "dependencies": {
        "express": "4.18.2"
    },
    "devDependencies": {
        "jest": "29.7.0"
    }
}
""",
        }
    ])

    assert result["allowed"] is True
    assert result["findings"] == []

    assert result["dependencies"] == [
        {
            "name": "express",
            "version": "4.18.2",
            "ecosystem": "npm",
        },
        {
            "name": "jest",
            "version": "29.7.0",
            "ecosystem": "npm",
        },
    ]


def test_detects_unpinned_npm_version():
    result = DependencyScanner.scan([
        {
            "filename": "package.json",
            "code": """
{
    "dependencies": {
        "express": "^4.18.2"
    }
}
""",
        }
    ])

    assert result["allowed"] is False
    assert result["dependencies"] == []

    assert result["findings"][0]["rule"] == (
        "dependency_version_not_pinned"
    )


def test_detects_invalid_package_json():
    result = DependencyScanner.scan([
        {
            "filename": "package.json",
            "code": "{ invalid json }",
        }
    ])

    assert result["allowed"] is False

    assert result["findings"][0]["rule"] == (
        "invalid_dependency_manifest"
    )


def test_detects_nested_package_json():
    result = DependencyScanner.scan([
        {
            "filename": "frontend/package.json",
            "code": """
{
    "dependencies": {
        "react": "18.2.0"
    }
}
""",
        }
    ])

    assert result["allowed"] is True
    assert result["dependencies"][0] == {
        "name": "react",
        "version": "18.2.0",
        "ecosystem": "npm",
    }

def test_extracts_maven_dependencies():
    result = DependencyScanner.scan([
        {
            "filename": "pom.xml",
            "code": """
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <dependencies>
        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-core</artifactId>
            <version>6.1.5</version>
        </dependency>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.0</version>
        </dependency>
    </dependencies>
</project>
""",
        }
    ])

    assert result["allowed"] is True
    assert result["findings"] == []

    assert result["dependencies"] == [
        {
            "name": "org.springframework:spring-core",
            "version": "6.1.5",
            "ecosystem": "Maven",
        },
        {
            "name": "com.fasterxml.jackson.core:jackson-databind",
            "version": "2.17.0",
            "ecosystem": "Maven",
        },
    ]

def test_detects_unpinned_maven_version():
    result = DependencyScanner.scan([
        {
            "filename": "pom.xml",
            "code": """
<project>
    <dependencies>
        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-core</artifactId>
            <version>${spring.version}</version>
        </dependency>
    </dependencies>
</project>
""",
        }
    ])

    assert result["allowed"] is False
    assert result["dependencies"] == []

    assert result["findings"][0]["rule"] == (
        "dependency_version_not_pinned"
    )

def test_detects_nested_pom_xml():
    result = DependencyScanner.scan([
        {
            "filename": "backend/pom.xml",
            "code": """
<project>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
        </dependency>
    </dependencies>
</project>
""",
        }
    ])

    assert result["allowed"] is True

    assert result["dependencies"] == [
        {
            "name": "org.junit.jupiter:junit-jupiter",
            "version": "5.10.2",
            "ecosystem": "Maven",
        }
    ]

def test_detects_invalid_pom_xml():
    result = DependencyScanner.scan([
        {
            "filename": "pom.xml",
            "code": "<project><dependencies>",
        }
    ])

    assert result["allowed"] is False

    assert result["findings"][0]["rule"] == (
        "invalid_dependency_manifest"
    )


def test_extracts_nuget_csproj_dependencies():
    result = DependencyScanner.scan([
        {
            "filename": "Demo.csproj",
            "code": """
<Project Sdk="Microsoft.NET.Sdk">
    <ItemGroup>
        <PackageReference Include="Newtonsoft.Json" Version="13.0.3" />
        <PackageReference Include="Serilog">
            <Version>3.1.1</Version>
        </PackageReference>
    </ItemGroup>
</Project>
""",
        }
    ])

    assert result["allowed"] is True
    assert result["findings"] == []

    assert result["dependencies"] == [
        {
            "name": "Newtonsoft.Json",
            "version": "13.0.3",
            "ecosystem": "NuGet",
        },
        {
            "name": "Serilog",
            "version": "3.1.1",
            "ecosystem": "NuGet",
        },
    ]


def test_extracts_packages_config_dependencies():
    result = DependencyScanner.scan([
        {
            "filename": "packages.config",
            "code": """
<packages>
    <package id="Newtonsoft.Json" version="13.0.3" />
    <package id="NUnit" version="4.1.0" />
</packages>
""",
        }
    ])

    assert result["allowed"] is True
    assert result["findings"] == []

    assert result["dependencies"] == [
        {
            "name": "Newtonsoft.Json",
            "version": "13.0.3",
            "ecosystem": "NuGet",
        },
        {
            "name": "NUnit",
            "version": "4.1.0",
            "ecosystem": "NuGet",
        },
    ]


def test_detects_unpinned_nuget_version():
    result = DependencyScanner.scan([
        {
            "filename": "Demo.csproj",
            "code": """
<Project>
    <ItemGroup>
        <PackageReference Include="Newtonsoft.Json" Version="[13.0.3,14.0.0)" />
    </ItemGroup>
</Project>
""",
        }
    ])

    assert result["allowed"] is False
    assert result["dependencies"] == []

    assert result["findings"][0]["rule"] == (
        "dependency_version_not_pinned"
    )


def test_detects_nested_csproj():
    result = DependencyScanner.scan([
        {
            "filename": "backend/Demo.csproj",
            "code": """
<Project>
    <ItemGroup>
        <PackageReference Include="Dapper" Version="2.1.35" />
    </ItemGroup>
</Project>
""",
        }
    ])

    assert result["allowed"] is True

    assert result["dependencies"] == [
        {
            "name": "Dapper",
            "version": "2.1.35",
            "ecosystem": "NuGet",
        }
    ]


def test_detects_invalid_nuget_xml():
    result = DependencyScanner.scan([
        {
            "filename": "packages.config",
            "code": "<packages><package>",
        }
    ])

    assert result["allowed"] is False

    assert result["findings"][0]["rule"] == (
        "invalid_dependency_manifest"
    )

def test_extracts_gradle_groovy_dependencies():
    result = DependencyScanner.scan([
        {
            "filename": "build.gradle",
            "code": """
dependencies {
    implementation "com.google.guava:guava:33.0.0"
    testImplementation("junit:junit:4.13.2")
}
""",
        }
    ])

    assert result["allowed"] is True
    assert result["findings"] == []

    assert result["dependencies"] == [
        {
            "name": "com.google.guava:guava",
            "version": "33.0.0",
            "ecosystem": "Maven",
        },
        {
            "name": "junit:junit",
            "version": "4.13.2",
            "ecosystem": "Maven",
        },
    ]


def test_extracts_gradle_kotlin_dependencies():
    result = DependencyScanner.scan([
        {
            "filename": "build.gradle.kts",
            "code": """
dependencies {
    implementation("org.springframework:spring-core:6.1.5")
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}
""",
        }
    ])

    assert result["allowed"] is True
    assert result["findings"] == []

    assert result["dependencies"] == [
        {
            "name": "org.springframework:spring-core",
            "version": "6.1.5",
            "ecosystem": "Maven",
        },
        {
            "name": "org.junit.jupiter:junit-jupiter",
            "version": "5.10.2",
            "ecosystem": "Maven",
        },
    ]


def test_detects_unpinned_gradle_version():
    result = DependencyScanner.scan([
        {
            "filename": "build.gradle",
            "code": """
dependencies {
    implementation "com.google.guava:guava:1.+"
}
""",
        }
    ])

    assert result["allowed"] is False
    assert result["dependencies"] == []

    assert result["findings"][0]["rule"] == (
        "dependency_version_not_pinned"
    )


def test_ignores_unrelated_gradle_configuration():
    result = DependencyScanner.scan([
        {
            "filename": "build.gradle",
            "code": """
plugins {
    id "java"
}

repositories {
    mavenCentral()
}

tasks.test {
    useJUnitPlatform()
}
""",
        }
    ])

    assert result["allowed"] is True
    assert result["dependencies"] == []
    assert result["findings"] == []
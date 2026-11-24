import xml.etree.ElementTree as ET
import json
import re
from typing import Any


class DependencyScanner:
    """
    Extracts dependency names and versions from generated
    dependency files.

    This component does not install packages and does not
    execute generated code.
    """

    SUPPORTED_FILES = {
        "requirements.txt",
        "package.json",
        "pom.xml",
        "packages.config",
        ".csproj",
        "build.gradle",
        "build.gradle.kts",
    }

    REQUIREMENT_PATTERN = re.compile(
        r"^\s*([A-Za-z0-9_.-]+)\s*"
        r"(?:==|>=|<=|~=|>|<)\s*"
        r"([A-Za-z0-9_.+!-]+)"
        r"\s*$"
    )

    NPM_EXACT_VERSION_PATTERN = re.compile(
        r"^(0|[1-9]\d*)\."
        r"(0|[1-9]\d*)\."
        r"(0|[1-9]\d*)"
        r"(?:-[0-9A-Za-z.-]+)?"
        r"(?:\+[0-9A-Za-z.-]+)?$"
    )
    MAVEN_EXACT_VERSION_PATTERN = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")

    GRADLE_DEPENDENCY_PATTERN = re.compile(
        r"""(?:implementation|api|compileOnly|runtimeOnly|testImplementation|
        testCompileOnly|testRuntimeOnly|classpath)\s*
        (?:\(\s*)?["']([^:"']+):([^:"']+):([^:"']+)["']""",
        re.VERBOSE,
    )

    NUGET_EXACT_VERSION_PATTERN = re.compile(
    r"^\d+\.\d+\.\d+(?:\.\d+)?$")

    NPM_DEPENDENCY_SECTIONS = (
        "dependencies",
        "devDependencies",
        "optionalDependencies",
        "peerDependencies",
    )

    @classmethod
    def scan(
        cls,
        code_blocks: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Extract dependencies from supported dependency files.
        """

        if not isinstance(code_blocks, list):
            raise ValueError("Code blocks must be a list")

        dependencies: list[dict[str, str]] = []
        findings: list[dict[str, Any]] = []

        for block in code_blocks:

            if not isinstance(block, dict):
                continue

            filename = block.get("filename")
            content = block.get("code")

            if not isinstance(filename, str):
                continue

            normalized_filename = filename.replace(
                "\\", "/"
            ).lower()

            basename = normalized_filename.rsplit(
                "/", 1
            )[-1]

            if (basename not in cls.SUPPORTED_FILES and not basename.endswith(".csproj")
            ):
                continue

            if not isinstance(content, str):
                continue

            if basename == "requirements.txt":
                cls._scan_requirements(
                    content,
                    dependencies,
                    findings,
                )

            elif basename == "package.json":
                cls._scan_package_json(
                    content,
                    dependencies,
                    findings,
                )
            elif basename == "pom.xml":
                cls._scan_pom_xml(
                content,
                dependencies,
                findings,
            )
            elif basename == "packages.config" or basename.endswith(".csproj"):
                cls._scan_nuget_xml(
                    content,
                    dependencies,
                    findings,
                    basename,
                )

            elif basename in {"build.gradle", "build.gradle.kts"}:
                cls._scan_gradle(
                    content,
                    dependencies,
                    findings,
                )

        return {
            "allowed": len(findings) == 0,
            "dependencies": dependencies,
            "findings": findings,
        }

    @classmethod
    def _scan_requirements(
        cls,
        content: str,
        dependencies: list[dict[str, str]],
        findings: list[dict[str, Any]],
    ) -> None:

        for line_number, line in enumerate(
            content.splitlines(),
            start=1,
        ):
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            match = cls.REQUIREMENT_PATTERN.match(line)

            if not match:
                findings.append({
                    "type": "dependency",
                    "rule": "invalid_requirement",
                    "severity": "medium",
                    "line": line_number,
                    "content": line,
                })
                continue

            dependencies.append({
                "name": match.group(1),
                "version": match.group(2),
                "ecosystem": "PyPI",
            })

    @classmethod
    def _scan_package_json(
        cls,
        content: str,
        dependencies: list[dict[str, str]],
        findings: list[dict[str, Any]],
    ) -> None:

        try:
            manifest = json.loads(content)

        except (json.JSONDecodeError, ValueError):
            findings.append({
                "type": "dependency",
                "rule": "invalid_dependency_manifest",
                "severity": "high",
                "ecosystem": "npm",
                "message": "package.json contains invalid JSON.",
            })
            return

        if not isinstance(manifest, dict):
            findings.append({
                "type": "dependency",
                "rule": "invalid_dependency_manifest",
                "severity": "high",
                "ecosystem": "npm",
                "message": "package.json must contain a JSON object.",
            })
            return

        for section in cls.NPM_DEPENDENCY_SECTIONS:

            packages = manifest.get(section, {})

            if not isinstance(packages, dict):
                findings.append({
                    "type": "dependency",
                    "rule": "invalid_dependency_manifest",
                    "severity": "high",
                    "ecosystem": "npm",
                    "section": section,
                    "message": (
                        f"{section} must be a JSON object."
                    ),
                })
                continue

            for package_name, version in packages.items():

                if (
                    not isinstance(package_name, str)
                    or not package_name.strip()
                    or not isinstance(version, str)
                    or not cls.NPM_EXACT_VERSION_PATTERN.fullmatch(
                        version
                    )
                ):
                    findings.append({
                        "type": "dependency",
                        "rule": "dependency_version_not_pinned",
                        "severity": "medium",
                        "package": str(package_name),
                        "version": version,
                        "ecosystem": "npm",
                        "message": (
                            "Only exact npm versions are currently "
                            "supported for verification."
                        ),
                    })
                    continue

                dependencies.append({
                    "name": package_name,
                    "version": version,
                    "ecosystem": "npm",
                })

    @classmethod
    def _scan_pom_xml(
        cls,
        content: str,
        dependencies: list[dict[str, str]],
        findings: list[dict[str, Any]],
    ) -> None:

        try:
            root = ET.fromstring(content)

        except ET.ParseError:
            findings.append({
                "type": "dependency",
                "rule": "invalid_dependency_manifest",
                "severity": "high",
                "ecosystem": "Maven",
                "message": "pom.xml contains invalid XML.",
            })
            return

        def get_child_text(element, name):
            for child in element:
                if child.tag.split("}")[-1] == name:
                    return (child.text or "").strip()

            return ""

        dependency_sections = [
            child
            for child in root
            if child.tag.split("}")[-1] == "dependencies"
        ]

        for section in dependency_sections:

            for dependency in section:

                if dependency.tag.split("}")[-1] != "dependency":
                    continue

                group_id = get_child_text(
                    dependency,
                    "groupId",
                )

                artifact_id = get_child_text(
                    dependency,
                    "artifactId",
                )

                version = get_child_text(
                    dependency,
                    "version",
                )

                package_name = f"{group_id}:{artifact_id}"

                if (
                    not group_id
                    or not artifact_id
                    or not version
                    or not cls.MAVEN_EXACT_VERSION_PATTERN.fullmatch(
                      version
                    )
                    or any(char in version for char in ["+", "*", "[", "]", "(", ")", ","])
                    or version.upper().endswith("-SNAPSHOT")
                    or version.upper().startswith("LATEST")
                    or version.upper() == "RELEASE"
                ):
                    findings.append({
                        "type": "dependency",
                        "rule": "dependency_version_not_pinned",
                        "severity": "medium",
                        "package": package_name,
                        "version": version,
                        "ecosystem": "Maven",
                        "message": (
                            "Only exact Maven dependency versions "
                            "are currently supported."
                        ),
                    })
                    continue

                dependencies.append({
                    "name": package_name,
                    "version": version,
                    "ecosystem": "Maven",
                })
    
    @classmethod
    def _scan_gradle(
        cls,
        content: str,
        dependencies: list[dict[str, str]],
        findings: list[dict[str, Any]],
    ) -> None:

        for line_number, line in enumerate(
            content.splitlines(),
            start=1,
        ):
            stripped = line.strip()

            if not stripped or stripped.startswith("//"):
                continue

            matches = cls.GRADLE_DEPENDENCY_PATTERN.finditer(line)

            for match in matches:
                group_id = match.group(1).strip()
                artifact_id = match.group(2).strip()
                version = match.group(3).strip()

                package_name = f"{group_id}:{artifact_id}"

                if (
                         not group_id
                         or not artifact_id
                         or not cls.MAVEN_EXACT_VERSION_PATTERN.fullmatch(
                               version
                        )
                         or any(char in version for char in ["+", "*", "[", "]", "(", ")", ","])
                         or version.upper().endswith("-SNAPSHOT")
                         or version.upper().startswith("LATEST")
                         or version.upper() == "RELEASE"
                        ):
                    findings.append({
                        "type": "dependency",
                        "rule": "dependency_version_not_pinned",
                        "severity": "medium",
                        "package": package_name,
                        "version": version,
                        "ecosystem": "Maven",
                        "line": line_number,
                        "message": (
                            "Only exact Gradle dependency versions "
                            "are currently supported."
                        ),
                    })
                    continue

                dependencies.append({
                    "name": package_name,
                    "version": version,
                    "ecosystem": "Maven",
                })
    
    @classmethod
    def _scan_nuget_xml(
        cls,
        content: str,
        dependencies: list[dict[str, str]],
        findings: list[dict[str, Any]],
        filename: str,
    ) -> None:

        ecosystem = "NuGet"

        try:
            root = ET.fromstring(content)

        except ET.ParseError:
            findings.append({
                "type": "dependency",
                "rule": "invalid_dependency_manifest",
                "severity": "high",
                "ecosystem": ecosystem,
                "message": f"{filename} contains invalid XML.",
            })
            return

        if filename == "packages.config":
            package_elements = [
                element
                for element in root.iter()
                if element.tag.split("}")[-1] == "package"
            ]

            for package in package_elements:
                name = package.attrib.get("id", "").strip()
                version = package.attrib.get("version", "").strip()

                cls._add_nuget_dependency(
                    name,
                    version,
                    dependencies,
                    findings,
                )

        else:
            for element in root.iter():
                if element.tag.split("}")[-1] != "PackageReference":
                    continue

                name = element.attrib.get("Include", "").strip()

                version = element.attrib.get("Version", "").strip()

                for child in element:
                    if child.tag.split("}")[-1] == "Version":
                        version = (child.text or "").strip()

                cls._add_nuget_dependency(
                    name,
                    version,
                    dependencies,
                    findings,
                )

    @classmethod
    def _add_nuget_dependency(
        cls,
        name: str,
        version: str,
        dependencies: list[dict[str, str]],
        findings: list[dict[str, Any]],
    ) -> None:

        if (
            not name
            or not version
            or not cls.NUGET_EXACT_VERSION_PATTERN.fullmatch(version)
        ):
            findings.append({
                "type": "dependency",
                "rule": "dependency_version_not_pinned",
                "severity": "medium",
                "package": name,
                "version": version,
                "ecosystem": "NuGet",
                "message": (
                    "Only exact NuGet package versions "
                    "are currently supported."
                ),
            })
            return

        dependencies.append({
            "name": name,
            "version": version,
            "ecosystem": "NuGet",
        })
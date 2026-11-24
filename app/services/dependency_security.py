
from typing import Any

from app.security.dependency_scanner import DependencyScanner
from app.security.package_verifier import PackageVerifier
from app.security.vulnerability_scanner import VulnerabilityScanner


class DependencySecurity:
    """
    Coordinates dependency extraction and security verification.
    """

    @classmethod
    def scan(
        cls,
        code_blocks: list[dict[str, Any]],
    ) -> dict[str, Any]:

        if not isinstance(code_blocks, list):
            raise ValueError("Code blocks must be a list")

        dependency_result = DependencyScanner.scan(code_blocks)

        dependencies = dependency_result["dependencies"]
        findings: list[dict[str, Any]] = []

        findings.extend(dependency_result["findings"])

        if findings:
            return {
                "allowed": False,
                "status": "blocked",
                "dependencies": dependencies,
                "findings": findings,
            }

        package_result = PackageVerifier.verify(dependencies)

        findings.extend(package_result["findings"])

        if not package_result["allowed"]:
            status = (
                "incomplete"
                if package_result.get("status") == "incomplete"
                else "blocked"
            )

            return {
                "allowed": False,
                "status": status,
                "dependencies": dependencies,
                "findings": findings,
            }

        vulnerability_result = VulnerabilityScanner.scan(dependencies)

        findings.extend(vulnerability_result["findings"])

        if vulnerability_result.get("status") == "incomplete":
            status = "incomplete"
        elif findings:
            status = "blocked"
        else:
            status = "verified"

        return {
            "allowed": status == "verified",
            "status": status,
            "dependencies": dependencies,
            "findings": findings,
        }

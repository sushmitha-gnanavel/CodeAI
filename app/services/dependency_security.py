from typing import Any

from app.security.dependency_scanner import DependencyScanner
from app.security.package_verifier import PackageVerifier
from app.security.vulnerability_scanner import VulnerabilityScanner


class DependencySecurity:
    """
    Coordinates Stage 7 dependency security checks.

    Pipeline:

    DependencyScanner
        ↓
    PackageVerifier
        ↓
    VulnerabilityScanner
    """

    @classmethod
    def scan(
        cls,
        code_blocks: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Perform dependency security checks on generated code blocks.
        """

        if not isinstance(code_blocks, list):
            raise ValueError(
                "Code blocks must be a list"
            )

        # ---------------------------------------------
        # Step 1 - Extract dependencies
        # ---------------------------------------------

        dependency_result = DependencyScanner.scan(
            code_blocks
        )

        dependencies = dependency_result[
            "dependencies"
        ]

        findings: list[dict[str, Any]] = []

        # Invalid requirement syntax
        findings.extend(
            dependency_result["findings"]
        )

        # Stop if dependency syntax itself is invalid.
        if findings:
            return {
                "allowed": False,
                "dependencies": dependencies,
                "findings": findings,
            }

        # ---------------------------------------------
        # Step 2 - Verify packages exist
        # ---------------------------------------------

        package_result = PackageVerifier.verify(
            dependencies
        )

        findings.extend(
            package_result["findings"]
        )

        # Stop if a package does not exist.
        if findings:
            return {
                "allowed": False,
                "dependencies": dependencies,
                "findings": findings,
            }

        # ---------------------------------------------
        # Step 3 - Check vulnerabilities
        # ---------------------------------------------

        vulnerability_result = VulnerabilityScanner.scan(
            dependencies
        )

        findings.extend(
            vulnerability_result["findings"]
        )

        # ---------------------------------------------
        # Final result
        # ---------------------------------------------

        return {
            "allowed": len(findings) == 0,
            "dependencies": dependencies,
            "findings": findings,
        }
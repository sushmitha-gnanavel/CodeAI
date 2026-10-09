import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from typing import Any


class PackageVerifier:
    """
    Verifies that Python packages and requested versions
    exist on PyPI.

    This component:
    - does not install packages
    - does not execute generated code
    - only queries PyPI metadata
    """

    PYPI_API_URL = "https://pypi.org/pypi"

    @classmethod
    def verify(
        cls,
        dependencies: list[dict[str, str]],
    ) -> dict[str, Any]:
        """
        Verify package names and versions against PyPI.
        """

        if not isinstance(dependencies, list):
            raise ValueError(
                "Dependencies must be a list"
            )

        findings: list[dict[str, Any]] = []

        for dependency in dependencies:

            if not isinstance(dependency, dict):
                continue

            package_name = dependency.get("name")
            version = dependency.get("version")

            if not package_name or not version:
                continue

            exists = cls._package_version_exists(
                package_name,
                version,
            )

            if not exists:
                findings.append(
                    {
                        "type": "dependency",
                        "rule": "package_not_found",
                        "severity": "high",
                        "package": package_name,
                        "version": version,
                    }
                )

        return {
            "allowed": len(findings) == 0,
            "findings": findings,
        }

    @classmethod
    def _package_version_exists(
        cls,
        package_name: str,
        version: str,
    ) -> bool:
        """
        Check whether a specific package version exists
        on PyPI.
        """

        url = (
            f"{cls.PYPI_API_URL}/"
            f"{package_name}/"
            f"{version}/json"
        )

        request = Request(
            url,
            headers={
                "User-Agent": "CodeAI-PackageVerifier",
            },
            method="GET",
        )

        try:
            with urlopen(
                request,
                timeout=10,
            ) as response:

                if response.status != 200:
                    return False

                response_data = response.read()

                metadata = json.loads(
                    response_data.decode("utf-8")
                )

                info = metadata.get("info", {})

                return (
                    info.get("name") is not None
                    and info.get("version") == version
                )

        except (HTTPError, URLError, TimeoutError):
            return False
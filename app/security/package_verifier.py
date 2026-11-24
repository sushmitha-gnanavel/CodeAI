
import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class PackageVerifier:
    """
    Verifies Python packages and versions against PyPI.

    Does not install packages or execute generated code.
    """

    PYPI_API_URL = "https://pypi.org/pypi"
    MAVEN_CENTRAL_API_URL = (
    "https://search.maven.org/solrsearch/select")
    NUGET_API_URL = (
        "https://api.nuget.org/v3/registration5-gz-semver2"
    )


  
    @classmethod
    def verify(
        cls,
        dependencies: list[dict[str, str]],
    ) -> dict[str, Any]:

        if not isinstance(dependencies, list):
            raise ValueError("Dependencies must be a list")

        findings: list[dict[str, Any]] = []

        for dependency in dependencies:

            if not isinstance(dependency, dict):
                continue

            package_name = dependency.get("name")
            version = dependency.get("version")

            if not package_name or not version:
                continue

            ecosystem = dependency.get(
                "ecosystem",
                "PyPI",
            )

            if ecosystem == "PyPI":
                result = cls._package_version_exists(
                    package_name,
                    version,
                )

            elif ecosystem == "npm":
                result = cls._npm_package_version_exists(
                    package_name,
                    version,
                )
            elif ecosystem == "Maven":
                result = cls._maven_package_version_exists(
                package_name,
                version,
                )
            elif ecosystem == "NuGet":
                result = cls._nuget_package_version_exists(
                    package_name,
                    version,
                )
            else:
                findings.append({
                    "type": "verification",
                    "rule": "package_verification_unavailable",
                    "severity": "medium",
                    "package": package_name,
                    "version": version,
                    "ecosystem": ecosystem,
                    "message": (
                        f"Package verification for {ecosystem} "
                        "is not supported yet."
                    ),
                })
                continue

            if result is False:
                findings.append({
                    "type": "dependency",
                    "rule": "package_not_found",
                    "severity": "high",
                    "package": package_name,
                    "version": version,
                    "ecosystem": ecosystem,
                })

            elif result is None:
                findings.append({
                    "type": "verification",
                    "rule": "package_verification_unavailable",
                    "severity": "medium",
                    "package": package_name,
                    "version": version,
                    "ecosystem": ecosystem,
                    "message": (
                        f"{ecosystem} verification could not "
                        "be completed."
                    ),
                })

        has_unavailable = any(
            finding["rule"] == "package_verification_unavailable"
            for finding in findings
        )

        if has_unavailable:
            status = "incomplete"
        elif findings:
            status = "blocked"
        else:
            status = "verified"

        return {
            "allowed": len(findings) == 0,
            "status": status,
            "findings": findings,
        }


    @classmethod
    def _package_version_exists(
        cls,
        package_name: str,
        version: str,
    ) -> bool | None:
        """
        True  = confirmed package/version exists.
        False = PyPI returned HTTP 404.
        None  = verification unavailable or response invalid.
        """

        safe_name = quote(package_name, safe="")
        safe_version = quote(version, safe="")

        url = (
            f"{cls.PYPI_API_URL}/"
            f"{safe_name}/"
            f"{safe_version}/json"
        )

        request = Request(
            url,
            headers={
                "User-Agent": "CodeAI-PackageVerifier",
            },
            method="GET",
        )

        try:
            with urlopen(request, timeout=10) as response:

                if response.status != 200:
                    return None

                metadata = json.loads(
                    response.read().decode("utf-8")
                )

                if not isinstance(metadata, dict):
                    return None

                info = metadata.get("info")

                if not isinstance(info, dict):
                    return None

                return (
                    info.get("name") is not None
                    and info.get("version") == version
                )

        except HTTPError as exc:
            if exc.code == 404:
                return False

            return None

        except (
            URLError,
            TimeoutError,
            OSError,
            ValueError,
            UnicodeDecodeError,
        ):
            return None


    @classmethod
    def _npm_package_version_exists(
        cls,
        package_name: str,
        version: str,
    ) -> bool | None:
        """
        True  = confirmed npm package/version exists.
        False = npm registry returned HTTP 404.
        None  = verification unavailable or response invalid.
        """

        safe_name = quote(package_name, safe="")
        safe_version = quote(version, safe="")

        url = (
            f"https://registry.npmjs.org/"
            f"{safe_name}/"
            f"{safe_version}"
        )

        request = Request(
            url,
            headers={
                "User-Agent": "CodeAI-PackageVerifier",
                "Accept": "application/json",
            },
            method="GET",
        )

        try:
            with urlopen(request, timeout=10) as response:

                if response.status != 200:
                    return None

                metadata = json.loads(
                    response.read().decode("utf-8")
                )

                if not isinstance(metadata, dict):
                    return None

                return (
                    metadata.get("name") is not None
                    and metadata.get("version") == version
                )

        except HTTPError as exc:
            if exc.code == 404:
                return False

            return None

        except (
            URLError,
            TimeoutError,
            OSError,
            ValueError,
            UnicodeDecodeError,
        ):
            return None

    @classmethod
    def _maven_package_version_exists(
        cls,
        package_name: str,
        version: str,
    ) -> bool | None:
        """
        True  = confirmed Maven package/version exists.
        False = Maven Central returned no matching package.
        None  = verification unavailable or response invalid.
        """

        if package_name.count(":") != 1:
            return None

        group_id, artifact_id = package_name.split(":", 1)

        if not group_id or not artifact_id:
            return None

        query = (
            f"g:{group_id} AND "
            f"a:{artifact_id} AND "
            f"v:{version}"
        )

        url = (
            f"{cls.MAVEN_CENTRAL_API_URL}"
            f"?q={quote(query, safe='')}"
            f"&rows=1&wt=json"
        )

        request = Request(
            url,
            headers={
                "User-Agent": "CodeAI-PackageVerifier",
                "Accept": "application/json",
            },
            method="GET",
        )

        try:
            with urlopen(request, timeout=10) as response:

                if response.status != 200:
                    return None

                metadata = json.loads(
                    response.read().decode("utf-8")
                )

                if not isinstance(metadata, dict):
                    return None

                search_result = metadata.get("response")

                if not isinstance(search_result, dict):
                    return None

                documents = search_result.get("docs")

                if not isinstance(documents, list):
                    return None

                return any(
                    isinstance(document, dict)
                    and document.get("g") == group_id
                    and document.get("a") == artifact_id
                    and document.get("v") == version
                    for document in documents
                )

        except HTTPError as exc:
            if exc.code == 404:
                return False

            return None

        except (
            URLError,
            TimeoutError,
            OSError,
            ValueError,
            UnicodeDecodeError,
        ):
            return None


    @classmethod
    def _nuget_package_version_exists(
        cls,
        package_name: str,
        version: str,
    ) -> bool | None:
        """
        True  = confirmed NuGet package/version exists.
        False = NuGet returned HTTP 404.
        None  = verification unavailable or response invalid.
        """

        safe_name = quote(package_name.lower(), safe="")
        safe_version = quote(version, safe="")

        url = (
            f"{cls.NUGET_API_URL}/"
            f"{safe_name}/"
            f"{safe_version}.json"
        )

        request = Request(
            url,
            headers={
                "User-Agent": "CodeAI-PackageVerifier",
                "Accept": "application/json",
            },
            method="GET",
        )

        try:
            with urlopen(request, timeout=10) as response:

                if response.status != 200:
                    return None

                metadata = json.loads(
                    response.read().decode("utf-8")
                )

                if not isinstance(metadata, dict):
                    return None

                catalog_entry = metadata.get("catalogEntry")

                if not isinstance(catalog_entry, dict):
                    return None

                return (
                    isinstance(catalog_entry.get("id"), str)
                    and catalog_entry["id"].lower()
                    == package_name.lower()
                    and catalog_entry.get("version") == version
                )

        except HTTPError as exc:
            if exc.code == 404:
                return False

            return None

        except (
            URLError,
            TimeoutError,
            OSError,
            ValueError,
            UnicodeDecodeError,
        ):
            return None
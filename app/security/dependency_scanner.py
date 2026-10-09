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
    }

    REQUIREMENT_PATTERN = re.compile(
        r"^\s*([A-Za-z0-9_.-]+)\s*"
        r"(?:==|>=|<=|~=|>|<)\s*"
        r"([A-Za-z0-9_.+!-]+)"
        r"\s*$"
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
            raise ValueError(
                "Code blocks must be a list"
            )

        dependencies: list[dict[str, str]] = []
        findings: list[dict[str, Any]] = []

        for block in code_blocks:

            if not isinstance(block, dict):
                continue

            filename = block.get("filename")
            content = block.get("code")

            if filename not in cls.SUPPORTED_FILES:
                continue

            if not isinstance(content, str):
                continue

            for line_number, line in enumerate(
                content.splitlines(),
                start=1,
            ):
                line = line.strip()

                if not line or line.startswith("#"):
                    continue

                match = cls.REQUIREMENT_PATTERN.match(line)

                if not match:
                    findings.append(
                        {
                            "type": "dependency",
                            "rule": "invalid_requirement",
                            "severity": "medium",
                            "line": line_number,
                            "content": line,
                        }
                    )
                    continue

                package_name = match.group(1)
                version = match.group(2)

                dependencies.append(
                    {
                        "name": package_name,
                        "version": version,
                    }
                )

        return {
            "allowed": len(findings) == 0,
            "dependencies": dependencies,
            "findings": findings,
        }
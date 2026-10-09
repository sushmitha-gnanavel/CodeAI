from typing import Any

from app.policy.policy_checker import PolicyChecker


class GeneratedCodePolicy:
    """
    Applies organization coding policies to AI-generated code.

    This service adapts extracted code blocks into the canonical
    payload format expected by PolicyChecker.

    It does not perform security scanning.
    """

    @classmethod
    def check(
        cls,
        code_blocks: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Check all extracted generated code blocks against
        organization-level coding policies.

        Returns:

        {
            "allowed": bool,
            "violations": [...]
        }
        """

        if not isinstance(code_blocks, list):
            raise ValueError(
                "Generated code blocks must be a list."
            )

        sources: list[dict[str, Any]] = []

        for block in code_blocks:

            if not isinstance(block, dict):
                continue

            code = block.get("code")

            if not isinstance(code, str):
                continue

            language = block.get("language")
            filename = block.get("filename")

            extension = None

            if isinstance(filename, str):
                filename_lower = filename.lower()

                if "." in filename_lower:
                    extension = (
                        "."
                        + filename_lower.rsplit(".", 1)[1]
                    )

            sources.append(
                {
                    "type": "generated_code",
                    "filename": filename,
                    "extension": extension,
                    "language": language,
                    "content": code,
                }
            )

        payload = {
            "sources": sources,
        }

        return PolicyChecker.check(payload)
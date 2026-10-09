import json
from typing import Any

from app.security.code_security import CodeSecurityScanner
from app.security.prompt_injection import PromptInjectionDetector


class SecurityGateway:
    """
    Central security gateway for the CodeAI pipeline.

    The gateway receives the serialized internal payload,
    inspects user-controlled textual content, and returns
    a structured security decision.

    It does NOT execute user-supplied code.
    """

    @classmethod
    def inspect(
        cls,
        serialized_payload: str,
    ) -> dict[str, Any]:
        """
        Inspect a serialized internal payload.

        Expected payload structure:

        {
            "prompt": "...",
            "sources": [
                {
                    "type": "direct_code",
                    "language": "unknown",
                    "content": "..."
                },
                {
                    "type": "source_file",
                    "filename": "main.py",
                    "extension": ".py",
                    "language": "python",
                    "content": "..."
                }
            ],
            "image": ...,
            "archive": ...,
            "files": [...]
        }

        Returns:

        {
            "allowed": bool,
            "threats": [...],
            "checks": {...}
        }
        """

        # ---------------------------------------------
        # Deserialize payload
        # ---------------------------------------------

        try:
            payload = json.loads(serialized_payload)

        except (json.JSONDecodeError, TypeError) as exc:
            raise ValueError(
                "Security Gateway received invalid serialized payload"
            ) from exc

        if not isinstance(payload, dict):
            raise ValueError(
                "Security Gateway payload must be a JSON object"
            )

        # ---------------------------------------------
        # Prompt injection inspection
        # ---------------------------------------------

        prompt = payload.get("prompt")

        prompt_threats = PromptInjectionDetector.scan(
            prompt
        )

        # ---------------------------------------------
        # Source inspection
        # ---------------------------------------------

        code_threats: list[dict[str, Any]] = []

        sources = payload.get("sources", [])

        if not isinstance(sources, list):
            raise ValueError(
                "Security Gateway payload 'sources' must be a list"
            )

        existing_project = payload.get("existing_project")

        is_existing_project = (
            isinstance(existing_project, dict)
        )

        for source in sources:

            if not isinstance(source, dict):
                continue

            source_type = source.get("type")

            # Existing project source files are untrusted
            # context for modification requests. They are not
            # treated as newly submitted code for blocking.
            if (
                is_existing_project
                and source_type == "source_file"
            ):
                continue

            content = source.get("content")

            for text in cls._collect_text_content(
                content
            ):
                code_threats.extend(
                    CodeSecurityScanner.scan(text)
                )

        # ---------------------------------------------
        # Security decision
        # ---------------------------------------------

        threats = (
            prompt_threats
            + code_threats
        )

        allowed = len(threats) == 0

        return {
            "allowed": allowed,
            "threats": threats,
            "checks": {
                "prompt_injection": (
                    "blocked"
                    if prompt_threats
                    else "passed"
                ),
                "code_security": (
                    "blocked"
                    if code_threats
                    else "passed"
                ),
            },
        }

    @staticmethod
    def _collect_text_content(
        value: Any,
    ) -> list[str]:
        """
        Recursively collect textual content.

        Binary/image data and non-text values are ignored.
        """

        if value is None:
            return []

        if isinstance(value, str):
            return [value]

        if isinstance(value, dict):

            contents: list[str] = []

            for nested_value in value.values():

                contents.extend(
                    SecurityGateway._collect_text_content(
                        nested_value
                    )
                )

            return contents

        if isinstance(value, list):

            contents: list[str] = []

            for item in value:

                contents.extend(
                    SecurityGateway._collect_text_content(
                        item
                    )
                )

            return contents

        return []
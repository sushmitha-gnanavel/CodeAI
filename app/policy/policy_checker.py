import re
from typing import Any
from app.policy.policy_rules import ( POLICY_RULES, SUPPORTED_LANGUAGES,)
class PolicyChecker:
    """
    Checks supplied source content against organization-levelcoding policies.
    Policy violations are different from security threats.
    Security:
        "Is this dangerous?"
    Policy:
        "Does this follow our required coding standards?"
    """
    @classmethod
    def check(
        cls,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Check all source content contained in the canonical payload.
        Expected payload structure:
        {
            "prompt": "...",
            "sources": [
                {
                    "type": "direct_code",
                    "language": "python",
                    "content": "..."
                },
                {
                    "type": "source_file",
                    "filename": "query.sql",
                    "extension": ".sql",
                    "language": "sql",
                    "content": "..."
                }
            ]
        }
        """
        violations: list[dict[str, Any]] = []
        # -------------------------------------------------
        # Canonical sources
        # -------------------------------------------------
        sources = payload.get("sources", [])
        if not isinstance(sources, list):
            raise ValueError(
                "Payload 'sources' must be a list."
            )
        # -------------------------------------------------
        # Check every source
        # -------------------------------------------------
        for source in sources:
            if not isinstance(source, dict):
                continue
            content = source.get("content")
            if not isinstance(content, str):
                continue
            filename = (
                source.get("filename")
                or source.get("path")
            )
            extension = source.get("extension")
            language = source.get("language")
            violations.extend(
                cls._check_content(
                    content=content,
                    filename=filename,
                    extension=extension,
                    language=language,
                )
            )
        return {
            "allowed": len(violations) == 0,
            "violations": violations,
        }
    # -----------------------------------------------------
    # Content-level checking
    # -----------------------------------------------------
    @classmethod
    def _check_content(
        cls,
        content: str,
        filename: str | None,
        extension: str | None,
        language: str | None = None,
    ) -> list[dict[str, Any]]:
        violations: list[dict[str, Any]] = []
        # -------------------------------------------------
        # Determine language
        # -------------------------------------------------
        normalized_extension = (
            extension.lower()
            if isinstance(extension, str)
            else None
        )
        detected_language = language
        if not detected_language:
            detected_language = SUPPORTED_LANGUAGES.get(
                normalized_extension
            )
        # Direct SQL may not have an extension/language.
        if (
            detected_language is None
            and cls._looks_like_sql(content)
        ):
            detected_language = "sql"
        # -------------------------------------------------
        # Apply configured policies
        # -------------------------------------------------
        for rule in POLICY_RULES:
            if rule["language"] != detected_language:
                continue
            violation = cls._apply_rule(
                rule=rule,
                content=content,
                filename=filename,
            )
            if violation is not None:
                violations.append(violation)
        return violations
    # -----------------------------------------------------
    # SQL detection
    # -----------------------------------------------------
    @staticmethod
    def _looks_like_sql(
        content: str,
    ) -> bool:
        """
        Perform conservative SQL detection for direct code.
        This is not a security detector.
        It only provides enough context for SQL policy rules.
        """
        sql_pattern = re.compile(
            r"\b("
            r"SELECT|INSERT|UPDATE|DELETE|"
            r"CREATE|ALTER|DROP"
            r")\b",
            re.IGNORECASE,
        )
        return bool(
            sql_pattern.search(content)
        )
    # -----------------------------------------------------
    # Individual policy implementation
    # -----------------------------------------------------
    @staticmethod
    def _apply_rule(
        rule: dict[str, Any],
        content: str,
        filename: str | None,
    ) -> dict[str, Any] | None:

        rule_id = rule["id"]
        # -------------------------------------------------
        # SQL: SELECT *
        # -------------------------------------------------
        if rule_id == "sql_no_select_star":
            pattern = re.compile(
                r"\bSELECT\s+\*",
                re.IGNORECASE,
            )
            if pattern.search(content):
                return {
                    "rule": rule_id,
                    "severity": rule["severity"],
                    "filename": filename,
                    "message": rule["description"],
                }
        return None
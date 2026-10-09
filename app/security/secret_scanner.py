import re
from typing import Any


class SecretScanner:
    """
    Detects high-confidence exposed secrets in source code.

    This scanner performs static pattern matching only.
    It does not execute generated code.
    """

    RULES = [
        (
            "private_key",
            re.compile(
                r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----",
                re.IGNORECASE,
            ),
            "critical",
        ),
        (
            "aws_access_key",
            re.compile(
                r"\bAKIA[0-9A-Z]{16}\b",
            ),
            "critical",
        ),
        (
            "github_token",
            re.compile(
                r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b",
            ),
            "critical",
        ),
        (
            "jwt_token",
            re.compile(
                r"\beyJ[A-Za-z0-9_-]{10,}\."
                r"[A-Za-z0-9_-]{10,}\."
                r"[A-Za-z0-9_-]{10,}\b",
            ),
            "high",
        ),
        (
            "bearer_token",
            re.compile(
                r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{20,}\b",
            ),
            "high",
        ),
        (
            "api_key_assignment",
            re.compile(
                r"""(?ix)
                \b(
                    api[_-]?key
                    |secret[_-]?key
                    |access[_-]?token
                    |auth[_-]?token
                )
                \s*[:=]\s*
                ["']
                [^"'\r\n]{16,}
                ["']
                """
            ),
            "high",
        ),
        (
            "database_credential",
            re.compile(
                r"""(?ix)
                \b(
                    postgresql
                    |postgres
                    |mysql
                    |mariadb
                    |mongodb
                    |redis
                    |sqlserver
                )
                ://[^/\s:@]+:[^@\s]+@
                """
            ),
            "high",
        ),
    ]

    @classmethod
    def scan(
        cls,
        text: str | None,
    ) -> list[dict[str, Any]]:
        """
        Scan source text for high-confidence exposed secrets.

        Returns a list of structured findings.
        """

        if not text:
            return []

        if not isinstance(text, str):
            raise ValueError(
                "Secret scanner input must be a string"
            )

        findings: list[dict[str, Any]] = []

        for rule_name, pattern, severity in cls.RULES:
            if pattern.search(text):
                findings.append(
                    {
                        "type": "secret",
                        "rule": rule_name,
                        "severity": severity,
                        "confidence": "high",
                    }
                )

        return findings
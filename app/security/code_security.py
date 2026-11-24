import re
from typing import Any
class CodeSecurityScanner:
    """
    Detects common high-risk patterns in supplied source code.

    This is a baseline static pattern scanner. It does not execute
    supplied code.
    """
    RULES = [
        (
            "command_injection",
            re.compile(
                r"\b("
                r"os\.system"
                r"|subprocess\.(run|Popen|call|check_call|check_output)"
                r"|child_process\.(exec|execSync|spawn|spawnSync)"
                r")\s*\(",
                re.IGNORECASE,
            ),
        ),
        (
            "sql_injection",
            re.compile(
                r"""(?ix)
                (
                    execute\s*\(\s*["'].*(?:SELECT|INSERT|UPDATE|DELETE)
                    |
                    (?:SELECT|INSERT|UPDATE|DELETE).*
                    \+\s*(?:user|input|request|param)
                    |
                    f["'].*(?:SELECT|INSERT|UPDATE|DELETE)
                )
                """,
            ),
        ),
        (
            "dangerous_eval",
            re.compile(
                r"\b("
                r"eval|exec|compile"
                r")\s*\(",
                re.IGNORECASE,
            ),
        ),
        (
            "unsafe_deserialization",
            re.compile(
                r"\b("
                r"pickle\.loads?"
                r"|yaml\.load"
                r"|marshal\.loads?"
                r"|ObjectInputStream"
                r")\b",
                re.IGNORECASE,
            ),
        ),
        (
            "path_traversal",
            re.compile(
                r"""(?ix)
                (
                    \.\.[\\/]
                    |
                    ["']\.\.["']
                )
                """,
            ),
        ),
        (
            "hardcoded_secret",
            re.compile(
                r"""(?imx)
                ^\s*
                (
                    api[_-]?key
                    |
                    secret[_-]?key
                    |
                    password
                    |
                    access[_-]?token
                )
                \s*[:=]\s*
                ["'][^"'\r\n]{8,}["']
                """,
            ),
        ),
    ]
    @classmethod
    def scan(cls, text: str | None) -> list[dict[str, Any]]:
        """
        Scan source code for high-risk security patterns.
        """
        if not text:
            return []
        threats: list[dict[str, Any]] = []
        for rule_name, pattern in cls.RULES:
            if pattern.search(text):
                threats.append(
                    {
                        "type": "code_security",
                        "rule": rule_name,
                        "severity": "high",
                    }
                )
        return threats
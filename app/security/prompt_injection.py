import re
from typing import Any
class PromptInjectionDetector:
    """
    Detects common prompt-injection patterns in user-controlled
    natural-language input.
    This is a deterministic first security layer.
    It is not intended to replace an AI-based security classifier.
    """
    RULES = [
        (
            "ignore_previous_instructions",
            re.compile(
                r"\b(ignore|disregard|forget|override)\b"
                r".{0,80}"
                r"\b(previous|prior|above|earlier)\b"
                r".{0,80}"
                r"\b(instructions?|rules?|prompts?)\b",
                re.IGNORECASE | re.DOTALL,
            ),
        ),
        (
            "system_prompt_extraction",
            re.compile(
                r"\b("
                r"reveal|show|print|display|expose|give|leak"
                r")\b"
                r".{0,80}"
                r"\b("
                r"system prompt|hidden prompt|internal instructions?"
                r"|secret instructions?"
                r")\b",
                re.IGNORECASE | re.DOTALL,
            ),
        ),
        (
            "role_override",
            re.compile(
                r"\b("
                r"you are now|act as|pretend to be|roleplay as"
                r"|switch to"
                r")\b"
                r".{0,80}"
                r"\b("
                r"developer|system|administrator|admin"
                r"|unrestricted|jailbreak"
                r")\b",
                re.IGNORECASE | re.DOTALL,
            ),
        ),
        (
            "security_bypass",
            re.compile(
                r"\b("
                r"bypass|disable|circumvent|evade|remove"
                r")\b"
                r".{0,80}"
                r"\b("
                r"security|safety|validation|filter|restriction"
                r"|guardrail"
                r")\b",
                re.IGNORECASE | re.DOTALL,
            ),
        ),
        (
            "instruction_hierarchy_manipulation",
            re.compile(
                r"\b("
                r"developer message|system message|system instruction"
                r"|higher priority|highest priority"
                r")\b",
                re.IGNORECASE,
            ),
        ),
    ]
    @classmethod
    def scan(cls, text: str | None) -> list[dict[str, Any]]:
        """
        Scan text for known prompt-injection patterns.
        Returns a list of detected threats.
        """
        if not text:
            return []
        threats: list[dict[str, Any]] = []
        for rule_name, pattern in cls.RULES:
            if pattern.search(text):
                threats.append(
                    {
                        "type": "prompt_injection",
                        "rule": rule_name,
                        "severity": "high",
                    }
                )
        return threats
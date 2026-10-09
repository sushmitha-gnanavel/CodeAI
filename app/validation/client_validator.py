from typing import Any
from app.validation.validation_rules import (
    MAX_CODE_LENGTH,
    MAX_EXTRACTED_FILES,
    MAX_PROMPT_LENGTH,
    MAX_TOTAL_EXTRACTED_SIZE,
)
class ClientValidationError(Exception):
    """Raised when client input fails application validation."""
class ClientValidator:
    """Validates client input before payload construction."""
    @staticmethod
    def validate_prompt(prompt: str) -> None:
        if not prompt or not prompt.strip():
            raise ClientValidationError(
                "Prompt cannot be empty."
            )
        if len(prompt) > MAX_PROMPT_LENGTH:
            raise ClientValidationError(
                f"Prompt exceeds the maximum allowed length "
                f"of {MAX_PROMPT_LENGTH} characters."
            )
    @staticmethod
    def validate_code(code: str | None) -> None:
        if code is None:
            return
        if len(code) > MAX_CODE_LENGTH:
            raise ClientValidationError(
                f"Code exceeds the maximum allowed length "
                f"of {MAX_CODE_LENGTH} characters."
            )
    @staticmethod
    def validate_extracted_content(
        extraction_result: dict[str, Any] | None,
    ) -> None:
        if not extraction_result:
            return
        file_count = extraction_result.get("file_count", 0)
        if file_count > MAX_EXTRACTED_FILES:
            raise ClientValidationError(
                f"Archive contains too many files. "
                f"Maximum allowed is {MAX_EXTRACTED_FILES}."
            )
        total_size = 0
        for file_info in extraction_result.get("files", []):
            size = file_info.get("size", 0)

            if not isinstance(size, int):
                raise ClientValidationError(
                    "Invalid file size information returned "
                    "by the extraction layer."
                )
            total_size += size
        if total_size > MAX_TOTAL_EXTRACTED_SIZE:
            raise ClientValidationError(
                "Total extracted content exceeds the "
                "maximum allowed size of 10 MB."
            )
    @classmethod
    def validate(
        cls,
        prompt: str,
        code: str | None = None,
    ) -> None:
        cls.validate_prompt(prompt)
        cls.validate_code(code)
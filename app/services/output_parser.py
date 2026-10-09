# app/services/output_parser.py

from typing import Any


class OutputParseError(Exception):
    """Raised when the AI model output cannot be parsed safely."""
    pass


class OutputParser:
    """
    Parses raw AI model output into a predictable internal structure.

    This layer is responsible only for parsing and basic structural
    validation. Security scanning and response sanitization are handled
    by their respective layers.
    """

    def parse(self, raw_output: Any) -> dict:
        if raw_output is None:
            raise OutputParseError("Model returned no output.")

        if not isinstance(raw_output, str):
            raise OutputParseError("Model output must be a string.")

        output = raw_output.strip()

        if not output:
            raise OutputParseError("Model returned an empty output.")

        return {
            "content": output,
        }
import re
from typing import Any


class CodeBlockExtractionError(Exception):
    """
    Raised when generated model output cannot be processed.
    """
    pass


class CodeBlockExtractor:
    """
    Extracts fenced code blocks from parsed AI model output.

    This service does not:
        - execute generated code
        - perform security scanning
        - sanitize code
        - validate coding policies
        - expose uploaded source files

    Its responsibility is only to identify generated code blocks
    and explicitly declared filenames.
    """

    CODE_BLOCK_PATTERN = re.compile(
        r"```([A-Za-z0-9_+#.\-]*)\s*\n(.*?)```",
        re.DOTALL,
    )

    FILENAME_PATTERNS = [
       # Markdown bold:
       # **main.py**
       # **main.py**:
       re.compile(
          r"\*\*([^*\n]+)\*\*\s*:?\s*$",
          re.IGNORECASE,
    ),

        # Explicit filename declaration:
        # Filename: main.py
       re.compile(
         r"Filename\s*:\s*([^\n]+)",
         re.IGNORECASE,
       ),

    # Markdown inline code:
    # `main.py`
       re.compile(
          r"`([^`\n]+)`\s*$",
          re.IGNORECASE,
       ),

    # Markdown headings:
    # # main.py
    # ## main.py
    # ### main.py
      re.compile(
        r"#{1,6}\s+([^\n]+?)\s*:?\s*$",
        re.IGNORECASE,
    ),
     ]

    @classmethod
    def _extract_filename(
        cls,
        content: str,
        block_start: int,
    ) -> str | None:
        """
        Extract an explicitly declared filename immediately
        before a code block.

        Filenames are never inferred from the programming language.
        """

        preceding_text = content[:block_start]

        lines = preceding_text.splitlines()

        # Remove empty lines immediately before the code block.
        while lines and not lines[-1].strip():
            lines.pop()

        if not lines:
            return None

        previous_line = lines[-1].strip()

        for pattern in cls.FILENAME_PATTERNS:
            match = pattern.fullmatch(previous_line)

            if match:
                filename = match.group(1).strip().rstrip(":").strip()

                if filename:
                    return filename

        return None

    @classmethod
    def extract(
        cls,
        parsed_output: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Extract code blocks and explicitly declared filenames.
        """

        if not isinstance(parsed_output, dict):
            raise CodeBlockExtractionError(
                "Parsed model output must be a dictionary."
            )

        content = parsed_output.get("content")

        if not isinstance(content, str):
            raise CodeBlockExtractionError(
                "Parsed model output content must be a string."
            )

        content = content.strip()

        if not content:
            raise CodeBlockExtractionError(
                "Parsed model output content is empty."
            )

        code_blocks = []

        for match in cls.CODE_BLOCK_PATTERN.finditer(content):
            language = match.group(1).strip().lower() or None
            code = match.group(2).strip()

            if not code:
                continue

            filename = cls._extract_filename(
                content,
                match.start(),
            )

            code_blocks.append(
                {
                    "language": language,
                    "filename": filename,
                    "code": code,
                }
            )

        return {
            "content": content,
            "code_blocks": code_blocks,
        }
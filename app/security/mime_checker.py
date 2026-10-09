import mimetypes
from pathlib import Path


# MIME types we explicitly support in CodeAI.
ALLOWED_MIME_TYPES = {
    ".pdf": {"application/pdf"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
    ".gif": {"image/gif"},
    ".zip": {"application/zip", "application/x-zip-compressed"},

    # Code / text files
    ".py": {"text/x-python", "text/plain"},
    ".js": {"text/javascript", "application/javascript", "text/plain"},
    ".ts": {"text/typescript", "text/plain"},
    ".java": {"text/x-java-source", "text/plain"},
    ".c": {"text/x-c", "text/plain"},
    ".cpp": {"text/x-c++", "text/plain"},
    ".cs": {"text/plain"},
    ".go": {"text/plain"},
    ".rs": {"text/plain"},
    ".html": {"text/html", "text/plain"},
    ".css": {"text/css", "text/plain"},
    ".json": {"application/json", "text/plain"},
    ".xml": {"application/xml", "text/xml", "text/plain"},
    ".yaml": {"application/yaml", "text/yaml", "text/plain"},
    ".yml": {"application/yaml", "text/yaml", "text/plain"},
    ".md": {"text/markdown", "text/plain"},
    ".txt": {"text/plain"},
    ".sql": {"application/sql", "text/plain"},
}


def get_expected_mime_types(extension: str) -> set[str]:
    """
    Return the MIME types allowed for a given extension.
    """

    extension = extension.lower()

    if not extension.startswith("."):
        extension = "." + extension

    return ALLOWED_MIME_TYPES.get(extension, set())


def detect_mime_type(file_path: str) -> str | None:
    """
    Detect MIME type using Python's mimetypes module.
    """

    mime_type, _ = mimetypes.guess_type(file_path)

    return mime_type


def check_mime_consistency(
    file_path: str,
    extension: str,
) -> tuple[bool, str | None, str]:

    extension = extension.lower()

    if not extension.startswith("."):
        extension = "." + extension

    expected_types = get_expected_mime_types(extension)

    if not expected_types:
        return (
            False,
            None,
            f"Unsupported file extension: {extension}",
        )

    detected_mime = detect_mime_type(file_path)

    # Some code files may not have a MIME type recognized
    # by the operating system.
    if detected_mime is None:
        if "text/plain" in expected_types:
            return (
                True,
                None,
                "MIME type could not be detected, but text file is allowed.",
            )

        return (
            False,
            None,
            "Unable to determine MIME type.",
        )

    if detected_mime in expected_types:
        return (
            True,
            detected_mime,
            "MIME type matches the expected extension.",
        )

    return (
        False,
        detected_mime,
        (
            f"MIME type '{detected_mime}' does not match "
            f"extension '{extension}'."
        ),
    )
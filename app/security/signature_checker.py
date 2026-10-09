from pathlib import Path
from typing import Optional


# Magic-byte signatures for supported binary file types.
FILE_SIGNATURES = {
    "pdf": [
        b"%PDF",
    ],
    "png": [
        b"\x89PNG\r\n\x1a\n",
    ],
    "jpg": [
        b"\xff\xd8\xff",
    ],
    "jpeg": [
        b"\xff\xd8\xff",
    ],
    "gif": [
        b"GIF87a",
        b"GIF89a",
    ],
    "zip": [
        b"PK\x03\x04",
        b"PK\x05\x06",
        b"PK\x07\x08",
    ],
    "exe": [
        b"MZ",
    ],
}


def detect_file_type_from_bytes(
    content: bytes,
) -> Optional[str]:
    """
    Detect the actual file type using magic bytes.
    """

    header = content[:16]

    for file_type, signatures in FILE_SIGNATURES.items():
        for signature in signatures:

            if header.startswith(signature):
                return file_type

    return None


def detect_file_type(
    file_path: str,
) -> Optional[str]:
    """
    Detect file type from a file stored on disk.
    """

    path = Path(file_path)

    if not path.exists():
        return None

    if not path.is_file():
        return None

    try:
        with path.open("rb") as file:
            content = file.read(16)

    except OSError:
        return None

    return detect_file_type_from_bytes(content)


class SignatureCheckResult:
    """
    Result returned by the signature checker.
    """

    def __init__(
        self,
        valid: bool,
        detected_type: Optional[str] = None,
        reason: Optional[str] = None,
    ):
        self.valid = valid
        self.detected_type = detected_type
        self.reason = reason

    def to_dict(self):
        return {
            "valid": self.valid,
            "detected_type": self.detected_type,
            "reason": self.reason,
        }


def check_file_signature_bytes(
    content: bytes,
    expected_extension: str,
) -> tuple[bool, Optional[str], str]:
    """
    Validate file content against its expected extension.

    This function works directly with uploaded bytes,
    so the FastAPI UploadFile does not need to be saved
    to disk first.
    """

    expected = expected_extension.lower().lstrip(".")

    detected = detect_file_type_from_bytes(content)

    # Could not identify the binary format.
    if detected is None:
        return (
            False,
            None,
            "Unknown or unsupported file signature.",
        )

    # JPG and JPEG represent the same underlying format.
    if expected == "jpeg":
        expected = "jpg"

    # Actual content matches declared extension.
    if detected == expected:
        return (
            True,
            detected,
            "File signature matches the expected extension.",
        )

    # Content and extension disagree.
    return (
        False,
        detected,
        (
            f"File content indicates '{detected}', "
            f"but extension indicates '{expected}'."
        ),
    )


def check_file_signature(
    file_path: str,
    expected_extension: str,
) -> SignatureCheckResult:
    """
    Backward-compatible path-based signature validation.
    """

    expected = expected_extension.lower().lstrip(".")

    detected = detect_file_type(file_path)

    if detected is None:
        return SignatureCheckResult(
            valid=False,
            detected_type=None,
            reason="Unknown or unsupported file signature.",
        )

    # JPG and JPEG are the same underlying format.
    if expected == "jpeg":
        expected = "jpg"

    if detected == expected:
        return SignatureCheckResult(
            valid=True,
            detected_type=detected,
            reason="File signature matches the expected extension.",
        )

    return SignatureCheckResult(
        valid=False,
        detected_type=detected,
        reason=(
            f"File content indicates '{detected}', "
            f"but extension indicates '{expected}'."
        ),
    )
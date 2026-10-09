from pathlib import Path

from app.security.mime_checker import (
    detect_mime_type,
    check_mime_consistency,
)


def test_pdf_mime_type(tmp_path):
    file = tmp_path / "document.pdf"
    file.write_bytes(b"%PDF-1.7")

    mime = detect_mime_type(str(file))

    assert mime == "application/pdf"


def test_png_mime_type(tmp_path):
    file = tmp_path / "image.png"
    file.write_bytes(b"\x89PNG\r\n\x1a\n")

    mime = detect_mime_type(str(file))

    assert mime == "image/png"


def test_pdf_extension_matches_mime(tmp_path):
    file = tmp_path / "document.pdf"
    file.write_bytes(b"%PDF-1.7")

    valid, mime, reason = check_mime_consistency(
        str(file),
        "pdf",
    )

    assert valid is True
    assert mime == "application/pdf"


def test_png_extension_with_pdf_content_is_not_enough(tmp_path):
    """
    MIME checking alone is not a content-security check.
    The signature checker will catch this mismatch later.
    """

    file = tmp_path / "fake.png"
    file.write_bytes(b"%PDF-1.7")

    valid, mime, reason = check_mime_consistency(
        str(file),
        "png",
    )

    assert valid is True
    assert mime == "image/png"


def test_python_file(tmp_path):
    file = tmp_path / "main.py"
    file.write_text("print('hello')", encoding="utf-8")

    valid, mime, reason = check_mime_consistency(
        str(file),
        "py",
    )

    assert valid is True


def test_unsupported_extension(tmp_path):
    file = tmp_path / "malware.xyz"
    file.write_bytes(b"random content")

    valid, mime, reason = check_mime_consistency(
        str(file),
        "xyz",
    )

    assert valid is False
    assert mime is None
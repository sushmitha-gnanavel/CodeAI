from pathlib import Path

from app.security.signature_checker import (
    detect_file_type,
    check_file_signature,
)
def create_test_file(path: Path, content: bytes):
    path.write_bytes(content)
def test_pdf_signature(tmp_path):
    file = tmp_path / "test.pdf"
    create_test_file(
        file,
        b"%PDF-1.7\n"
    )
    assert detect_file_type(str(file)) == "pdf"
def test_png_signature(tmp_path):
    file = tmp_path / "test.png"
    create_test_file(
        file,
        b"\x89PNG\r\n\x1a\n"
    )
    assert detect_file_type(str(file)) == "png"
def test_jpeg_signature(tmp_path):
    file = tmp_path / "test.jpg"
    create_test_file(
        file,
        b"\xff\xd8\xff\xe0"
    )
    assert detect_file_type(str(file)) == "jpg"
def test_zip_signature(tmp_path):
    file = tmp_path / "test.zip"
    create_test_file(
        file,
        b"PK\x03\x04"
    )
    assert detect_file_type(str(file)) == "zip"
def test_extension_matches_content(tmp_path):
    file = tmp_path / "document.pdf"

    create_test_file(
        file,
        b"%PDF-1.7\n"
    )
    result = check_file_signature(
        str(file),
        "pdf"
    )
    assert result.valid is True
    assert result.detected_type == "pdf"
def test_extension_mismatch(tmp_path):
    # Content is actually PDF,
    # but filename claims it is PNG.
    file = tmp_path / "fake.png"
    create_test_file(
        file,
        b"%PDF-1.7\n"
    )
    result = check_file_signature(
        str(file),
        "png"
    )
    assert result.valid is False
    assert result.detected_type == "pdf"

def test_python_extension_with_png_content_is_rejected(tmp_path):
    """
    A binary PNG file must not be accepted merely because
    it has a .py extension.
    """

    file = tmp_path / "fake.py"

    create_test_file(
        file,
        b"\x89PNG\r\n\x1a\n"
    )

    result = check_file_signature(
        str(file),
        "py"
    )

    assert result.valid is False
    assert result.detected_type == "png"


def test_python_extension_with_pdf_content_is_rejected(tmp_path):
    """
    A PDF file renamed to .py must not be accepted.
    """

    file = tmp_path / "fake.py"

    create_test_file(
        file,
        b"%PDF-1.7\n"
    )

    result = check_file_signature(
        str(file),
        "py"
    )

    assert result.valid is False
    assert result.detected_type == "pdf"


def test_python_extension_with_zip_content_is_rejected(tmp_path):
    """
    A ZIP file renamed to .py must not be accepted.
    """

    file = tmp_path / "fake.py"

    create_test_file(
        file,
        b"PK\x03\x04"
    )

    result = check_file_signature(
        str(file),
        "py"
    )

    assert result.valid is False
    assert result.detected_type == "zip"
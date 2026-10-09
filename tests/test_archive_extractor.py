
import io
import zipfile

import pytest
from fastapi import UploadFile

from app.services.archive_extractor import (
    ArchiveExtractor,
    ArchiveExtractionError,
)


def make_zip(files):
    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        "w",
        zipfile.ZIP_DEFLATED,
    ) as archive:
        for name, content in files:
            archive.writestr(name, content)

    buffer.seek(0)
    return buffer


async def extract_zip(buffer):
    upload = UploadFile(
        filename="project.zip",
        file=buffer,
        headers={"content-type": "application/zip"},
    )

    return await ArchiveExtractor.extract(
        upload,
        ".zip",
    )


@pytest.mark.asyncio
async def test_extracts_python_source():
    buffer = make_zip([
        ("main.py", 'print("hello")'),
    ])

    result = await extract_zip(buffer)

    assert result["file_count"] == 1
    assert result["files"][0]["path"] == "main.py"
    assert result["files"][0]["content"] == 'print("hello")'


@pytest.mark.asyncio
async def test_rejects_path_traversal():
    buffer = make_zip([
        ("../../outside.py", "print('unsafe')"),
    ])

    with pytest.raises(
        ArchiveExtractionError,
        match="Path traversal",
    ):
        await extract_zip(buffer)


@pytest.mark.asyncio
async def test_rejects_nested_zip():
    buffer = make_zip([
        ("nested.zip", "not a real nested archive"),
    ])

    with pytest.raises(
        ArchiveExtractionError,
        match="Nested archives",
    ):
        await extract_zip(buffer)


@pytest.mark.asyncio
async def test_rejects_excessive_uncompressed_size(
    monkeypatch,
):
    monkeypatch.setattr(
        ArchiveExtractor,
        "MAX_EXTRACTED_SIZE",
        10,
    )

    buffer = make_zip([
        ("main.py", "x" * 20),
    ])

    with pytest.raises(
        ArchiveExtractionError,
        match="maximum uncompressed size",
    ):
        await extract_zip(buffer)


@pytest.mark.asyncio
async def test_rejects_too_many_archive_entries(
    monkeypatch,
):
    monkeypatch.setattr(
        ArchiveExtractor,
        "MAX_FILES",
        1,
    )

    buffer = make_zip([
        ("first.py", "print(1)"),
        ("second.py", "print(2)"),
    ])

    with pytest.raises(
        ArchiveExtractionError,
        match="too many files",
    ):
        await extract_zip(buffer)

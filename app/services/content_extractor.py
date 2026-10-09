from typing import Any, Optional

from fastapi import UploadFile

from app.services.archive_extractor import (
    ArchiveExtractionError,
    ArchiveExtractor,
)
from app.services.image_extractor import (
    ImageExtractionError,
    ImageExtractor,
)


class ContentExtractionError(Exception):
    """
    Raised when content cannot be extracted.
    """

    pass


class ContentExtractor:
    """
    Central content extraction service for CodeAI.

    Security validation must happen before this service.

    Supported:
    - Prompt
    - Code
    - Text/code files
    - Images
    - ZIP archives
    """

    TEXT_EXTENSIONS = {
        ".py",
        ".js",
        ".ts",
        ".java",
        ".c",
        ".cpp",
        ".cs",
        ".go",
        ".php",
        ".rb",
        ".rs",
        ".html",
        ".css",
        ".json",
        ".xml",
        ".yaml",
        ".yml",
        ".md",
        ".txt",
        ".sql",
        ".sh",
    }

    IMAGE_EXTENSIONS = {
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
    }

    ARCHIVE_EXTENSIONS = {
        ".zip",
    }

    @classmethod
    async def extract_text_file(
        cls,
        file: UploadFile,
        extension: str,
    ) -> str:

        if extension not in cls.TEXT_EXTENSIONS:
            raise ContentExtractionError(
                f"Unsupported text file type: {extension}"
            )

        try:

            content = await file.read()

            await file.seek(0)

            return content.decode("utf-8")

        except UnicodeDecodeError as exc:
            raise ContentExtractionError(
                "File is not valid UTF-8 text"
            ) from exc

        except Exception as exc:
            raise ContentExtractionError(
                f"Failed to extract file content: {str(exc)}"
            ) from exc

    @classmethod
    async def extract(
        cls,
        prompt: str,
        code: Optional[str] = None,
        language: Optional[str] = None,
        file: UploadFile | None = None,
        extension: Optional[str] = None,
    ) -> dict[str, Any]:

        result = {
                 "prompt": prompt.strip(),
                 "code": code.strip() if code else None,
                 "language": language.lower().strip() if language else None,
                 "file_content": None,
                 "filename": None,
                 "extension": None,
                 "image": None,
                 "archive": None,
}

        if file is None:
            return result

        if extension is None:
            raise ContentExtractionError(
                "File extension is required"
            )

        extension = extension.lower()
        result["filename"] = file.filename
        result["extension"] = extension

        try:

            # -----------------------------
            # Text / Code
            # -----------------------------

            if extension in cls.TEXT_EXTENSIONS:

                result["file_content"] = (
                    await cls.extract_text_file(
                        file,
                        extension,
                    )
                )

            # -----------------------------
            # Image
            # -----------------------------

            elif extension in cls.IMAGE_EXTENSIONS:

                result["image"] = (
                    await ImageExtractor.extract(
                        file,
                        extension,
                    )
                )

            # -----------------------------
            # Archive
            # -----------------------------

            elif extension in cls.ARCHIVE_EXTENSIONS:

                result["archive"] = (
                    await ArchiveExtractor.extract(
                        file,
                        extension,
                    )
                )

            else:

                raise ContentExtractionError(
                    f"Content extraction is not supported "
                    f"for '{extension}'"
                )

        except (
            ImageExtractionError,
            ArchiveExtractionError,
        ) as exc:

            raise ContentExtractionError(
                str(exc)
            ) from exc

        return result
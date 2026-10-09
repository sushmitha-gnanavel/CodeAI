from pathlib import Path
from typing import Tuple

from fastapi import UploadFile

from app.core.config import settings
from app.security.signature_checker import (check_file_signature_bytes,)
from app.security.mime_checker import (get_expected_mime_types,)


class FileValidationError(Exception):
    """
    Raised when an uploaded file fails security validation.
    """

    pass


class FileValidator:
    """
    Central file-security validator for CodeAI.

    Validation pipeline:

        1. Filename validation
        2. Extension validation
        3. MIME/content-type validation
        4. File size validation
        5. File signature / magic-byte validation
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
    }

    # ---------------------------------------------------------
    # 1. Filename validation
    # ---------------------------------------------------------

    @staticmethod
    def validate_filename(filename: str) -> None:
        """
        Validate the uploaded filename.

        Prevents:
        - Empty filenames
        - Path traversal
        - Absolute paths
        - Directory paths
        """

        if not filename:
            raise FileValidationError(
                "Filename cannot be empty"
            )

        path = Path(filename)

        # Prevent path traversal
        if ".." in path.parts:
            raise FileValidationError(
                "Path traversal detected in filename"
            )

        # Prevent absolute paths
        if path.is_absolute():
            raise FileValidationError(
                "Absolute paths are not allowed"
            )

        # Prevent directory paths
        if "/" in filename or "\\" in filename:
            raise FileValidationError(
                "Directory paths are not allowed"
            )

    # ---------------------------------------------------------
    # 2. Extension validation
    # ---------------------------------------------------------

    @staticmethod
    def validate_extension(filename: str) -> str:
        """
        Validate that the file extension is allowed.
        """

        extension = Path(filename).suffix.lower()

        allowed_extensions = (
            settings.ALLOWED_CODE_EXTENSIONS
            | settings.ALLOWED_IMAGE_EXTENSIONS
            | settings.ALLOWED_ARCHIVE_EXTENSIONS
        )

        if extension not in allowed_extensions:
            raise FileValidationError(
                f"File type '{extension}' is not allowed"
            )

        return extension

    # ---------------------------------------------------------
    # 3. MIME/content-type validation
    # ---------------------------------------------------------

    @staticmethod
    def validate_content_type(
        file: UploadFile,
        extension: str,
    ) -> None:
        """
        Validate that the uploaded file content type matches
        the expected MIME types for its extension.
        """

        content_type = file.content_type

        if not content_type:
            raise FileValidationError(
                "File content type could not be determined"
            )

        expected_types = get_expected_mime_types(extension)

        if not expected_types:
            raise FileValidationError(
                f"No MIME types configured for extension "
                f"'{extension}'"
            )

        if content_type not in expected_types:
            raise FileValidationError(
                f"File extension '{extension}' does not match "
                f"content type '{content_type}'"
            )

        # -----------------------------------------------------
        # Image validation
        # -----------------------------------------------------

        if extension in settings.ALLOWED_IMAGE_EXTENSIONS:

            if not content_type.startswith("image/"):
                raise FileValidationError(
                    f"File extension '{extension}' does not "
                    f"match content type '{content_type}'"
                )

        # -----------------------------------------------------
        # Archive validation
        # -----------------------------------------------------

        if extension in settings.ALLOWED_ARCHIVE_EXTENSIONS:

            allowed_archive_types = {
                "application/zip",
                "application/x-zip-compressed",
                "application/x-7z-compressed",
                "application/x-rar-compressed",
                "application/vnd.rar",
                "application/gzip",
                "application/x-gzip",
                "application/x-tar",
            }

            if content_type not in allowed_archive_types:
                raise FileValidationError(
                    f"Archive extension '{extension}' does not "
                    f"match content type '{content_type}'"
                )

    # ---------------------------------------------------------
    # 4. File size validation
    # ---------------------------------------------------------


    @staticmethod
    async def validate_size(
        file: UploadFile,
    ) -> int:
        """
        Validate file size without reading the entire
        upload into memory just to measure it.
        """

        # Fast path: Starlette may already know the size.
        size = getattr(file, "size", None)

        if size is None:
            # Fallback: determine size using the file pointer.
            await file.seek(0, 2)
            size = file.file.tell()

        # Reset the pointer for subsequent validation stages.
        await file.seek(0)

        if size > settings.MAX_FILE_SIZE:
            raise FileValidationError(
                f"File exceeds maximum allowed size of "
                f"{settings.MAX_FILE_SIZE} bytes"
            )

        if size == 0:
            raise FileValidationError(
                "Empty files are not allowed"
            )

        return size


    # ---------------------------------------------------------
    # 5. Signature / magic-byte validation
    # ---------------------------------------------------------

    @classmethod
    async def validate_signature(
        cls,
        file: UploadFile,
        extension: str,
    ) -> None:
        """
        Validate the actual file content using magic bytes.

        Binary formats such as PDF, PNG, JPEG and ZIP have
        recognizable signatures.

        Text/code files generally do not, so they are handled
        separately.
        """

        # Text/code files do not normally have a reliable
        # magic-byte signature.
        if extension in cls.TEXT_EXTENSIONS:
            return

        # Read the actual uploaded content.
        content = await file.read(16)  # Read the first 16 bytes for signature checking

        # Reset pointer for later pipeline stages.
        await file.seek(0)

        valid, detected_type, reason = (
            check_file_signature_bytes(
                content,
                extension,
            )
        )

        if not valid:
            raise FileValidationError(
                f"File signature validation failed: {reason}"
            )

    # ---------------------------------------------------------
    # Complete validation pipeline
    # ---------------------------------------------------------

    @classmethod
    async def validate(
        cls,
        file: UploadFile,
    ) -> Tuple[str, int]:
        """
        Run the complete file validation pipeline.

        Returns:
            Tuple[str, int]:
                extension, file_size
        """

        filename = file.filename

        # -----------------------------------------------------
        # Step 1: Filename
        # -----------------------------------------------------

        cls.validate_filename(filename)

        # -----------------------------------------------------
        # Step 2: Extension
        # -----------------------------------------------------

        extension = cls.validate_extension(
            filename
        )

        # -----------------------------------------------------
        # Step 3: MIME / Content Type
        # -----------------------------------------------------

        cls.validate_content_type(
            file,
            extension,
        )

        # -----------------------------------------------------
        # Step 4: File Size
        # -----------------------------------------------------

        size = await cls.validate_size(
            file
        )

        # -----------------------------------------------------
        # Step 5: Magic Bytes / Signature
        # -----------------------------------------------------

        await cls.validate_signature(
            file,
            extension,
        )

        # -----------------------------------------------------
        # All checks passed
        # -----------------------------------------------------

        return extension, size

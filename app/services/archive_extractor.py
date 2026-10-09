from pathlib import Path, PurePosixPath
from typing import Any
from zipfile import BadZipFile, ZipFile

from fastapi import UploadFile

from app.core.config import settings


class ArchiveExtractionError(Exception):
    """Raised when an archive cannot be safely processed."""

    pass


class ArchiveExtractor:
    """
    Secure ZIP source-code extractor.

    Security principles:
    - ZIP is inspected before reading files.
    - No archive contents are executed.
    - No archive is extracted to the filesystem.
    - Path traversal is rejected.
    - Absolute paths are rejected.
    - Windows drive paths are rejected.
    - Nested archives are rejected.
    - Dangerous binaries are rejected.
    - Compression bombs are detected.
    - Maximum file count is enforced.
    - Maximum extracted size is enforced.
    - Only supported source/text files are returned.
    """

    TEXT_EXTENSIONS = {
        ".py",
        ".js",
        ".ts",
        ".jsx",
        ".tsx",
        ".java",
        ".c",
        ".h",
        ".cpp",
        ".hpp",
        ".cs",
        ".go",
        ".rs",
        ".php",
        ".rb",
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

    BLOCKED_EXTENSIONS = {
        ".exe",
        ".dll",
        ".so",
        ".dylib",
        ".bin",
        ".com",
        ".msi",
        ".scr",
        ".sys",
        ".pyd",
        ".pyc",
        ".class",
    }

    IGNORED_DIRECTORIES = {
        ".git",
        ".svn",
        ".hg",
        "__pycache__",
        "node_modules",
        "venv",
        ".venv",
        "env",
        ".idea",
        ".vscode",
        "dist",
        "build",
    }

    MAX_FILES = getattr(
        settings,
        "MAX_ARCHIVE_FILES",
        100,
    )

    MAX_EXTRACTED_SIZE = getattr(
        settings,
        "MAX_ARCHIVE_EXTRACTED_SIZE",
        50 * 1024 * 1024,
    )

    MAX_COMPRESSION_RATIO = getattr(
        settings,
        "MAX_ARCHIVE_COMPRESSION_RATIO",
        100,
    )

    # ---------------------------------------------------------
    # Path validation
    # ---------------------------------------------------------

    @classmethod
    def validate_path(cls, filename: str) -> None:
        """
        Validate ZIP member path against traversal attacks.
        """

        if not filename:
            raise ArchiveExtractionError(
                "Archive contains an empty filename"
            )

        normalized = filename.replace("\\", "/")

        path = PurePosixPath(normalized)

        # Unix absolute path
        if path.is_absolute():
            raise ArchiveExtractionError(
                f"Absolute path detected: {filename}"
            )

        # Parent traversal
        if ".." in path.parts:
            raise ArchiveExtractionError(
                f"Path traversal detected: {filename}"
            )

        # Windows drive path
        if len(normalized) >= 2 and normalized[1] == ":":
            raise ArchiveExtractionError(
                f"Drive path detected: {filename}"
            )

        # UNC path
        if normalized.startswith("//"):
            raise ArchiveExtractionError(
                f"UNC path detected: {filename}"
            )

    # ---------------------------------------------------------
    # Ignore generated directories
    # ---------------------------------------------------------

    @classmethod
    def should_ignore(cls, filename: str) -> bool:

        normalized = filename.replace("\\", "/")

        parts = PurePosixPath(normalized).parts

        ignored = {
            item.lower()
            for item in cls.IGNORED_DIRECTORIES
        }

        return any(
            part.lower() in ignored
            for part in parts
        )

    # ---------------------------------------------------------
    # Source validation
    # ---------------------------------------------------------

    @classmethod
    def is_allowed_source(cls, filename: str) -> bool:

        extension = Path(filename).suffix.lower()

        if extension in cls.BLOCKED_EXTENSIONS:
            return False

        return extension in cls.TEXT_EXTENSIONS

    # ---------------------------------------------------------
    # Nested archive detection
    # ---------------------------------------------------------

    @classmethod
    def is_nested_archive(cls, filename: str) -> bool:

        extension = Path(filename).suffix.lower()

        return extension in {
            ".zip",
            ".tar",
            ".gz",
            ".7z",
            ".rar",
            ".bz2",
            ".xz",
        }

    # ---------------------------------------------------------
    # Compression bomb protection
    # ---------------------------------------------------------

    @classmethod
    def validate_compression_ratio(
        cls,
        compressed_size: int,
        uncompressed_size: int,
    ) -> None:

        if compressed_size <= 0:
            return

        ratio = (
            uncompressed_size
            / compressed_size
        )

        if ratio > cls.MAX_COMPRESSION_RATIO:

            raise ArchiveExtractionError(
                "Suspicious archive compression ratio"
            )

    # ---------------------------------------------------------
    # Main extraction
    # ---------------------------------------------------------

    @classmethod
    async def extract(
        cls,
        file: UploadFile,
        extension: str,
    ) -> dict[str, Any]:

        if extension.lower() != ".zip":

            raise ArchiveExtractionError(
                f"Unsupported archive type: {extension}"
            )

# Determine whether the upload is empty without
        # loading the complete ZIP into memory.


        file.file.seek(0,2)
        content_size = file.file.tell()
        file.file.seek(0)

        if content_size == 0:
            raise ArchiveExtractionError(
                "Archive is empty"
            )
        try:
            archive = ZipFile(file.file, "r")

        except BadZipFile as exc:
            await file.seek(0)

            raise ArchiveExtractionError(
                "Invalid ZIP archive"
            ) from exc


        try:

            members = archive.infolist()

            # -------------------------------------------------
            # File count
            # -------------------------------------------------

            if len(members) > cls.MAX_FILES:

                raise ArchiveExtractionError(
                    "Archive contains too many files. "
                    f"Maximum allowed: {cls.MAX_FILES}"
                )

            total_uncompressed_size = 0

            extracted_files = []

            # -------------------------------------------------
            # Inspect every member first
            # -------------------------------------------------

            for member in members:

                member_name = member.filename

                # Path security
                cls.validate_path(member_name)

                # Directories do not contain source content
                if member.is_dir():
                    continue

                # Ignore generated/vendor directories
                if cls.should_ignore(member_name):
                    continue

                extension = Path(
                    member_name
                ).suffix.lower()

                # -------------------------------------------------
                # Dangerous binary
                # -------------------------------------------------

                if extension in cls.BLOCKED_EXTENSIONS:

                    raise ArchiveExtractionError(
                        "Blocked file type in archive: "
                        f"{member_name}"
                    )

                # -------------------------------------------------
                # Nested archive
                # -------------------------------------------------

                if cls.is_nested_archive(member_name):

                    raise ArchiveExtractionError(
                        "Nested archives are not allowed: "
                        f"{member_name}"
                    )

                # -------------------------------------------------
                # Compression bomb protection
                # -------------------------------------------------

                compressed_size = member.compress_size
                uncompressed_size = member.file_size

                total_uncompressed_size += (
                    uncompressed_size
                )

                if (
                    total_uncompressed_size
                    > cls.MAX_EXTRACTED_SIZE
                ):

                    raise ArchiveExtractionError(
                        "Archive exceeds maximum "
                        "uncompressed size"
                    )

                cls.validate_compression_ratio(
                    compressed_size,
                    uncompressed_size,
                )

                # -------------------------------------------------
                # Unsupported files are ignored
                # -------------------------------------------------

                if not cls.is_allowed_source(
                    member_name
                ):
                    continue

                # -------------------------------------------------
                # Read only approved source files
                # -------------------------------------------------

                try:

                    raw_content = archive.read(
                        member
                    )

                except Exception as exc:

                    raise ArchiveExtractionError(
                        "Unable to read archive member: "
                        f"{member_name}"
                    ) from exc

                # -------------------------------------------------
                # UTF-8 validation
                # -------------------------------------------------

                try:

                    text = raw_content.decode(
                        "utf-8"
                    )

                except UnicodeDecodeError as exc:

                    raise ArchiveExtractionError(
                        "Source file is not valid UTF-8: "
                        f"{member_name}"
                    ) from exc

                # -------------------------------------------------
                # Normalize path
                # -------------------------------------------------

                safe_path = str(
                    PurePosixPath(
                        member_name.replace(
                            "\\",
                            "/",
                        )
                    )
                )

                extracted_files.append(
                    {
                        "path": safe_path,
                        "extension": extension,
                        "size": len(raw_content),
                        "content": (
                            text
                            .replace(
                                "\r\n",
                                "\n",
                            )
                            .replace(
                                "\r",
                                "\n",
                            )
                        ),
                    }
                )

            return {
                "filename": file.filename,
                "extension": ".zip",
                "file_count": len(
                    extracted_files
                ),
                "files": extracted_files,
            }

        finally:

            archive.close()
            await file.seek(0)

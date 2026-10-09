from pathlib import Path
from typing import Any


class FolderExtractionError(Exception):
    """
    Raised when folder contents cannot be processed.
    """

    pass


class FolderExtractor:
    """
    Extract usable text/code content from a directory.

    This service assumes that the directory has already been
    created safely by the archive extraction layer.
    """

    TEXT_EXTENSIONS = {
        ".py",
        ".js",
        ".ts",
        ".java",
        ".cs",
        ".cpp",
        ".c",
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

    MAX_FILES = 1000
    MAX_SINGLE_FILE_SIZE = 10 * 1024 * 1024

    @classmethod
    def extract(
        cls,
        directory: Path,
    ) -> list[dict[str, Any]]:

        if not directory.exists():
            raise FolderExtractionError(
                "Extraction directory does not exist"
            )

        if not directory.is_dir():
            raise FolderExtractionError(
                "Extraction path is not a directory"
            )

        files = [
            path
            for path in directory.rglob("*")
            if path.is_file()
        ]

        if len(files) > cls.MAX_FILES:
            raise FolderExtractionError(
                f"Archive contains more than "
                f"{cls.MAX_FILES} files"
            )

        extracted_files = []

        for path in files:

            extension = path.suffix.lower()

            # Ignore unsupported binary/project artifacts.
            if extension not in cls.TEXT_EXTENSIONS:
                continue

            try:
                size = path.stat().st_size

                if size > cls.MAX_SINGLE_FILE_SIZE:
                    continue

                content = path.read_text(
                    encoding="utf-8"
                )

                relative_path = path.relative_to(
                    directory
                )

                extracted_files.append(
                    {
                        "path": str(relative_path),
                        "extension": extension,
                        "size": size,
                        "content": content,
                    }
                )

            except UnicodeDecodeError:
                # Ignore files that are not valid UTF-8.
                continue

            except OSError as exc:
                raise FolderExtractionError(
                    f"Failed to read '{path.name}': {exc}"
                ) from exc

        return extracted_files
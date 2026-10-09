from pathlib import PurePosixPath
from typing import Any

from app.services.project_assembler import ProjectAssemblyError


class ExistingProjectBuilderError(ProjectAssemblyError):
    """Raised when an existing archive cannot be converted into a project."""
    pass


class ExistingProjectBuilder:
    """
    Converts an already validated archive structure into the
    project structure expected by ProjectModifier.
    """

    @classmethod
    def build(
        cls,
        archive: dict[str, Any],
        project_name: str = "modified_project",
    ) -> dict[str, Any]:

        if not isinstance(archive, dict):
            raise ExistingProjectBuilderError(
                "Archive must be a dictionary"
            )

        archive_files = archive.get("files")

        if not isinstance(archive_files, list):
            raise ExistingProjectBuilderError(
                "Archive files must be a list"
            )

        if not archive_files:
            raise ExistingProjectBuilderError(
                "Archive contains no supported source files"
            )

        if not isinstance(project_name, str):
            raise ExistingProjectBuilderError(
                "Project name must be a string"
            )

        project_name = project_name.strip()

        if not project_name:
            raise ExistingProjectBuilderError(
                "Project name cannot be empty"
            )

        files = []
        seen_paths = set()

        for index, file_entry in enumerate(archive_files):

            if not isinstance(file_entry, dict):
                raise ExistingProjectBuilderError(
                    f"Invalid archive file entry at index {index}"
                )

            path = file_entry.get("path")
            content = file_entry.get("content")
            extension = file_entry.get("extension")

            if not isinstance(path, str):
                raise ExistingProjectBuilderError(
                    f"Archive file path is invalid at index {index}"
                )

            path = cls._validate_path(path)

            if not isinstance(content, str):
                raise ExistingProjectBuilderError(
                    f"Archive file content is invalid: {path}"
                )

            if path in seen_paths:
                raise ExistingProjectBuilderError(
                    f"Duplicate archive file path: {path}"
                )

            seen_paths.add(path)

            files.append(
                {
                    "path": path,
                    "language": cls._get_language(extension),
                    "content": content,
                }
            )

        return {
            "project_name": project_name,
            "files": files,
            "file_count": len(files),
        }

    @staticmethod
    def _get_language(
        extension: str | None,
    ) -> str | None:

        if not isinstance(extension, str):
            return None

        language_map = {
            ".py": "python",
            ".js": "javascript",
            ".ts": "typescript",
            ".jsx": "javascript",
            ".tsx": "typescript",
            ".java": "java",
            ".c": "c",
            ".h": "c",
            ".cpp": "cpp",
            ".hpp": "cpp",
            ".cs": "csharp",
            ".go": "go",
            ".rs": "rust",
            ".php": "php",
            ".rb": "ruby",
            ".html": "html",
            ".css": "css",
            ".json": "json",
            ".xml": "xml",
            ".yaml": "yaml",
            ".yml": "yaml",
            ".md": "markdown",
            ".txt": "text",
            ".sql": "sql",
            ".sh": "shell",
        }

        return language_map.get(extension.lower())

    @staticmethod
    def _validate_path(path: str) -> str:

        path = path.strip()

        if not path:
            raise ExistingProjectBuilderError(
                "Archive file path cannot be empty"
            )

        normalized = path.replace("\\", "/")
        pure_path = PurePosixPath(normalized)

        if pure_path.is_absolute():
            raise ExistingProjectBuilderError(
                f"Absolute file path is not allowed: {path}"
            )

        if len(normalized) >= 2 and normalized[1] == ":":
            raise ExistingProjectBuilderError(
                f"Absolute file path is not allowed: {path}"
            )

        if ".." in pure_path.parts:
            raise ExistingProjectBuilderError(
                f"Path traversal is not allowed: {path}"
            )

        if "." in pure_path.parts:
            raise ExistingProjectBuilderError(
                f"Invalid path component in: {path}"
            )

        if normalized.endswith("/"):
            raise ExistingProjectBuilderError(
                f"Archive path must reference a file: {path}"
            )

        return "/".join(pure_path.parts)
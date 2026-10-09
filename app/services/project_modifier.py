from pathlib import PurePosixPath

from typing import Any
from app.services.project_assembler import ProjectAssemblyError
class ProjectModificationError(ProjectAssemblyError):
    """Raised when an existing project cannot be safely modified."""
    pass
class ProjectModifier:
    """
    Merges AI-generated files into an existing extracted project.

    Existing files are preserved unless a generated file has the same path.
    A generated file with an existing path replaces that file.
    A generated file with a new path is added.
    """

    MAX_FILES = 100
    MAX_FILE_SIZE = 1_000_000


#Modified

    @classmethod
    def _validate_path(cls, path: str) -> str:
        """
        Validate that a project file path stays inside the project.
        """

        path = path.strip()

        if not path:
            raise ProjectModificationError(
                "File path cannot be empty"
            )

        # Project paths must use relative POSIX-style paths.
        if path.startswith("/"):
            raise ProjectModificationError(
                f"Absolute file path is not allowed: {path}"
            )

        # Windows drive paths such as C:/file.py or C:\\file.py
        if len(path) >= 2 and path[1] == ":":
            raise ProjectModificationError(
                f"Absolute file path is not allowed: {path}"
            )

        # Normalize Windows separators before checking traversal.
        normalized = path.replace("\\", "/")

        pure_path = PurePosixPath(normalized)

        if pure_path.is_absolute():
            raise ProjectModificationError(
                f"Absolute file path is not allowed: {path}"
            )

        if ".." in pure_path.parts:
            raise ProjectModificationError(
                f"Path traversal is not allowed: {path}"
            )

        return normalized



    @classmethod
    def merge(
        cls,
        existing_project: dict[str, Any],
        generated_project: dict[str, Any],
        project_name: str | None = None,
    ) -> dict[str, Any]:
        if not isinstance(existing_project, dict):
            raise ProjectModificationError(
                "Existing project must be a dictionary"
            )

        if not isinstance(generated_project, dict):
            raise ProjectModificationError(
                "Generated project must be a dictionary"
            )

        existing_files = existing_project.get("files")
        generated_files = generated_project.get("files")

        if not isinstance(existing_files, list):
            raise ProjectModificationError(
                "Existing project files must be a list"
            )

        if not isinstance(generated_files, list):
            raise ProjectModificationError(
                "Generated project files must be a list"
            )

        # ---------------------------------------------------------
        # Determine project name
        # ---------------------------------------------------------

        if project_name is None:
            project_name = (
                existing_project.get("project_name")
                or generated_project.get("project_name")
                or "modified_project"
            )

        if not isinstance(project_name, str):
            raise ProjectModificationError(
                "Project name must be a string"
            )

        project_name = project_name.strip()

        if not project_name:
            raise ProjectModificationError(
                "Project name cannot be empty"
            )

        # ---------------------------------------------------------
        # Build existing file map
        # ---------------------------------------------------------

        merged_files: dict[str, dict[str, Any]] = {}

        for index, file_entry in enumerate(existing_files):

            if not isinstance(file_entry, dict):
                raise ProjectModificationError(
                    f"Invalid existing file entry at index {index}"
                )

            path = file_entry.get("path")
            content = file_entry.get("content")

            if not isinstance(path, str):
             raise ProjectModificationError(
             f"Existing file path is invalid at index {index}"
             )

            path = cls._validate_path(path)

            if not isinstance(content, str):
                raise ProjectModificationError(
                    f"Existing file content is invalid: {path}"
                )

            if path in merged_files:
                raise ProjectModificationError(
                    f"Duplicate existing file path: {path}"
                )

            merged_files[path] = {
                "path": path,
                "language": file_entry.get("language"),
                "content": content,
            }

        # ---------------------------------------------------------
        # Apply generated modifications
        # ---------------------------------------------------------

        modified_paths = set()

        for index, file_entry in enumerate(generated_files):

            if not isinstance(file_entry, dict):
                raise ProjectModificationError(
                    f"Invalid generated file entry at index {index}"
                )

            path = file_entry.get("path")
            content = file_entry.get("content")

            if not isinstance(path, str):
              raise ProjectModificationError(
              f"Generated file path is invalid at index {index}"
             )

            path = cls._validate_path(path)

            if not isinstance(content, str):
                raise ProjectModificationError(
                    f"Generated file content is invalid: {path}"
                )

            if len(content.encode("utf-8")) > cls.MAX_FILE_SIZE:
                raise ProjectModificationError(
                    f"Generated file exceeds maximum size: {path}"
                )

            if path in modified_paths:
                raise ProjectModificationError(
                    f"Duplicate generated modification path: {path}"
                )

            modified_paths.add(path)

            # Existing file → replace
            if path in merged_files:
                merged_files[path] = {
                    "path": path,
                    "language": file_entry.get("language")
                    or merged_files[path].get("language"),
                    "content": content,
                }

            # New file → add
            else:
                merged_files[path] = {
                    "path": path,
                    "language": file_entry.get("language"),
                    "content": content,
                }

        # ---------------------------------------------------------
        # File count protection
        # ---------------------------------------------------------

        if len(merged_files) > cls.MAX_FILES:
            raise ProjectModificationError(
                f"Modified project exceeds maximum file count "
                f"of {cls.MAX_FILES}"
            )

        files = list(merged_files.values())

        return {
            "project_name": project_name,
            "files": files,
            "file_count": len(files),
            "modified_files": sorted(modified_paths),
        }

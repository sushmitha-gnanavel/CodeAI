from pathlib import PurePosixPath
from typing import Any


class ProjectAssemblyError(ValueError):
    """Raised when generated files cannot be safely assembled."""


class ProjectAssembler:
    """
    Converts generated code blocks into a safe project structure.

    This service handles AI-generated file paths and therefore must
    protect against path traversal and unsafe filesystem paths.

    Expected code block structure:

        {
            "filename": "src/App.jsx",
            "language": "javascript",
            "code": "..."
        }

    The assembler does NOT write anything to disk.
    """

    MAX_FILES = 100
    MAX_FILE_SIZE = 1_000_000
    MAX_PATH_LENGTH = 300

    @classmethod
    def assemble(
        cls,
        code_blocks: list[dict[str, Any]],
        project_name: str = "generated_project",
    ) -> dict[str, Any]:
        if not isinstance(code_blocks, list):
            raise ProjectAssemblyError(
                "Generated code blocks must be a list"
            )

        if not code_blocks:
            raise ProjectAssemblyError(
                "No generated code blocks were found"
            )

        if len(code_blocks) > cls.MAX_FILES:
            raise ProjectAssemblyError(
                f"Generated project exceeds maximum file count "
                f"of {cls.MAX_FILES}"
            )

        safe_project_name = cls._validate_project_name(
            project_name
        )

        files = []
        seen_paths = set()

        for index, block in enumerate(code_blocks):
            if not isinstance(block, dict):
                raise ProjectAssemblyError(
                    f"Invalid code block at index {index}"
                )

            filename = cls._get_filename(block)

            safe_path = cls._validate_path(filename)

            if safe_path in seen_paths:
                raise ProjectAssemblyError(
                    f"Duplicate generated file path: {safe_path}"
                )

            seen_paths.add(safe_path)

            code = cls._get_code(block)

            if len(code.encode("utf-8")) > cls.MAX_FILE_SIZE:
                raise ProjectAssemblyError(
                    f"Generated file exceeds maximum size: "
                    f"{safe_path}"
                )

            files.append(
                {
                    "path": safe_path,
                    "language": block.get("language"),
                    "content": code,
                }
            )

        return {
            "project_name": safe_project_name,
            "files": files,
            "file_count": len(files),
        }

    # ---------------------------------------------------------
    # Filename extraction
    # ---------------------------------------------------------

    @staticmethod
    def _get_filename(
        block: dict[str, Any],
    ) -> str:
        filename = (
            block.get("filename")
            or block.get("file_name")
            or block.get("path")
        )

        if not isinstance(filename, str):
            raise ProjectAssemblyError(
                "Generated code block is missing a filename"
            )

        filename = filename.strip()

        if not filename:
            raise ProjectAssemblyError(
                "Generated filename cannot be empty"
            )

        return filename

    # ---------------------------------------------------------
    # Code extraction
    # ---------------------------------------------------------

    @staticmethod
    def _get_code(
        block: dict[str, Any],
    ) -> str:
        code = (
            block.get("code")
            if block.get("code") is not None
            else block.get("content")
        )

        if not isinstance(code, str):
            raise ProjectAssemblyError(
                "Generated code block is missing code content"
            )

        return code

    # ---------------------------------------------------------
    # Path validation
    # ---------------------------------------------------------

    @classmethod
    def _validate_path(
        cls,
        filename: str,
    ) -> str:
        filename = filename.replace("\\", "/").strip()

        if len(filename) > cls.MAX_PATH_LENGTH:
            raise ProjectAssemblyError(
                "Generated file path is too long"
            )

        # Absolute POSIX path
        if filename.startswith("/"):
            raise ProjectAssemblyError(
                f"Absolute paths are not allowed: {filename}"
            )

        # Windows drive path
        if len(filename) >= 2 and filename[1] == ":":
            raise ProjectAssemblyError(
                f"Windows drive paths are not allowed: {filename}"
            )

        path = PurePosixPath(filename)

        parts = path.parts

        if not parts:
            raise ProjectAssemblyError(
                "Generated file path is empty"
            )

        # Path traversal protection
        if ".." in parts:
            raise ProjectAssemblyError(
                f"Path traversal detected: {filename}"
            )

        # Current-directory components are unnecessary
        if "." in parts:
            raise ProjectAssemblyError(
                f"Invalid path component in: {filename}"
            )

        # Reject null bytes
        if "\x00" in filename:
            raise ProjectAssemblyError(
                "Null bytes are not allowed in generated paths"
            )

        # Reject directory-only paths
        if filename.endswith("/"):
            raise ProjectAssemblyError(
                f"Generated path must reference a file: {filename}"
            )

        # Normalize separators
        normalized = "/".join(parts)

        return normalized

    # ---------------------------------------------------------
    # Project name validation
    # ---------------------------------------------------------

    @staticmethod
    def _validate_project_name(
        project_name: str,
    ) -> str:
        if not isinstance(project_name, str):
            raise ProjectAssemblyError(
                "Project name must be a string"
            )

        project_name = project_name.strip()

        if not project_name:
            raise ProjectAssemblyError(
                "Project name cannot be empty"
            )

        if "/" in project_name or "\\" in project_name:
            raise ProjectAssemblyError(
                "Project name cannot contain path separators"
            )

        if ".." in project_name:
            raise ProjectAssemblyError(
                "Project name cannot contain '..'"
            )

        if ":" in project_name:
            raise ProjectAssemblyError(
                "Project name cannot contain ':'"
            )

        return project_name
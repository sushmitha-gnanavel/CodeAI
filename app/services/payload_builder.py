from typing import Any


class PayloadBuilder:
    """
    Builds the internal payload used by downstream AI pipeline stages.

    The payload created here is INTERNAL.
    It must never be returned directly to the client.
    """

    LANGUAGE_MAP = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".jsx": "javascript",
        ".tsx": "typescript",
        ".java": "java",
        ".c": "c",
        ".cpp": "cpp",
        ".h": "c",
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

    @classmethod
    def _get_language(
        cls,
        extension: str | None,
    ) -> str:
        """
        Resolve a programming/content language from a file extension.
        """

        if not extension:
            return "unknown"

        return cls.LANGUAGE_MAP.get(
            extension.lower(),
            "unknown",
        )

    @classmethod
    def _build_sources(
        cls,
        extracted_content: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """
        Normalize all source-code inputs into one common structure.
        """

        sources: list[dict[str, Any]] = []

        # -------------------------------------------------
        # Direct code supplied in the request
        # -------------------------------------------------

        code = extracted_content.get("code")

        if isinstance(code, str) and code.strip():

            sources.append(
                {
                    "type": "direct_code",
                    "language": extracted_content.get(
                        "language"
                    ) or "unknown",
                    "content": code,
                }
            )

        # -------------------------------------------------
        # Uploaded text/code file
        # -------------------------------------------------

        file_content = extracted_content.get(
            "file_content"
        )

        if isinstance(file_content, str):

            sources.append(
                {
                    "type": "source_file",
                    "path": extracted_content.get(
                        "filename"
                    ),
                    "extension": extracted_content.get(
                        "extension"
                    ),
                    "language": cls._get_language(
                        extracted_content.get(
                            "extension"
                        )
                    ),
                    "content": file_content,
                }
            )

        # -------------------------------------------------
        # Archive source files
        # -------------------------------------------------

        archive = extracted_content.get(
            "archive"
        )

        if isinstance(archive, dict):

            for file_info in archive.get(
                "files",
                [],
            ):

                if not isinstance(
                    file_info,
                    dict,
                ):
                    continue

                content = file_info.get(
                    "content"
                )

                if not isinstance(
                    content,
                    str,
                ):
                    continue

                extension = file_info.get(
                    "extension"
                )

                sources.append(
                    {
                        "type": "source_file",
                        "path": file_info.get(
                            "path"
                        ),
                        "extension": extension,
                        "language": cls._get_language(
                            extension
                        ),
                        "size": file_info.get(
                            "size"
                        ),
                        "content": content,
                    }
                )

        return sources

    @classmethod
    def build(
        cls,
        request_id: str,
        extracted_content: dict[str, Any],
        uploaded_files: list[dict[str, Any]],
        existing_project: dict[str, Any] | None = None,
        project_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Build a normalized internal payload.

        All source-code inputs are represented through
        the common 'sources' collection.
        """

        return {
            "request_id": request_id,

            "prompt": extracted_content.get(
                "prompt"
            ),

            "sources": cls._build_sources(
                extracted_content
            ),

            "image": extracted_content.get(
                "image"
            ),

            "image_context": extracted_content.get(
                "image_context"
            ),

            "archive": extracted_content.get(
                "archive"
            ),

            "files": uploaded_files,

            "existing_project": existing_project,

            "project_context": project_context,
        }
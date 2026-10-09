from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile
from app.services.project_assembler import ( ProjectAssemblyError,)

class ProjectZipBuilder:
    """
    Builds an in-memory ZIP archive from an assembled project.
    The ZIP is never written to the server filesystem.
    """
    @classmethod
    def build(
        cls,
        project: dict,
    ) -> BytesIO:
        if not isinstance(project, dict):
            raise ProjectAssemblyError(
                "Project must be a dictionary"
            )
        project_name = project.get("project_name")
        files = project.get("files")

        if not isinstance(project_name, str):
            raise ProjectAssemblyError(
                "Project name is missing"
            )
        if not project_name.strip():
            raise ProjectAssemblyError(
                "Project name cannot be empty"
            )
        if not isinstance(files, list):
            raise ProjectAssemblyError(
                "Project files must be a list"
            )
        if not files:
            raise ProjectAssemblyError(
                "Cannot create ZIP from an empty project"
            )
        buffer = BytesIO()
        seen_paths = set()
        try:
            with ZipFile(
                buffer,
                mode="w",
                compression=ZIP_DEFLATED,
            ) as archive:

                for index, file_entry in enumerate(files):
                    if not isinstance(file_entry, dict):
                        raise ProjectAssemblyError(
                            f"Invalid project file entry at index {index}"
                        )
                    path = file_entry.get("path")
                    content = file_entry.get("content")

                    if not isinstance(path, str):
                        raise ProjectAssemblyError(
                            "Project file path must be a string"
                        )

                    if not path.strip():
                        raise ProjectAssemblyError(
                            "Project file path cannot be empty"
                        )

                    if path in seen_paths:
                        raise ProjectAssemblyError(
                            f"Duplicate project file path: {path}"
                        )

                    seen_paths.add(path)

                    if not isinstance(content, str):
                        raise ProjectAssemblyError(
                            f"Project file content is invalid: {path}"
                        )

                    if path == project_name or path.startswith(f"{project_name}/"):
                          archive_path = path
                    else:
                          archive_path = f"{project_name}/{path}"

                    archive.writestr(
                        archive_path,
                        content,
                    )

        except ProjectAssemblyError:
            raise

        except Exception as exc:
            raise ProjectAssemblyError(
                "Failed to build project ZIP"
            ) from exc

        buffer.seek(0)

        return buffer

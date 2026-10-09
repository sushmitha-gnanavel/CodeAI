from typing import Any


class ProjectContextBuilder:
    """
    Builds structured context from an existing project.

    The resulting context is intended for the AI prompt and does not
    modify the original project.
    """

    @classmethod
    def build(
        cls,
        project: dict[str, Any],
    ) -> dict[str, Any]:

        if not isinstance(project, dict):
            raise ValueError("Project must be a dictionary")

        files = project.get("files")

        if not isinstance(files, list):
            raise ValueError("Project files must be a list")

        project_name = project.get(
            "project_name",
            "existing_project",
        )

        paths = []

        for file_entry in files:
            if not isinstance(file_entry, dict):
                continue

            path = file_entry.get("path")

            if isinstance(path, str) and path.strip():
                paths.append(path.replace("\\", "/"))

        paths.sort()

        return {
            "project_name": project_name,
            "file_paths": paths,
            "file_count": len(paths),
            "structure": cls._build_structure(paths),
        }

    @staticmethod
    def _build_structure(paths: list[str]) -> str:
        """
        Convert file paths into a simple tree representation.
        """

        root: dict[str, Any] = {}

        for path in paths:
            parts = path.split("/")

            current = root

            for part in parts:
                current = current.setdefault(part, {})

        lines: list[str] = []

        def walk(
            node: dict[str, Any],
            prefix: str = "",
        ) -> None:

            items = sorted(node.items())

            for index, (name, children) in enumerate(items):
                is_last = index == len(items) - 1

                connector = "└── " if is_last else "├── "

                lines.append(
                    f"{prefix}{connector}{name}"
                )

                if children:
                    child_prefix = (
                        prefix + ("    " if is_last else "│   ")
                    )

                    walk(children, child_prefix)

        walk(root)

        return "\n".join(lines)
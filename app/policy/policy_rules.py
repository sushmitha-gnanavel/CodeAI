from typing import Any


# ---------------------------------------------------------
# General policy configuration
# ---------------------------------------------------------

SUPPORTED_LANGUAGES = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".jsx": "javascript",
    ".tsx": "typescript",
    ".java": "java",
    ".c": "c",
    ".cpp": "cpp",
    ".cs": "csharp",
    ".go": "go",
    ".rs": "rust",
    ".php": "php",
    ".rb": "ruby",
    ".html": "html",
    ".css": "css",
    ".sql": "sql",
}


# ---------------------------------------------------------
# Organization coding policies
# ---------------------------------------------------------

POLICY_RULES: list[dict[str, Any]] = [
    {
        "id": "sql_no_select_star",
        "language": "sql",
        "description": (
            "SELECT * is not allowed. "
            "Explicit columns must be specified."
        ),
        "severity": "medium",
    },
]
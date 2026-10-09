from typing import Any
class ResponseSanitizer:
    """
    Creates safe API responses.

    Internal extracted content may contain source code or
    other user data. Extracted source content is never
    returned directly to the API client.

    Generated model output is handled separately through
    sanitize_generated_output().
    """
    @classmethod
    def sanitize_extracted_data(
        cls,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        sanitized = {
            "request_id": data.get("request_id"),
            "prompt_received": bool(data.get("prompt")),
            "code_received": bool(data.get("code")),
            "file_content_received": (
                data.get("file_content") is not None
            ),
            "image_received": (
                data.get("image") is not None
            ),
            "archive": None,
        }
        archive = data.get("archive")
        if archive:
            sanitized_files = []
            for file_data in archive.get("files", []):
                sanitized_files.append(
                    {
                        "path": file_data.get("path"),
                        "extension": file_data.get(
                            "extension"
                        ),
                        "size": file_data.get("size"),
                    }
                )
            sanitized["archive"] = {
                "filename": archive.get("filename"),
                "extension": archive.get("extension"),
                "file_count": archive.get("file_count"),
                "files": sanitized_files,
            }
        return sanitized
    @classmethod
    def sanitize_generated_output(
        cls,
        generated_code: str,
    ) -> dict[str, Any]:
        """
        Safely prepare generated model output for the API response.

        Generated code is intentionally returned because it is the
        primary output of the CodeAI generation endpoint.

        Internal prompts, payloads, security results, and grounding
        information are never included here.
        """
        if not isinstance(generated_code, str):
            raise ValueError(
                "Generated model output must be a string"
            )
        generated_code = generated_code.strip()

        if not generated_code:
            raise ValueError(
                "Generated model output is empty"
            )
        return {
            "generated_code": generated_code,
        }

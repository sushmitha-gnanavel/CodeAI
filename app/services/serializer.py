from typing import Any
import json
class PayloadSerializer:
    """
    Serializes the internal CodeAI payload into a deterministic
    representation for downstream pipeline stages.

    This serializer does NOT perform security validation.
    Security checks belong to the Security Gateway stage.
    """
    @staticmethod
    def serialize(
        payload: dict[str, Any],
    ) -> str:
        """
        Convert the internal payload into deterministic JSON.
        """
        if not isinstance(payload, dict):
            raise TypeError(
                "Payload must be a dictionary"
            )
        try:
            return json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Payload serialization failed: {exc}"
            ) from exc
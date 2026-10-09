from abc import ABC, abstractmethod
from typing import Any


class VisionGenerationError(Exception):
    """Raised when vision-model processing fails."""
    pass


class VisionAdapter(ABC):
    @abstractmethod
    async def analyze_image(
        self,
        image_bytes: bytes,
        filename: str | None,
        context: dict[str, Any] | None = None,
    ) -> str:
        """Analyze an image and return textual visual context."""
        raise NotImplementedError

    async def close(self) -> None:
        return None
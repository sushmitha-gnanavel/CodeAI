from abc import ABC, abstractmethod
from typing import Any


class ModelGenerationError(Exception):
    """
    Raised when AI model generation fails.
    """

    pass


class ModelAdapter(ABC):
    """
    Abstract interface for AI model providers.

    The rest of CodeAI should depend on this interface,
    not directly on a specific model implementation.
    """

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        context: dict[str, Any],
    ) -> str:
        """
        Generate code using the supplied prompt and context.
        """
        raise NotImplementedError

    async def close(self) -> None:
        """
        Release resources owned by the model adapter.

        Providers that do not own external resources can use
        the default implementation.
        """
        return None
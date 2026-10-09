from functools import lru_cache

from app.ai.model_adapter import ModelAdapter
from app.ai.qwen_client import QwenClient
from app.core.config import settings
from app.ai.vision_adapter import VisionAdapter
from app.ai.vision_client import QwenVisionClient


class UnsupportedModelProviderError(ValueError):
    """
    Raised when CodeAI is configured with an unsupported AI provider.
    """

    pass


@lru_cache(maxsize=1)
def get_vision_adapter() -> VisionAdapter:
    provider = settings.MODEL_PROVIDER.strip().lower()

    if provider == "qwen":
        return QwenVisionClient(
            model_name=settings.QWEN_VISION_MODEL_NAME,
            host=settings.OLLAMA_HOST,
        )

    raise UnsupportedModelProviderError(
        f"Unsupported model provider: {settings.MODEL_PROVIDER}"
    )


@lru_cache(maxsize=1)
def get_model_adapter() -> ModelAdapter:
    """
    Return the configured AI model adapter.

    The adapter is cached so that the same model client is reused
    across requests within the application process.
    """

    provider = settings.MODEL_PROVIDER.strip().lower()

    if provider == "qwen":
        return QwenClient(
            model_name=settings.QWEN_MODEL_NAME,
            host=settings.OLLAMA_HOST,
        )

    raise UnsupportedModelProviderError(
        f"Unsupported model provider: {settings.MODEL_PROVIDER}"
    )
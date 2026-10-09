import pytest

from app.ai.dependencies import (
    UnsupportedModelProviderError,
    get_model_adapter,
)
from app.ai.qwen_client import QwenClient
from app.core.config import settings


@pytest.fixture(autouse=True)
def clear_model_adapter_cache():
    """
    Clear the cached model adapter before and after every test.
    """

    get_model_adapter.cache_clear()

    yield

    get_model_adapter.cache_clear()


def test_get_model_adapter_returns_qwen_client(monkeypatch):

    monkeypatch.setattr(
        settings,
        "MODEL_PROVIDER",
        "qwen",
    )

    monkeypatch.setattr(
        settings,
        "QWEN_MODEL_NAME",
        "qwen2.5-coder:7b",
    )

    monkeypatch.setattr(
        settings,
        "OLLAMA_HOST",
        "http://127.0.0.1:11434",
    )

    adapter = get_model_adapter()

    assert isinstance(adapter, QwenClient)

    assert adapter.model_name == (
        "qwen2.5-coder:7b"
    )


def test_get_model_adapter_accepts_case_insensitive_provider(
    monkeypatch,
):

    monkeypatch.setattr(
        settings,
        "MODEL_PROVIDER",
        " QWEN ",
    )

    adapter = get_model_adapter()

    assert isinstance(adapter, QwenClient)


def test_get_model_adapter_rejects_unsupported_provider(
    monkeypatch,
):

    monkeypatch.setattr(
        settings,
        "MODEL_PROVIDER",
        "unknown",
    )

    with pytest.raises(
        UnsupportedModelProviderError,
        match="Unsupported model provider",
    ):
        get_model_adapter()


def test_get_model_adapter_returns_cached_instance(
    monkeypatch,
):

    monkeypatch.setattr(
        settings,
        "MODEL_PROVIDER",
        "qwen",
    )

    first_adapter = get_model_adapter()
    second_adapter = get_model_adapter()

    assert first_adapter is second_adapter


def test_get_model_adapter_cache_info():

    get_model_adapter()

    cache_info = get_model_adapter.cache_info()

    assert cache_info.misses == 1
    assert cache_info.hits == 0

    get_model_adapter()

    cache_info = get_model_adapter.cache_info()

    assert cache_info.misses == 1
    assert cache_info.hits == 1
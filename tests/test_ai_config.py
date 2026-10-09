import pytest
from pydantic import ValidationError

from app.core.config import Settings, settings


def test_ai_configuration_defaults():

    assert settings.MODEL_PROVIDER == "qwen"

    assert settings.QWEN_MODEL_NAME == (
        "qwen2.5-coder:7b"
    )

    assert settings.OLLAMA_HOST == (
        "http://127.0.0.1:11434"
    )


def test_model_provider_is_normalized():

    config = Settings(
        MODEL_PROVIDER=" QWEN ",
    )

    assert config.MODEL_PROVIDER == "qwen"


def test_model_provider_rejects_unsupported_provider():

    with pytest.raises(
        ValidationError,
        match="Unsupported MODEL_PROVIDER",
    ):
        Settings(
            MODEL_PROVIDER="unknown",
        )


def test_model_provider_rejects_empty_value():

    with pytest.raises(
        ValidationError,
        match="MODEL_PROVIDER cannot be empty",
    ):
        Settings(
            MODEL_PROVIDER="   ",
        )


def test_qwen_model_name_rejects_empty_value():

    with pytest.raises(
        ValidationError,
        match="QWEN_MODEL_NAME cannot be empty",
    ):
        Settings(
            QWEN_MODEL_NAME="   ",
        )


def test_ollama_host_accepts_valid_http_url():

    config = Settings(
        OLLAMA_HOST="http://localhost:11434/",
    )

    assert config.OLLAMA_HOST == (
        "http://localhost:11434"
    )


def test_ollama_host_accepts_valid_https_url():

    config = Settings(
        OLLAMA_HOST="https://ollama.example.com/",
    )

    assert config.OLLAMA_HOST == (
        "https://ollama.example.com"
    )


def test_ollama_host_rejects_invalid_url():

    with pytest.raises(
        ValidationError,
        match="OLLAMA_HOST must be a valid HTTP or HTTPS URL",
    ):
        Settings(
            OLLAMA_HOST="not-a-url",
        )


def test_ollama_host_rejects_empty_value():

    with pytest.raises(
        ValidationError,
        match="OLLAMA_HOST cannot be empty",
    ):
        Settings(
            OLLAMA_HOST="   ",
        )
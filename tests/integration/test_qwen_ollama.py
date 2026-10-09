import pytest

from app.ai.qwen_client import QwenClient


@pytest.mark.integration
@pytest.mark.asyncio
async def test_qwen_ollama_generates_code():
    client = QwenClient(
        model_name="qwen2.5-coder:7b",
        host="http://127.0.0.1:11434",
    )

    result = await client.generate(
        prompt=(
            "Write a Python function called add_numbers "
            "that accepts two numbers and returns their sum. "
            "Return only the Python code."
        ),
        context={
            "languages": ["python"],
        },
    )

    assert isinstance(result, str)
    assert result.strip()

    assert "def" in result
    assert "add_numbers" in result

import pytest

from app.ai.model_adapter import ModelGenerationError
from app.ai.qwen_client import QwenClient


class FakeMessage:
    def __init__(self, content):
        self.content = content


class FakeResponse:
    def __init__(self, message):
        self.message = message


class FakeAsyncClient:
    def __init__(self, response=None, exception=None):
        self.response = response
        self.exception = exception
        self.calls = []

    async def chat(self, model, messages):
        self.calls.append(
            {
                "model": model,
                "messages": messages,
            }
        )

        if self.exception:
            raise self.exception

        return self.response


def create_qwen_client(monkeypatch, fake_client):
    monkeypatch.setattr(
        "app.ai.qwen_client.AsyncClient",
        lambda host: fake_client,
    )

    return QwenClient(
        model_name="qwen2.5-coder:7b",
        host="http://127.0.0.1:11434",
    )


@pytest.mark.asyncio
async def test_qwen_client_returns_model_output(monkeypatch):
    fake_client = FakeAsyncClient(
        response=FakeResponse(
            FakeMessage('print("Hello")')
        )
    )

    client = create_qwen_client(monkeypatch, fake_client)

    result = await client.generate(
        prompt="Write hello world in Python",
        context={},
    )

    assert result == 'print("Hello")'


@pytest.mark.asyncio
async def test_qwen_client_strips_model_output(monkeypatch):
    fake_client = FakeAsyncClient(
        response=FakeResponse(
            FakeMessage(
                '\n\n```python\nprint("Hello")\n```\n\n'
            )
        )
    )

    client = create_qwen_client(monkeypatch, fake_client)

    result = await client.generate(
        prompt="Write hello world in Python",
        context={},
    )

    assert result == '```python\nprint("Hello")\n```'


@pytest.mark.asyncio
async def test_qwen_client_rejects_empty_prompt(monkeypatch):
    fake_client = FakeAsyncClient()

    client = create_qwen_client(monkeypatch, fake_client)

    with pytest.raises(
        ModelGenerationError,
        match="Model prompt cannot be empty",
    ):
        await client.generate(
            prompt="",
            context={},
        )

    assert fake_client.calls == []


@pytest.mark.asyncio
async def test_qwen_client_rejects_whitespace_prompt(monkeypatch):
    fake_client = FakeAsyncClient()

    client = create_qwen_client(monkeypatch, fake_client)

    with pytest.raises(
        ModelGenerationError,
        match="Model prompt cannot be empty",
    ):
        await client.generate(
            prompt="   ",
            context={},
        )

    assert fake_client.calls == []


@pytest.mark.asyncio
async def test_qwen_client_rejects_non_string_prompt(monkeypatch):
    fake_client = FakeAsyncClient()

    client = create_qwen_client(monkeypatch, fake_client)

    with pytest.raises(
        ModelGenerationError,
        match="Model prompt cannot be empty",
    ):
        await client.generate(
            prompt=None,
            context={},
        )

    assert fake_client.calls == []


@pytest.mark.asyncio
async def test_qwen_client_rejects_missing_message(monkeypatch):
    fake_client = FakeAsyncClient(
        response=FakeResponse(None)
    )

    client = create_qwen_client(monkeypatch, fake_client)

    with pytest.raises(
        ModelGenerationError,
        match="Ollama returned no message",
    ):
        await client.generate(
            prompt="Generate Python code",
            context={},
        )


@pytest.mark.asyncio
async def test_qwen_client_rejects_empty_model_output(monkeypatch):
    fake_client = FakeAsyncClient(
        response=FakeResponse(
            FakeMessage("")
        )
    )

    client = create_qwen_client(monkeypatch, fake_client)

    with pytest.raises(
        ModelGenerationError,
        match="Ollama returned empty model output",
    ):
        await client.generate(
            prompt="Generate Python code",
            context={},
        )


@pytest.mark.asyncio
async def test_qwen_client_rejects_whitespace_model_output(monkeypatch):
    fake_client = FakeAsyncClient(
        response=FakeResponse(
            FakeMessage("   \n\t ")
        )
    )

    client = create_qwen_client(monkeypatch, fake_client)

    with pytest.raises(
        ModelGenerationError,
        match="Ollama returned empty model output",
    ):
        await client.generate(
            prompt="Generate Python code",
            context={},
        )


@pytest.mark.asyncio
async def test_qwen_client_rejects_non_string_model_output(monkeypatch):
    fake_client = FakeAsyncClient(
        response=FakeResponse(
            FakeMessage(None)
        )
    )

    client = create_qwen_client(monkeypatch, fake_client)

    with pytest.raises(
        ModelGenerationError,
        match="Ollama returned empty model output",
    ):
        await client.generate(
            prompt="Generate Python code",
            context={},
        )


@pytest.mark.asyncio
async def test_qwen_client_wraps_ollama_exception(monkeypatch):
    fake_client = FakeAsyncClient(
        exception=RuntimeError("Ollama connection failed")
    )

    client = create_qwen_client(monkeypatch, fake_client)

    with pytest.raises(
        ModelGenerationError,
        match="Qwen generation failed: Ollama connection failed",
    ):
        await client.generate(
            prompt="Generate Python code",
            context={},
        )


@pytest.mark.asyncio
async def test_qwen_client_preserves_model_generation_error(monkeypatch):
    fake_client = FakeAsyncClient(
        exception=ModelGenerationError(
            "Original generation error"
        )
    )

    client = create_qwen_client(monkeypatch, fake_client)

    with pytest.raises(
        ModelGenerationError,
        match="Original generation error",
    ):
        await client.generate(
            prompt="Generate Python code",
            context={},
        )


@pytest.mark.asyncio
async def test_qwen_client_uses_configured_model_and_host(monkeypatch):
    fake_client = FakeAsyncClient(
        response=FakeResponse(
            FakeMessage("print('test')")
        )
    )

    captured = {}

    def fake_async_client(host):
        captured["host"] = host
        return fake_client

    monkeypatch.setattr(
        "app.ai.qwen_client.AsyncClient",
        fake_async_client,
    )

    client = QwenClient(
        model_name="custom-qwen-model",
        host="http://localhost:9999",
    )

    await client.generate(
        prompt="Generate code",
        context={},
    )

    assert captured["host"] == "http://localhost:9999"

    assert len(fake_client.calls) == 1
    assert fake_client.calls[0]["model"] == "custom-qwen-model"


@pytest.mark.asyncio
async def test_qwen_client_sends_prompt_as_user_message(monkeypatch):
    fake_client = FakeAsyncClient(
        response=FakeResponse(
            FakeMessage("print('hello')")
        )
    )

    client = create_qwen_client(monkeypatch, fake_client)

    prompt = "Generate a Python hello world program"

    await client.generate(
        prompt=prompt,
        context={"languages": ["python"]},
    )

    assert len(fake_client.calls) == 1

    messages = fake_client.calls[0]["messages"]

    assert messages == [
        {
            "role": "user",
            "content": prompt,
        }
    ]


@pytest.mark.asyncio
async def test_qwen_client_close_closes_underlying_client(
    monkeypatch,
):
    class FakeAsyncClient:
        def __init__(self, host):
            self.host = host
            self.closed = False

        async def close(self):
            self.closed = True

    fake_client = FakeAsyncClient(
        "http://127.0.0.1:11434"
    )

    monkeypatch.setattr(
        "app.ai.qwen_client.AsyncClient",
        lambda host: fake_client,
    )

    client = QwenClient()

    await client.close()

    assert fake_client.closed is True


@pytest.mark.asyncio
async def test_qwen_client_close_handles_client_without_close(
    monkeypatch,
):
    class FakeAsyncClient:
        def __init__(self, host):
            self.host = host

    fake_client = FakeAsyncClient(
        "http://127.0.0.1:11434"
    )

    monkeypatch.setattr(
        "app.ai.qwen_client.AsyncClient",
        lambda host: fake_client,
    )

    client = QwenClient()

    await client.close()
import pytest

from app.ai.model_adapter import ModelAdapter


class FakeAdapter(ModelAdapter):

    async def generate(
        self,
        prompt: str,
        context: dict,
    ) -> str:
        return "generated"


@pytest.mark.asyncio
async def test_model_adapter_default_close():

    adapter = FakeAdapter()

    result = await adapter.close()

    assert result is None

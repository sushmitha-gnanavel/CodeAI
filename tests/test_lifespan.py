import pytest
from fastapi import FastAPI

from app.main import lifespan


class FakeAdapter:

    def __init__(self):
        self.closed = False

    async def close(self):
        self.closed = True


@pytest.mark.asyncio
async def test_lifespan_closes_model_adapter(monkeypatch):

    adapter = FakeAdapter()

    def fake_get_model_adapter():
        return adapter

    fake_get_model_adapter.cache_clear = lambda: None

    monkeypatch.setattr(
        "app.main.get_model_adapter",
        fake_get_model_adapter,
    )

    app = FastAPI()

    async with lifespan(app):

        assert app.state.model_adapter is adapter
        assert adapter.closed is False

    assert adapter.closed is True


@pytest.mark.asyncio
async def test_lifespan_initializes_model_adapter(monkeypatch):

    adapter = FakeAdapter()

    def fake_get_model_adapter():
        return adapter

    fake_get_model_adapter.cache_clear = lambda: None

    monkeypatch.setattr(
        "app.main.get_model_adapter",
        fake_get_model_adapter,
    )

    app = FastAPI()

    async with lifespan(app):

        assert hasattr(
            app.state,
            "model_adapter",
        )

        assert app.state.model_adapter is adapter
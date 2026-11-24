from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.ai.dependencies import get_model_adapter
from app.api.generate import router
from app.api.workflows import router as workflows_router
from app.core.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    adapter = get_model_adapter()

    app.state.model_adapter = adapter

    try:
        yield
    finally:
        await adapter.close()
        get_model_adapter.cache_clear()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage the application-wide model adapter lifecycle.
    """

    adapter = get_model_adapter()

    app.state.model_adapter = adapter

    try:
        yield
    finally:
        await adapter.close()
        get_model_adapter.cache_clear()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.API_VERSION,
    description="Secure AI Code Generation API",
    lifespan=lifespan,
)

app.include_router(router)
app.include_router(workflows_router)

@app.get("/")
async def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.API_VERSION,
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
    }
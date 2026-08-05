"""Vector service FastAPI application entry point (M2-T3)."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.qdrant_store import bootstrap_collections, get_qdrant_client
from app.routes.embed import router as embed_router
from app.routes.search import router as search_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Bootstrap Qdrant collections on startup.

    Args:
        app: FastAPI application instance.

    Yields:
        None — control returns to FastAPI for request handling.
    """
    logger.info("Vector service starting up — bootstrapping Qdrant collections...")
    client = get_qdrant_client()
    bootstrap_collections(client)
    logger.info("Qdrant bootstrap complete. Collections ready.")
    yield
    logger.info("Vector service shutting down.")


app = FastAPI(
    title="Chronoscope Vector Service",
    description=(
        "CLIP ViT-B/32 embedding service with Qdrant indexing. "
        "Provides /v1/embed and /v1/search endpoints for text and image similarity."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(embed_router, prefix="/v1/embed", tags=["embed"])
app.include_router(search_router, prefix="/v1/search", tags=["search"])


@app.get("/health", tags=["ops"])
async def health() -> dict[str, str]:
    """Health check endpoint.

    Returns:
        Status dict.
    """
    return {"status": "ok", "service": "vector-service"}

"""Graph service FastAPI application (M3-T1)."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.neo4j_driver import close_driver, init_driver
from app.routes import router

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Connect to Neo4j and apply schema on startup; close on shutdown."""
    await init_driver()
    yield
    await close_driver()


app = FastAPI(
    title="Chronoscope Graph Service",
    description="Bi-temporal knowledge graph API backed by Neo4j.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(router, prefix="/v1/graph", tags=["graph"])


@app.get("/health", tags=["ops"])
async def health() -> dict:
    """Health check."""
    return {"status": "ok", "service": "graph-service"}

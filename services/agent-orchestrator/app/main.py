"""Agent orchestrator FastAPI application."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from app.case_state import CaseState, CaseStatus
from app.graph import run_case

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup/shutdown lifecycle."""
    logger.info("Agent orchestrator starting up.")
    yield
    logger.info("Agent orchestrator shutting down.")


app = FastAPI(
    title="Chronoscope Agent Orchestrator",
    description="Supervisor + LangGraph agent pipeline for evidence analysis.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.post("/v1/cases/{case_id}/run", response_model=CaseState)
async def run_case_endpoint(
    case_id: str,
    initial_state: CaseState,
) -> CaseState:
    """Trigger the full agent orchestration pipeline for a case.

    Args:
        case_id: Path parameter — must match initial_state.case_id.
        initial_state: CaseState with raw_text and/or artifact_ids populated.

    Returns:
        Final CaseState after all agents have completed.

    Raises:
        HTTPException 400: If case_id mismatch.
    """
    if initial_state.case_id != case_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Path case_id '{case_id}' does not match body case_id '{initial_state.case_id}'.",
        )

    result = await run_case(initial_state)
    return result


@app.get("/health", tags=["ops"])
async def health() -> dict:
    """Health check."""
    return {"status": "ok", "service": "agent-orchestrator"}

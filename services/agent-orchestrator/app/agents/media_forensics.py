"""Media Forensics Agent — wires the deepfake-detector endpoint into CaseState (M3-T5).

Calls the model-server /v1/analyze-image endpoint for each artifact ID in the case.
Results are cached by content hash so re-ingesting the same image does not
trigger recomputation (acceptance criterion M3-T5).
"""

from __future__ import annotations

import hashlib
import logging
from typing import Any

import httpx

from app.case_state import CaseState, MediaForensicsResult

logger = logging.getLogger(__name__)

MODEL_SERVER_URL = "http://model-server:8002"
API_GATEWAY_URL = "http://api-gateway:8000"

# In-process cache keyed by artifact SHA-256; in production use Redis.
_forensics_cache: dict[str, MediaForensicsResult] = {}


async def _fetch_artifact_bytes(artifact_id: str) -> tuple[bytes, str]:
    """Retrieve artifact bytes and SHA-256 from the ingestion service via API gateway.

    Args:
        artifact_id: UUID of the artifact stored in the system.

    Returns:
        Tuple of (raw_bytes, sha256_hex).

    Raises:
        httpx.HTTPError: If the artifact cannot be fetched.
    """
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(f"{API_GATEWAY_URL}/artifacts/{artifact_id}/download")
        resp.raise_for_status()
        raw = resp.content
        sha256 = hashlib.sha256(raw).hexdigest()
        return raw, sha256


async def _call_analyze_image(artifact_id: str, image_bytes: bytes) -> dict[str, Any]:
    """Call model-server /v1/analyze-image and return the raw response dict.

    Args:
        artifact_id: UUID for logging.
        image_bytes: Raw image bytes to analyse.

    Returns:
        Dict with keys: score, heatmap_ref, regions.
    """
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            f"{MODEL_SERVER_URL}/v1/analyze-image",
            files={"file": (f"{artifact_id}.jpg", image_bytes, "image/jpeg")},
        )
        resp.raise_for_status()
        return resp.json()


async def media_forensics_agent(state: CaseState) -> CaseState:
    """LangGraph node: run deepfake detection on each artifact in the case.

    Results are cached by SHA-256 hash. If an artifact was previously analysed,
    the cached result is reused without calling the model server again.

    Args:
        state: Current CaseState. Reads artifact_ids, writes to media_forensics.

    Returns:
        Updated CaseState with media_forensics populated.
    """
    if not state.artifact_ids:
        logger.info("case=%s media_forensics: no artifacts to process.", state.case_id)
        return state

    results = []
    for artifact_id in state.artifact_ids:
        try:
            raw_bytes, sha256 = await _fetch_artifact_bytes(artifact_id)
        except Exception as exc:
            logger.warning("case=%s media_forensics: cannot fetch artifact %s: %s", state.case_id, artifact_id, exc)
            state.errors.append(f"media_forensics: fetch failed for {artifact_id}: {exc}")
            continue

        # Cache hit — skip recomputation (M3-T5 acceptance criterion)
        if sha256 in _forensics_cache:
            cached = _forensics_cache[sha256]
            logger.info(
                "case=%s media_forensics: cache HIT for artifact %s (sha256=%s...)",
                state.case_id, artifact_id, sha256[:12],
            )
            results.append(MediaForensicsResult(**cached.model_dump(), cached=True))
            continue

        # Cache miss — call the model server
        try:
            raw_result = await _call_analyze_image(artifact_id, raw_bytes)
            result = MediaForensicsResult(
                artifact_id=artifact_id,
                score=float(raw_result.get("score", 0.0)),
                heatmap_ref=raw_result.get("heatmap_ref"),
                regions=raw_result.get("regions", []),
                cached=False,
            )
            _forensics_cache[sha256] = result
            results.append(result)
            logger.info(
                "case=%s media_forensics: artifact=%s score=%.3f",
                state.case_id, artifact_id, result.score,
            )
        except Exception as exc:
            logger.error("case=%s media_forensics: analysis failed for %s: %s", state.case_id, artifact_id, exc)
            state.errors.append(f"media_forensics: analysis failed for {artifact_id}: {exc}")

    state.media_forensics = results
    return state

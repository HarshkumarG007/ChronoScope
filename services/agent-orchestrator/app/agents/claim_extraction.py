"""Claim Extraction Agent (M3-T2).

Extracts structured {subject, predicate, object, asserted_time, source, confidence}
claims from raw evidence text using constrained JSON decoding. On schema validation
failure, performs one repair retry with the validation error appended.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

import httpx
from pydantic import ValidationError

from app.case_state import CaseState, CaseStatus, ExtractedClaim

logger = logging.getLogger(__name__)

MODEL_SERVER_URL = "http://model-server:8002"

# ── Prompt templates ─────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """You are a structured claim-extraction system.
Given evidence text, extract factual claims as a JSON array.
Each claim MUST follow this exact schema — no deviations:

[
  {
    "subject": "<entity name>",
    "predicate": "<relationship verb phrase>",
    "object": "<entity name or description>",
    "asserted_time": "<ISO 8601 datetime or YYYY-MM-DD>",
    "source": "<URL or 'inline'>",
    "confidence": <float 0.0-1.0>
  }
]

Return ONLY the JSON array. No commentary, no markdown fences."""

_REPAIR_SUFFIX = (
    "\n\nYour previous response failed schema validation with this error:\n{error}\n\n"
    "Fix the JSON and return only the corrected array."
)


# ── LLM call helper ─────────────────────────────────────────────────────────

async def _call_llm(prompt: str, system: str, max_tokens: int = 1024) -> str:
    """Call the model-server /v1/generate endpoint.

    Args:
        prompt: User-facing prompt text.
        system: System prompt.
        max_tokens: Token budget for response.

    Returns:
        Raw LLM response text.

    Raises:
        httpx.HTTPError: On network or HTTP failure.
    """
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            f"{MODEL_SERVER_URL}/v1/generate",
            json={
                "model": "worker",
                "system": system,
                "prompt": prompt,
                "max_tokens": max_tokens,
                "temperature": 0.1,  # Low for deterministic structured output
            },
        )
        resp.raise_for_status()
        return resp.json()["text"]


# ── Claim parsing / validation ───────────────────────────────────────────────

def _parse_claims(raw: str, source: str) -> list[ExtractedClaim]:
    """Parse and validate the LLM's JSON response into ExtractedClaim objects.

    Args:
        raw: Raw LLM response string.
        source: Provenance string to inject into each claim.

    Returns:
        List of validated ExtractedClaim instances.

    Raises:
        ValueError: If JSON cannot be parsed.
        ValidationError: If any claim fails Pydantic validation.
    """
    # Strip markdown fences if the model added them despite instructions
    clean = raw.strip()
    if clean.startswith("```"):
        lines = clean.split("\n")
        clean = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

    data: list[Any] = json.loads(clean)
    if not isinstance(data, list):
        raise ValueError(f"Expected a JSON array, got {type(data).__name__}.")

    claims = []
    for i, item in enumerate(data):
        # Ensure source is populated
        item.setdefault("source", source)
        item.setdefault("confidence", 0.8)
        claims.append(ExtractedClaim.model_validate(item))
    return claims


# ── Agent entry point ────────────────────────────────────────────────────────

async def claim_extraction_agent(state: CaseState) -> CaseState:
    """LangGraph-compatible agent node: extract claims from state.raw_text.

    Implements one repair retry on schema validation failure (spec M3-T2).

    Args:
        state: Current CaseState. Reads raw_text, writes to claims.

    Returns:
        Updated CaseState with extracted claims (or error logged).
    """
    if not state.raw_text.strip():
        state.errors.append("claim_extraction: raw_text is empty, skipping.")
        return state

    prompt = f"Extract all factual claims from the following evidence text:\n\n{state.raw_text}"

    # Attempt 1
    try:
        raw_response = await _call_llm(prompt, _SYSTEM_PROMPT)
        claims = _parse_claims(raw_response, source=state.case_id)
        state.claims = claims
        logger.info(
            "case=%s claim_extraction extracted %d claims on first attempt.",
            state.case_id, len(claims),
        )
    except (json.JSONDecodeError, ValueError, ValidationError) as first_err:
        logger.warning(
            "case=%s claim_extraction first attempt failed: %s — retrying with repair prompt.",
            state.case_id, first_err,
        )
        # Attempt 2 (repair)
        repair_prompt = prompt + _REPAIR_SUFFIX.format(error=str(first_err))
        try:
            raw_response2 = await _call_llm(repair_prompt, _SYSTEM_PROMPT)
            claims = _parse_claims(raw_response2, source=state.case_id)
            state.claims = claims
            logger.info(
                "case=%s claim_extraction repaired — %d claims extracted.",
                state.case_id, len(claims),
            )
        except Exception as second_err:
            logger.error(
                "case=%s claim_extraction repair failed: %s. Degrading to empty claims.",
                state.case_id, second_err,
            )
            state.errors.append(f"claim_extraction: {second_err}")
            state.claims = []
    except Exception as exc:
        logger.error("case=%s claim_extraction unexpected error: %s", state.case_id, exc)
        state.errors.append(f"claim_extraction: {exc}")

    return state

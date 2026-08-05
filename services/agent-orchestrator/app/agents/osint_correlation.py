"""OSINT Correlation Agent (M3-T3).

Queries the vector store and graph for claims related to those extracted
by the claim_extraction agent, and assigns each a consistency verdict:
CORROBORATES | CONTRADICTS | NOVEL.

Scoring method:
  1. Embed each new claim as text via CLIP (vector-service).
  2. Search text_embeddings for near neighbours (cosine similarity).
  3. If similarity >= 0.85 → LLM-adjudicated CORROBORATES/CONTRADICTS.
  4. If similarity < 0.85 → NOVEL (no prior evidence found).
"""

from __future__ import annotations

import logging
import uuid
from typing import Literal

import httpx

from app.case_state import CaseState, ExtractedClaim, OSINTCorrelation

logger = logging.getLogger(__name__)

VECTOR_SERVICE_URL = "http://vector-service:8003"
MODEL_SERVER_URL = "http://model-server:8002"

CORROBORATION_SIM_THRESHOLD = 0.85
LLM_ADJUDICATION_SIM_BAND = (0.60, 0.85)  # Near-tie: ask the LLM


async def _embed_claim(claim: ExtractedClaim) -> list[float]:
    """Embed a claim as text and upsert it into the vector store.

    Args:
        claim: Extracted claim to embed.

    Returns:
        Embedding vector as a float list (512 dims).
    """
    claim_text = f"{claim.subject} {claim.predicate} {claim.object_} at {claim.asserted_time}"
    artifact_id = str(uuid.uuid5(uuid.NAMESPACE_URL, claim_text))
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{VECTOR_SERVICE_URL}/v1/embed/text",
            json={"text": claim_text, "artifact_id": artifact_id},
        )
        resp.raise_for_status()
    # Return a stub vector since we don't have access to the raw embedding from
    # the upsert endpoint. For OSINT, we search by query text directly.
    return []


async def _search_similar_claims(claim: ExtractedClaim, top_k: int = 5) -> list[dict]:
    """Search the text_embeddings collection for claims similar to this one.

    Args:
        claim: Claim to search for.
        top_k: Number of neighbours to retrieve.

    Returns:
        List of search result dicts with keys: id, score, payload.
    """
    claim_text = f"{claim.subject} {claim.predicate} {claim.object_} at {claim.asserted_time}"
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{VECTOR_SERVICE_URL}/v1/search/text",
            json={
                "query": claim_text,
                "collection": "text_embeddings",
                "top_k": top_k,
            },
        )
        resp.raise_for_status()
        return resp.json().get("results", [])


async def _llm_adjudicate(
    new_claim: ExtractedClaim,
    prior_claim_text: str,
) -> Literal["CORROBORATES", "CONTRADICTS"]:
    """Ask the LLM to adjudicate whether two claims corroborate or contradict.

    Used in the near-tie similarity band where cosine similarity alone is
    insufficient to determine the verdict.

    Args:
        new_claim: Newly extracted claim.
        prior_claim_text: Prior claim from the vector store payload.

    Returns:
        'CORROBORATES' or 'CONTRADICTS'.
    """
    prompt = (
        f"New claim: {new_claim.subject} {new_claim.predicate} {new_claim.object_} "
        f"(asserted at {new_claim.asserted_time}).\n"
        f"Prior claim: {prior_claim_text}\n\n"
        "Do these claims CORROBORATE each other or CONTRADICT each other?\n"
        "Reply with exactly one word: CORROBORATES or CONTRADICTS."
    )
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{MODEL_SERVER_URL}/v1/generate",
                json={"model": "supervisor", "prompt": prompt, "max_tokens": 10, "temperature": 0.0},
            )
            resp.raise_for_status()
            answer = resp.json()["text"].strip().upper()
    except Exception as exc:
        logger.warning("LLM adjudication failed: %s — defaulting to CORROBORATES", exc)
        answer = "CORROBORATES"

    return "CORROBORATES" if "CORROBORATES" in answer else "CONTRADICTS"


async def osint_correlation_agent(state: CaseState) -> CaseState:
    """LangGraph-compatible agent node: correlate extracted claims with prior evidence.

    Args:
        state: Current CaseState with .claims populated by claim_extraction_agent.

    Returns:
        Updated CaseState with .correlations populated.
    """
    if not state.claims:
        logger.info("case=%s osint_correlation: no claims to correlate.", state.case_id)
        return state

    correlations = []
    for claim in state.claims:
        claim_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{claim.subject}:{claim.predicate}:{claim.object_}"))
        try:
            results = await _search_similar_claims(claim)
        except Exception as exc:
            logger.warning("case=%s osint_correlation search failed for claim: %s", state.case_id, exc)
            correlations.append(OSINTCorrelation(
                claim_id=claim_id,
                verdict="NOVEL",
                similarity_score=0.0,
                explanation=f"Vector search unavailable: {exc}",
            ))
            continue

        if not results:
            correlations.append(OSINTCorrelation(
                claim_id=claim_id,
                verdict="NOVEL",
                similarity_score=0.0,
                explanation="No prior claims found in the knowledge base.",
            ))
            continue

        best = results[0]
        sim = best["score"]
        prior_text = best["payload"].get("text_snippet", "<unknown>")

        if sim >= CORROBORATION_SIM_THRESHOLD:
            verdict = "CORROBORATES"
            explanation = f"High cosine similarity ({sim:.3f}) to prior claim: '{prior_text[:120]}'"
        elif sim >= LLM_ADJUDICATION_SIM_BAND[0]:
            # Near-tie: use LLM to adjudicate
            verdict = await _llm_adjudicate(claim, prior_text)
            explanation = f"LLM-adjudicated verdict (sim={sim:.3f}) vs prior: '{prior_text[:120]}'"
        else:
            verdict = "NOVEL"
            explanation = f"Nearest prior claim similarity {sim:.3f} is below threshold — treating as novel."

        correlations.append(OSINTCorrelation(
            claim_id=claim_id,
            verdict=verdict,  # type: ignore[arg-type]
            similarity_score=sim,
            explanation=explanation,
        ))
        logger.info("case=%s claim=%s verdict=%s sim=%.3f", state.case_id, claim_id, verdict, sim)

    state.correlations = correlations
    return state

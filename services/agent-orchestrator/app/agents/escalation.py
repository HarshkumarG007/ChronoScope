"""Escalation Policy + Critic Agent (M3-T6).

Computes a disagreement delta across agent confidence scores. If the delta
exceeds the escalation threshold, loads the 14B critic model on-demand
via the VRAM-aware router and prompts it to argue the counter-position.
Sets CaseStatus.CONTESTED when critic confidence exceeds the accept threshold.

Escalation policy (documented here as ADR substitute):
  disagreement_delta = max(confidences) - min(confidences)
  IF disagreement_delta >= ESCALATION_THRESHOLD:
      → load critic (14B), generate counter-argument
      IF critic_confidence >= ACCEPT_THRESHOLD:
          status = CONTESTED
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.case_state import CaseState, CaseStatus, CriticArgument

logger = logging.getLogger(__name__)

MODEL_SERVER_URL = "http://model-server:8002"

# Escalation thresholds (documented policy — change via ADR)
ESCALATION_THRESHOLD: float = 0.30   # delta in agent confidence scores
ACCEPT_THRESHOLD: float = 0.70       # critic confidence to trigger CONTESTED status


def _compute_disagreement_delta(state: CaseState) -> float:
    """Compute the disagreement delta across all agent confidence scores.

    Gathers confidence scores from:
    - Extracted claims (extraction confidence)
    - OSINT correlations (similarity_score as proxy for agent certainty)
    - Media forensics (manipulation score inverted: 1 - score = authenticity confidence)

    Args:
        state: Current CaseState.

    Returns:
        Float delta (max_confidence - min_confidence). Returns 0.0 if fewer
        than two confidence readings are available.
    """
    scores: list[float] = []

    for claim in state.claims:
        scores.append(claim.confidence)

    for corr in state.correlations:
        scores.append(corr.similarity_score)

    for forensics in state.media_forensics:
        # A high manipulation score (close to 1.0) signals the forensics
        # agent is "confident" in manipulation. Invert to get authenticity confidence.
        scores.append(1.0 - forensics.score)

    if len(scores) < 2:
        return 0.0

    return max(scores) - min(scores)


async def _call_critic(state: CaseState) -> CriticArgument:
    """Load the 14B critic model and generate a counter-argument.

    The critic is prompted with the full case evidence summary and all
    extracted claims, then asked to argue the counter-position.

    Args:
        state: Current CaseState.

    Returns:
        CriticArgument with counter_position, reasoning, and critic_confidence.
    """
    claims_summary = "\n".join(
        f"- {c.subject} {c.predicate} {c.object_} (confidence={c.confidence:.2f})"
        for c in state.claims
    )
    forensics_summary = "\n".join(
        f"- Artifact {r.artifact_id}: manipulation score={r.score:.3f}"
        for r in state.media_forensics
    )

    prompt = f"""You are a skeptical analyst tasked with arguing the counter-position to the findings below.
Identify the strongest reasons these findings might be WRONG or MISLEADING.
Be specific and cite evidence gaps.

Case ID: {state.case_id}

Extracted Claims:
{claims_summary or '(none)'}

Media Forensics:
{forensics_summary or '(none)'}

Evidence Text (excerpt):
{state.raw_text[:1500]}

Provide:
1. Your counter-position (1-2 paragraphs)
2. Your confidence that the primary findings are incorrect (0.0-1.0)
3. Key reasoning

Format your response as:
COUNTER_POSITION: <text>
CONFIDENCE: <float>
REASONING: <text>"""

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{MODEL_SERVER_URL}/v1/generate",
                json={
                    "model": "critic",   # 14B model — router will swap if needed
                    "prompt": prompt,
                    "max_tokens": 512,
                    "temperature": 0.3,
                },
            )
            resp.raise_for_status()
            raw_text: str = resp.json()["text"]
    except Exception as exc:
        logger.error("Critic LLM call failed: %s", exc)
        return CriticArgument(
            counter_position="Critic unavailable.",
            critic_confidence=0.0,
            reasoning=str(exc),
        )

    # Parse structured response
    counter_position = ""
    confidence = 0.5
    reasoning = ""

    for line in raw_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("COUNTER_POSITION:"):
            counter_position = stripped[len("COUNTER_POSITION:"):].strip()
        elif stripped.startswith("CONFIDENCE:"):
            try:
                confidence = float(stripped[len("CONFIDENCE:"):].strip())
            except ValueError:
                confidence = 0.5
        elif stripped.startswith("REASONING:"):
            reasoning = stripped[len("REASONING:"):].strip()

    return CriticArgument(
        counter_position=counter_position or raw_text[:400],
        critic_confidence=max(0.0, min(1.0, confidence)),
        reasoning=reasoning or "See counter_position.",
    )


async def escalation_agent(state: CaseState) -> CaseState:
    """LangGraph node: compute disagreement and conditionally invoke critic.

    Args:
        state: Current CaseState with claims, correlations, and media_forensics.

    Returns:
        Updated CaseState. If escalated, .critic is populated and .status
        may be set to CONTESTED.
    """
    delta = _compute_disagreement_delta(state)
    logger.info("case=%s escalation: disagreement_delta=%.3f (threshold=%.2f)", state.case_id, delta, ESCALATION_THRESHOLD)

    if delta < ESCALATION_THRESHOLD:
        logger.info("case=%s escalation: below threshold — no escalation.", state.case_id)
        return state

    logger.info("case=%s escalation: TRIGGERED — loading 14B critic model.", state.case_id)

    critic_result = await _call_critic(state)
    state.critic = critic_result

    if critic_result.critic_confidence >= ACCEPT_THRESHOLD:
        state.status = CaseStatus.CONTESTED
        logger.warning(
            "case=%s status=CONTESTED — critic confidence=%.3f exceeds accept threshold=%.2f",
            state.case_id, critic_result.critic_confidence, ACCEPT_THRESHOLD,
        )
    else:
        logger.info(
            "case=%s escalation: critic confidence=%.3f below accept threshold — not contested.",
            state.case_id, critic_result.critic_confidence,
        )

    return state

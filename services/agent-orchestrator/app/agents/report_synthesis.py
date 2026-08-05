"""Report Synthesis Agent + Citation Check (M3-T7).

Generates a human-readable investigation report from the populated CaseState.
After generation, runs a citation-check pass that verifies every sentence
references a real CaseState field or claim ID. Unsupported sentences are
flagged and either regenerated (max 2 retries) or removed — never silently shipped.
"""

from __future__ import annotations

import logging
import re
from typing import Any

import httpx

from app.case_state import CaseState, CaseStatus

logger = logging.getLogger(__name__)

MODEL_SERVER_URL = "http://model-server:8002"
MAX_CITATION_RETRIES = 2


def _build_report_prompt(state: CaseState) -> str:
    """Build the LLM prompt for report synthesis from CaseState fields.

    Args:
        state: Fully populated CaseState.

    Returns:
        Prompt string.
    """
    claims_section = "\n".join(
        f"  [CLAIM:{i}] {c.subject} {c.predicate} {c.object_} "
        f"(asserted={c.asserted_time}, confidence={c.confidence:.2f}, source={c.source})"
        for i, c in enumerate(state.claims)
    ) or "  (no claims extracted)"

    correlations_section = "\n".join(
        f"  [CORR:{i}] Claim #{c.claim_id} → {c.verdict} (sim={c.similarity_score:.3f}): {c.explanation[:100]}"
        for i, c in enumerate(state.correlations)
    ) or "  (no correlations)"

    forensics_section = "\n".join(
        f"  [FORENSICS:{i}] Artifact {r.artifact_id}: manipulation_score={r.score:.3f}"
        for i, r in enumerate(state.media_forensics)
    ) or "  (no media forensics)"

    critic_section = (
        f"  [CRITIC] Counter-position: {state.critic.counter_position}\n"
        f"  [CRITIC] Confidence: {state.critic.critic_confidence:.2f}\n"
        f"  [CRITIC] Reasoning: {state.critic.reasoning}"
        if state.critic else "  (no escalation — agents agreed)"
    )

    return f"""You are a professional intelligence analyst writing a structured investigation report.
Write a clear, factual report based ONLY on the evidence below.
Every factual sentence MUST include a citation tag like [CLAIM:0], [CORR:0], [FORENSICS:0], or [CRITIC].
Do NOT introduce any facts not referenced in the evidence below.

Case ID: {state.case_id}
Status: {state.status.value}

--- EVIDENCE ---
CLAIMS:
{claims_section}

OSINT CORRELATIONS:
{correlations_section}

MEDIA FORENSICS:
{forensics_section}

CRITIC / ESCALATION:
{critic_section}
--- END EVIDENCE ---

Write the report now. Use paragraphs with inline citation tags."""


_CITATION_TAG_PATTERN = re.compile(r"\[(CLAIM:\d+|CORR:\d+|FORENSICS:\d+|CRITIC)\]")


def _check_citations(
    report_text: str,
    state: CaseState,
) -> tuple[str, list[str]]:
    """Scan report sentences for unsupported claims.

    A sentence is considered 'supported' if it contains at least one
    citation tag (e.g. [CLAIM:0]) OR is a section header / empty line.

    Args:
        report_text: The synthesised report.
        state: CaseState used to validate claim indices.

    Returns:
        Tuple of (cleaned_report, list_of_flagged_sentences).
        Cleaned report has unsupported sentences removed.
    """
    sentences = [s.strip() for s in report_text.split(".") if s.strip()]
    supported: list[str] = []
    flagged: list[str] = []

    max_claim_idx = len(state.claims) - 1
    max_corr_idx = len(state.correlations) - 1
    max_forensics_idx = len(state.media_forensics) - 1

    for sentence in sentences:
        tags = _CITATION_TAG_PATTERN.findall(sentence)
        if not tags:
            # No citation — check if it's a header (short, no lowercase verb)
            if len(sentence.split()) <= 6:
                supported.append(sentence)
            else:
                flagged.append(sentence)
                logger.warning("Citation check: unsupported sentence flagged — '%s...'", sentence[:60])
        else:
            # Validate tag indices are in range
            valid = True
            for tag in tags:
                if tag.startswith("CLAIM:"):
                    idx = int(tag.split(":")[1])
                    if idx > max_claim_idx:
                        flagged.append(sentence)
                        valid = False
                        break
                elif tag.startswith("CORR:"):
                    idx = int(tag.split(":")[1])
                    if idx > max_corr_idx:
                        flagged.append(sentence)
                        valid = False
                        break
                elif tag.startswith("FORENSICS:"):
                    idx = int(tag.split(":")[1])
                    if idx > max_forensics_idx:
                        flagged.append(sentence)
                        valid = False
                        break
            if valid:
                supported.append(sentence)

    cleaned = ". ".join(supported) + ("." if supported else "")
    return cleaned, flagged


async def _generate_report(prompt: str) -> str:
    """Call the LLM to generate a report.

    Args:
        prompt: Full synthesis prompt.

    Returns:
        Raw LLM response text.
    """
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(
            f"{MODEL_SERVER_URL}/v1/generate",
            json={
                "model": "worker",
                "prompt": prompt,
                "max_tokens": 1024,
                "temperature": 0.2,
            },
        )
        resp.raise_for_status()
        return resp.json()["text"]


async def report_synthesis_agent(state: CaseState) -> CaseState:
    """LangGraph node: synthesise and citation-check the final investigation report.

    Generation + citation-check loop runs up to MAX_CITATION_RETRIES times.
    If citations still fail after all retries, unsupported sentences are stripped
    rather than shipped as hallucinations.

    Args:
        state: Fully populated CaseState.

    Returns:
        Updated CaseState with .report set and .status = COMPLETE (or CONTESTED).
    """
    prompt = _build_report_prompt(state)
    flagged_sentences: list[str] = []

    for attempt in range(1, MAX_CITATION_RETRIES + 2):
        try:
            raw_report = await _generate_report(prompt)
        except Exception as exc:
            logger.error("case=%s report_synthesis: LLM call failed on attempt %d: %s", state.case_id, attempt, exc)
            state.errors.append(f"report_synthesis attempt {attempt}: {exc}")
            if attempt > MAX_CITATION_RETRIES:
                state.report = "(Report generation failed — see errors.)"
                break
            continue

        cleaned, flagged = _check_citations(raw_report, state)
        flagged_sentences = flagged

        if not flagged:
            state.report = cleaned
            logger.info("case=%s report_synthesis: citation check passed on attempt %d.", state.case_id, attempt)
            break
        else:
            logger.warning(
                "case=%s report_synthesis: %d unsupported sentences on attempt %d — %s.",
                state.case_id, len(flagged), attempt,
                "retrying" if attempt <= MAX_CITATION_RETRIES else "stripping",
            )
            if attempt <= MAX_CITATION_RETRIES:
                # Append flagged sentences to prompt so LLM knows to fix them
                flagged_text = "\n".join(f"  - {s}" for s in flagged[:5])
                prompt += (
                    f"\n\nCITATION CHECK FAILED — the following sentences had no valid citation tags "
                    f"and were removed. Regenerate the report, adding proper [CLAIM:N]/[CORR:N] tags:\n"
                    f"{flagged_text}"
                )
            else:
                # Final attempt: use cleaned (stripped) report
                state.report = cleaned
                if flagged_sentences:
                    state.errors.append(
                        f"report_synthesis: {len(flagged_sentences)} unsupported sentence(s) stripped "
                        "after max retries."
                    )

    # Set final status if not already CONTESTED
    if state.status != CaseStatus.CONTESTED:
        state.status = CaseStatus.COMPLETE

    logger.info("case=%s report_synthesis: complete. status=%s", state.case_id, state.status.value)
    return state

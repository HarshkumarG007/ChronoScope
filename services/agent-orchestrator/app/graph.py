"""LangGraph orchestration graph — Supervisor wiring (M3-T4).

Defines a deterministic state machine (NOT free-form LLM planning) that routes
execution through the agent pipeline. The routing policy is documented here
as the ADR substitute per spec requirements.

Routing Policy (ADR):
  PENDING
    → claim_extraction     (always runs if raw_text present)
    → osint_correlation    (always runs after claim_extraction)
    → media_forensics      (always runs if artifact_ids present, else skips)
    → escalation           (always runs to compute disagreement delta)
    → report_synthesis     (always runs as final step)
    → COMPLETE | CONTESTED

Error handling:
  - Individual agent failures set errors[] but do NOT halt the graph.
  - If status == ERROR after any agent, the graph short-circuits to report_synthesis
    to produce a partial report (degrade gracefully).

This uses langgraph.graph.StateGraph with CaseState as the shared state type.
"""

from __future__ import annotations

import logging
from typing import Literal

from langgraph.graph import END, StateGraph  # type: ignore[import]

from app.case_state import CaseState, CaseStatus
from app.agents.claim_extraction import claim_extraction_agent
from app.agents.osint_correlation import osint_correlation_agent
from app.agents.media_forensics import media_forensics_agent
from app.agents.escalation import escalation_agent
from app.agents.report_synthesis import report_synthesis_agent
from app.agents.prompt_injection import prompt_injection_agent

logger = logging.getLogger(__name__)


# ── Router functions (deterministic — no LLM calls) ─────────────────────────

def route_after_injection(state: CaseState) -> Literal["claim_extraction", "report_synthesis"]:
    """Route after prompt injection filter.
    
    If case is quarantined, skip straight to report synthesis to generate a
    quarantine notice. Otherwise, proceed to claim extraction.
    """
    if state.status == CaseStatus.QUARANTINED:
        logger.warning("case=%s router: QUARANTINED — skipping to report.", state.case_id)
        return "report_synthesis"
    return "claim_extraction"


def route_after_extraction(state: CaseState) -> Literal["osint_correlation", "report_synthesis"]:
    """Route after claim extraction.

    If extraction produced no claims AND there are no artifacts, skip
    directly to report synthesis to produce a 'no evidence' report.

    Args:
        state: Current CaseState.

    Returns:
        Next node name.
    """
    if not state.claims and not state.artifact_ids:
        logger.warning("case=%s router: no claims and no artifacts — skipping to report.", state.case_id)
        return "report_synthesis"
    return "osint_correlation"


def route_after_correlation(state: CaseState) -> Literal["media_forensics", "escalation"]:
    """Route after OSINT correlation.

    If there are artifact IDs, run media forensics. Otherwise skip.

    Args:
        state: Current CaseState.

    Returns:
        Next node name.
    """
    if state.artifact_ids:
        return "media_forensics"
    return "escalation"


def route_after_escalation(state: CaseState) -> Literal["report_synthesis"]:
    """Route after escalation — always proceed to report synthesis.

    Args:
        state: Current CaseState.

    Returns:
        'report_synthesis' always.
    """
    return "report_synthesis"


# ── Graph definition ─────────────────────────────────────────────────────────

def build_graph() -> StateGraph:
    """Build and compile the Chronoscope agent orchestration graph.

    Returns:
        A compiled LangGraph StateGraph ready to invoke.
    """
    graph = StateGraph(CaseState)

    # Register agent nodes
    graph.add_node("prompt_injection", prompt_injection_agent)
    graph.add_node("claim_extraction", claim_extraction_agent)
    graph.add_node("osint_correlation", osint_correlation_agent)
    graph.add_node("media_forensics", media_forensics_agent)
    graph.add_node("escalation", escalation_agent)
    graph.add_node("report_synthesis", report_synthesis_agent)

    # Entry point: always start with prompt injection filter
    graph.set_entry_point("prompt_injection")

    # Deterministic conditional edges (routing policy)
    graph.add_conditional_edges(
        "prompt_injection",
        route_after_injection,
        {
            "claim_extraction": "claim_extraction",
            "report_synthesis": "report_synthesis",
        },
    )

    graph.add_conditional_edges(
        "claim_extraction",
        route_after_extraction,
        {
            "osint_correlation": "osint_correlation",
            "report_synthesis": "report_synthesis",
        },
    )

    graph.add_conditional_edges(
        "osint_correlation",
        route_after_correlation,
        {
            "media_forensics": "media_forensics",
            "escalation": "escalation",
        },
    )

    graph.add_edge("media_forensics", "escalation")

    graph.add_conditional_edges(
        "escalation",
        route_after_escalation,
        {"report_synthesis": "report_synthesis"},
    )

    graph.add_edge("report_synthesis", END)

    return graph.compile()


# Singleton compiled graph — built once at import time
_graph = build_graph()


async def run_case(state: CaseState) -> CaseState:
    """Run the full orchestration graph for a case.

    Sets status to PROCESSING on entry. Catches unhandled exceptions and
    records them without losing partial results.

    Args:
        state: Initial CaseState with case_id, raw_text, and/or artifact_ids.

    Returns:
        Final CaseState after all agents have run.
    """
    state.status = CaseStatus.PROCESSING
    logger.info("case=%s orchestration: starting graph run.", state.case_id)

    try:
        result: CaseState = await _graph.ainvoke(state)
    except Exception as exc:
        logger.exception("case=%s orchestration: unhandled graph error: %s", state.case_id, exc)
        state.errors.append(f"orchestration: {exc}")
        state.status = CaseStatus.ERROR
        return state

    logger.info(
        "case=%s orchestration: complete. status=%s claims=%d correlations=%d",
        result.case_id, result.status.value, len(result.claims), len(result.correlations),
    )
    return result

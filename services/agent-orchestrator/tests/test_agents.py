"""Agent orchestrator tests (M3-T2 through M3-T7 acceptance criteria).

All tests use mocked LLM/network calls so no GPU or live services are required.
Tests marked with @pytest.mark.integration require live services.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.case_state import CaseState, CaseStatus, ExtractedClaim, OSINTCorrelation, MediaForensicsResult
from app.agents.claim_extraction import _parse_claims, claim_extraction_agent
from app.agents.escalation import _compute_disagreement_delta, escalation_agent, ESCALATION_THRESHOLD, ACCEPT_THRESHOLD
from app.agents.report_synthesis import _check_citations, report_synthesis_agent
from app.agents.osint_correlation import osint_correlation_agent


def _make_state(**kwargs) -> CaseState:
    """Factory for a minimal CaseState."""
    defaults = {
        "case_id": str(uuid.uuid4()),
        "raw_text": "Forces moved from location A to location B on 2024-03-01.",
        "artifact_ids": [],
    }
    defaults.update(kwargs)
    return CaseState(**defaults)


# ── M3-T2: Claim Extraction ──────────────────────────────────────────────────

class TestClaimExtraction:
    """Acceptance criterion: schema-compliance rate and repair-retry logic."""

    VALID_CLAIM_JSON = json.dumps([
        {
            "subject": "Force Alpha",
            "predicate": "moved_to",
            "object": "Location B",
            "asserted_time": "2024-03-01",
            "source": "inline",
            "confidence": 0.9,
        }
    ])

    INVALID_JSON = "This is not JSON."
    INVALID_SCHEMA_JSON = json.dumps([{"wrong_field": "value"}])

    def test_parse_valid_claims(self) -> None:
        """Valid JSON array produces ExtractedClaim objects."""
        claims = _parse_claims(self.VALID_CLAIM_JSON, source="test")
        assert len(claims) == 1
        assert claims[0].subject == "Force Alpha"
        assert claims[0].confidence == 0.9

    def test_parse_invalid_json_raises(self) -> None:
        import pytest
        with pytest.raises((ValueError, json.JSONDecodeError)):
            _parse_claims(self.INVALID_JSON, source="test")

    @pytest.mark.asyncio
    async def test_successful_extraction_on_first_attempt(self) -> None:
        state = _make_state()
        with patch("app.agents.claim_extraction._call_llm", new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = self.VALID_CLAIM_JSON
            result = await claim_extraction_agent(state)

        assert len(result.claims) == 1
        assert result.claims[0].subject == "Force Alpha"
        assert result.errors == []

    @pytest.mark.asyncio
    async def test_repair_retry_on_first_failure(self) -> None:
        """First attempt fails with bad JSON; second attempt (repair) succeeds."""
        state = _make_state()
        call_count = 0

        async def _mock_llm(prompt: str, system: str, **kwargs):
            nonlocal call_count
            call_count += 1
            return self.INVALID_JSON if call_count == 1 else self.VALID_CLAIM_JSON

        with patch("app.agents.claim_extraction._call_llm", side_effect=_mock_llm):
            result = await claim_extraction_agent(state)

        assert call_count == 2, "Should have called LLM twice (first + repair)"
        assert len(result.claims) == 1

    @pytest.mark.asyncio
    async def test_degrades_gracefully_on_double_failure(self) -> None:
        """Both attempts fail — claims is empty, error is logged, no exception raised."""
        state = _make_state()
        with patch("app.agents.claim_extraction._call_llm", new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = self.INVALID_JSON
            result = await claim_extraction_agent(state)

        assert result.claims == []
        assert len(result.errors) == 1


# ── M3-T4: End-to-end CaseState population ──────────────────────────────────

class TestGraphEndToEnd:
    """Acceptance criterion: fixture case produces populated CaseState with both agents' outputs."""

    @pytest.mark.asyncio
    async def test_end_to_end_case_state_is_populated(self) -> None:
        """Full graph run on a fixture produces non-empty claims and correlations."""
        from app.graph import run_case

        claim_json = json.dumps([{
            "subject": "Entity X",
            "predicate": "controls",
            "object": "Region Y",
            "asserted_time": "2024-01-15",
            "source": "fixture",
            "confidence": 0.85,
        }])

        state = _make_state(raw_text="Entity X controls Region Y as of January 2024.")

        with (
            patch("app.agents.claim_extraction._call_llm", new_callable=AsyncMock) as mock_extract,
            patch("app.agents.osint_correlation._search_similar_claims", new_callable=AsyncMock) as mock_search,
            patch("app.agents.escalation._call_critic", new_callable=AsyncMock) as mock_critic,
            patch("app.agents.report_synthesis._generate_report", new_callable=AsyncMock) as mock_report,
        ):
            mock_extract.return_value = claim_json
            mock_search.return_value = []  # NOVEL — no prior claims
            mock_report.return_value = "Summary based on [CLAIM:0]: Entity X controls Region Y."
            mock_critic.return_value = MagicMock(counter_position="test", critic_confidence=0.3, reasoning="low")

            result = await run_case(state)

        assert len(result.claims) >= 1, "Claims should be populated after extraction"
        assert len(result.correlations) >= 1, "Correlations should be populated after OSINT"
        assert result.report != "", "Report should be synthesised"
        assert result.status in {CaseStatus.COMPLETE, CaseStatus.CONTESTED}

    @pytest.mark.asyncio
    async def test_injected_agent_fault_triggers_degrade(self) -> None:
        """Injecting a fault in claim_extraction causes degrade — report still produced."""
        from app.graph import run_case

        state = _make_state()

        with (
            patch("app.agents.claim_extraction._call_llm", new_callable=AsyncMock) as mock_llm,
            patch("app.agents.report_synthesis._generate_report", new_callable=AsyncMock) as mock_report,
        ):
            # Both LLM calls return garbage — forces degrade
            mock_llm.return_value = "NOT JSON AT ALL ###"
            mock_report.return_value = "Partial report: no claims could be extracted."

            result = await run_case(state)

        assert result.claims == [], "No claims should be extracted on double fault"
        assert len(result.errors) >= 1, "Errors should be recorded"
        assert result.status != CaseStatus.PROCESSING, "Status should not be stuck at PROCESSING"


# ── M3-T6: Escalation ────────────────────────────────────────────────────────

class TestEscalation:
    """Acceptance criterion: disagreement triggers CONTESTED; agreement does NOT escalate."""

    def _make_high_disagreement_state(self) -> CaseState:
        state = _make_state()
        state.claims = [
            ExtractedClaim(subject="X", predicate="is", object="Y", asserted_time="2024-01-01", source="s", confidence=0.99)
        ]
        state.correlations = [
            OSINTCorrelation(claim_id="c1", verdict="NOVEL", similarity_score=0.05, explanation="very low")
        ]
        return state

    def test_high_disagreement_exceeds_threshold(self) -> None:
        state = self._make_high_disagreement_state()
        delta = _compute_disagreement_delta(state)
        assert delta >= ESCALATION_THRESHOLD, f"Delta {delta:.3f} should exceed {ESCALATION_THRESHOLD}"

    @pytest.mark.asyncio
    async def test_contested_status_on_high_critic_confidence(self) -> None:
        state = self._make_high_disagreement_state()
        mock_critic = MagicMock(
            counter_position="Counter argument.",
            critic_confidence=ACCEPT_THRESHOLD + 0.05,  # just above accept threshold
            reasoning="Strong disagreement.",
        )
        with patch("app.agents.escalation._call_critic", new_callable=AsyncMock, return_value=mock_critic):
            result = await escalation_agent(state)

        assert result.status == CaseStatus.CONTESTED
        assert result.critic is not None

    @pytest.mark.asyncio
    async def test_no_escalation_on_agreement(self) -> None:
        """Fixture case where all agents agree — must NOT escalate."""
        state = _make_state()
        # All confidences equal — zero delta
        state.claims = [
            ExtractedClaim(subject="X", predicate="is", object="Y", asserted_time="2024-01-01", source="s", confidence=0.8)
        ]
        state.correlations = [
            OSINTCorrelation(claim_id="c1", verdict="CORROBORATES", similarity_score=0.8, explanation="high sim")
        ]
        result = await escalation_agent(state)

        assert result.status != CaseStatus.CONTESTED
        assert result.critic is None


# ── M3-T7: Report Synthesis + Citation Check ─────────────────────────────────

class TestReportSynthesis:
    """Acceptance criterion: unsupported sentences caught; hallucinations not silently shipped."""

    def test_citation_check_passes_for_tagged_report(self) -> None:
        state = _make_state()
        state.claims = [
            ExtractedClaim(subject="X", predicate="is", object="Y", asserted_time="2024-01-01", source="s", confidence=0.9)
        ]
        report = "The analysis found that X controls Y [CLAIM:0]. This was corroborated by prior evidence [CLAIM:0]."
        cleaned, flagged = _check_citations(report, state)
        assert flagged == [], f"Should have no flagged sentences, got: {flagged}"

    def test_citation_check_flags_unsupported_sentences(self) -> None:
        state = _make_state()
        state.claims = []
        report = "The analysis conclusively proves that the government is involved in the conspiracy with no evidence."
        _, flagged = _check_citations(report, state)
        assert len(flagged) >= 1, "Long unsupported sentence should be flagged"

    @pytest.mark.asyncio
    async def test_hallucination_caught_and_stripped_after_max_retries(self) -> None:
        """Intentionally hallucination-prone prompt — unsupported sentences stripped, not shipped."""
        state = _make_state()
        state.claims = []

        # LLM always returns an unsupported sentence (simulating hallucination)
        hallucinating_report = "The president personally ordered the strike without any evidence citation."

        with patch("app.agents.report_synthesis._generate_report", new_callable=AsyncMock) as mock_report:
            mock_report.return_value = hallucinating_report
            result = await report_synthesis_agent(state)

        # The hallucinated sentence should NOT appear in the final report
        assert hallucinating_report.split(".")[0] not in result.report or result.report == "", (
            "Hallucinated sentence should be stripped, never silently shipped."
        )
        assert result.status != CaseStatus.PROCESSING

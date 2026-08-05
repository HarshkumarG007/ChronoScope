"""Shared CaseState Pydantic schema used by all agents (M3-T4)."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class CaseStatus(str, Enum):
    """Overall status of an investigation case."""

    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETE = "COMPLETE"
    CONTESTED = "CONTESTED"
    QUARANTINED = "QUARANTINED"
    ERROR = "ERROR"


class ExtractedClaim(BaseModel):
    """A single structured claim extracted from evidence text.

    Attributes:
        subject: Entity making or being described by the claim.
        predicate: Relationship type (verb phrase).
        object_: Target entity.
        asserted_time: When the claim is said to be true.
        source: Evidence reference (artifact ID or URL).
        confidence: 0.0–1.0 extraction confidence.
    """

    subject: str
    predicate: str
    object_: str = Field(..., alias="object")
    asserted_time: str
    source: str
    confidence: float = Field(ge=0.0, le=1.0)

    model_config = {"populate_by_name": True}


class OSINTCorrelation(BaseModel):
    """Result of OSINT correlation for a single claim."""

    claim_id: str
    verdict: Literal["CORROBORATES", "CONTRADICTS", "NOVEL"]
    similarity_score: float
    explanation: str


class MediaForensicsResult(BaseModel):
    """Deepfake / media forensics analysis result for an artifact."""

    artifact_id: str
    score: float = Field(ge=0.0, le=1.0, description="Manipulation probability")
    heatmap_ref: str | None = None
    regions: list[dict[str, Any]] = Field(default_factory=list)
    cached: bool = False


class CriticArgument(BaseModel):
    """Counter-argument produced by the critic agent under escalation."""

    counter_position: str
    critic_confidence: float
    reasoning: str


class CaseState(BaseModel):
    """Shared state container passed through the LangGraph orchestration graph.

    Every agent reads from and writes to this schema. The supervisor
    uses status to route execution and detect completion.

    Attributes:
        case_id: UUID of the investigation case.
        status: Current processing status.
        raw_text: Ingested evidence text to analyse.
        artifact_ids: List of media artifact IDs to process.
        claims: Extracted structured claims.
        correlations: OSINT correlation results per claim.
        media_forensics: Forensics results per artifact.
        critic: Set only when the supervisor escalates to the critic model.
        report: Final synthesised report text.
        errors: Agent error messages (non-fatal) for debugging.
        created_at: When the case state was initialised.
    """

    case_id: str
    status: CaseStatus = CaseStatus.PENDING
    raw_text: str = ""
    artifact_ids: list[str] = Field(default_factory=list)

    # Agent outputs
    claims: list[ExtractedClaim] = Field(default_factory=list)
    correlations: list[OSINTCorrelation] = Field(default_factory=list)
    media_forensics: list[MediaForensicsResult] = Field(default_factory=list)
    critic: CriticArgument | None = None
    report: str = ""
    errors: list[str] = Field(default_factory=list)

    created_at: datetime = Field(default_factory=datetime.utcnow)

"""Pydantic schemas for bi-temporal graph nodes and relationships (M3-T1)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# ── Node schemas ──────────────────────────────────────────────────────────────

class EntityCreate(BaseModel):
    """Schema for creating an Entity node.

    Attributes:
        id: Client-assigned UUID.
        name: Human-readable entity name.
        entity_type: Classification (person, organisation, location, etc.).
        attributes: Arbitrary key-value metadata.
    """

    id: str
    name: str = Field(..., min_length=1)
    entity_type: str = Field(..., examples=["person", "organisation", "location"])
    attributes: dict = Field(default_factory=dict)


class ClaimCreate(BaseModel):
    """Schema for creating a Claim node.

    Attributes:
        id: Client-assigned UUID.
        subject: ID of the Entity making/being-made-about the claim.
        predicate: Relationship type (e.g. 'is_located_at').
        object_: ID of the target Entity.
        asserted_time: When this fact was claimed to be true in the world.
        valid_from: Interval start (defaults to asserted_time).
        valid_to: Interval end (None = currently valid).
        source: Provenance string (URL, artifact UUID).
        confidence: Agent-assigned confidence score 0.0–1.0.
    """

    id: str
    subject: str
    predicate: str
    object_: str = Field(..., alias="object")
    asserted_time: datetime
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    source: str
    confidence: float = Field(1.0, ge=0.0, le=1.0)

    model_config = {"populate_by_name": True}


class MediaArtifactCreate(BaseModel):
    """Schema for creating a MediaArtifact node."""

    id: str
    sha256: str
    filename: str
    media_type: str
    ingested_at: datetime
    case_id: str


# ── Temporal query schema ─────────────────────────────────────────────────────

class AsOfQuery(BaseModel):
    """Parameters for a bi-temporal 'as-of' query.

    Attributes:
        as_of: The point in time to query the graph state for.
        entity_id: Optional: restrict to claims involving this entity.
        predicate: Optional: filter by relationship type.
        limit: Maximum results.
    """

    as_of: datetime
    entity_id: str | None = None
    predicate: str | None = None
    limit: int = Field(50, ge=1, le=500)


class ClaimRead(BaseModel):
    """Returned claim from a graph query."""

    id: str
    subject: str
    predicate: str
    object_: str = Field(..., alias="object")
    asserted_time: datetime
    valid_from: datetime | None
    valid_to: datetime | None
    source: str
    confidence: float
    ingested_at: datetime

    model_config = {"populate_by_name": True}

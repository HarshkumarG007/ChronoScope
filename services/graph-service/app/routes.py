"""Graph service routes: claims, entities, media artifacts, and as-of queries."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status

from app.neo4j_driver import get_session
from app.schemas import (
    AsOfQuery,
    ClaimCreate,
    ClaimRead,
    EntityCreate,
    MediaArtifactCreate,
)

router = APIRouter()


# ── Entity nodes ──────────────────────────────────────────────────────────────

@router.post("/entities", status_code=status.HTTP_201_CREATED)
async def create_entity(body: EntityCreate) -> dict:
    """Create or merge an Entity node in the knowledge graph.

    Uses MERGE to be idempotent — re-posting the same id updates attributes.

    Args:
        body: EntityCreate schema.

    Returns:
        Confirmation dict with entity id.
    """
    async with get_session() as session:
        await session.run(
            """
            MERGE (e:Entity {id: $id})
            SET e.name = $name,
                e.entity_type = $entity_type,
                e.attributes = $attributes,
                e.updated_at = datetime()
            """,
            id=body.id,
            name=body.name,
            entity_type=body.entity_type,
            attributes=body.attributes,
        )
    return {"id": body.id, "status": "upserted"}


# ── Claim nodes ───────────────────────────────────────────────────────────────

@router.post("/claims", status_code=status.HTTP_201_CREATED)
async def create_claim(body: ClaimCreate) -> dict:
    """Create a Claim node and link it to subject/object Entity nodes.

    The Claim implements the bi-temporal model:
    - valid_from / valid_to: interval this claim is true in the world
    - ingested_at: when Chronoscope recorded it

    Args:
        body: ClaimCreate schema.

    Returns:
        Confirmation dict with claim id.

    Raises:
        HTTPException 404: If subject or object entities do not exist.
    """
    ingested_at = datetime.now(tz=timezone.utc)
    valid_from = body.valid_from or body.asserted_time

    async with get_session() as session:
        # Verify entities exist
        result = await session.run(
            "MATCH (s:Entity {id: $sid}) MATCH (o:Entity {id: $oid}) RETURN s.id, o.id",
            sid=body.subject,
            oid=body.object_,
        )
        row = await result.single()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=(
                    f"Subject entity '{body.subject}' or object entity '{body.object_}' "
                    "not found. Create both entities before asserting a claim."
                ),
            )

        await session.run(
            """
            MERGE (c:Claim {id: $id})
            SET c.subject      = $subject,
                c.predicate    = $predicate,
                c.object       = $object,
                c.asserted_time = datetime($asserted_time),
                c.valid_from   = datetime($valid_from),
                c.valid_to     = CASE WHEN $valid_to IS NOT NULL
                                      THEN datetime($valid_to) ELSE null END,
                c.source       = $source,
                c.confidence   = $confidence,
                c.ingested_at  = datetime($ingested_at)
            WITH c
            MATCH (s:Entity {id: $subject}), (o:Entity {id: $object})
            MERGE (s)-[:ASSERTS]->(c)-[:ABOUT]->(o)
            """,
            id=body.id,
            subject=body.subject,
            predicate=body.predicate,
            object=body.object_,
            asserted_time=body.asserted_time.isoformat(),
            valid_from=valid_from.isoformat(),
            valid_to=body.valid_to.isoformat() if body.valid_to else None,
            source=body.source,
            confidence=body.confidence,
            ingested_at=ingested_at.isoformat(),
        )
    return {"id": body.id, "status": "created"}


# ── Temporal "as-of" query ───────────────────────────────────────────────────

@router.post("/claims/as-of", response_model=list[ClaimRead])
async def query_claims_as_of(body: AsOfQuery) -> list[ClaimRead]:
    """Return claims that were valid at a specific point in time (as-of query).

    Implements the bi-temporal time-slider use case from architecture doc
    Section 15. A claim is 'valid at T' when:
      valid_from <= T AND (valid_to IS NULL OR valid_to > T)

    Args:
        body: AsOfQuery with timestamp and optional entity/predicate filters.

    Returns:
        List of ClaimRead matching the temporal window.
    """
    as_of_str = body.as_of.isoformat()

    cypher = """
        MATCH (c:Claim)
        WHERE c.valid_from <= datetime($as_of)
          AND (c.valid_to IS NULL OR c.valid_to > datetime($as_of))
    """
    params: dict = {"as_of": as_of_str, "limit": body.limit}

    if body.entity_id:
        cypher += " AND (c.subject = $entity_id OR c.object = $entity_id)"
        params["entity_id"] = body.entity_id

    if body.predicate:
        cypher += " AND c.predicate = $predicate"
        params["predicate"] = body.predicate

    cypher += " RETURN c ORDER BY c.ingested_at DESC LIMIT $limit"

    async with get_session() as session:
        result = await session.run(cypher, **params)
        rows = await result.data()

    claims = []
    for row in rows:
        node = row["c"]
        claims.append(
            ClaimRead(
                id=node["id"],
                subject=node["subject"],
                predicate=node["predicate"],
                object=node["object"],
                asserted_time=node["asserted_time"],
                valid_from=node["valid_from"],
                valid_to=node.get("valid_to"),
                source=node["source"],
                confidence=node["confidence"],
                ingested_at=node["ingested_at"],
            )
        )
    return claims


# ── MediaArtifact nodes ───────────────────────────────────────────────────────

@router.post("/artifacts", status_code=status.HTTP_201_CREATED)
async def create_artifact(body: MediaArtifactCreate) -> dict:
    """Create or merge a MediaArtifact node linked to a Case.

    Args:
        body: MediaArtifactCreate schema.

    Returns:
        Confirmation dict.
    """
    async with get_session() as session:
        await session.run(
            """
            MERGE (a:MediaArtifact {id: $id})
            SET a.sha256      = $sha256,
                a.filename    = $filename,
                a.media_type  = $media_type,
                a.ingested_at = datetime($ingested_at),
                a.case_id     = $case_id
            """,
            id=body.id,
            sha256=body.sha256,
            filename=body.filename,
            media_type=body.media_type,
            ingested_at=body.ingested_at.isoformat(),
            case_id=body.case_id,
        )
    return {"id": body.id, "status": "upserted"}

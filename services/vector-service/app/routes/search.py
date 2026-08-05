"""Routes: /v1/search — similarity search across Qdrant collections."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.clip_encoder import CLIPEncoder
from app.config import settings
from app.qdrant_store import QdrantClient, get_qdrant_client, query_similar

router = APIRouter()


def get_encoder() -> CLIPEncoder:
    """Dependency: return the shared CLIP encoder instance."""
    return CLIPEncoder(settings.clip_model_path)


class TextSearchRequest(BaseModel):
    """Request for text-to-text or text-to-image similarity search."""

    query: str = Field(..., min_length=1, max_length=10_000)
    collection: Literal["text_embeddings", "image_embeddings"] = "text_embeddings"
    top_k: int = Field(10, ge=1, le=100)
    score_threshold: float | None = Field(None, ge=0.0, le=1.0)


class SearchResult(BaseModel):
    """A single similarity search result."""

    id: str
    score: float
    payload: dict[str, Any]


class SearchResponse(BaseModel):
    """Response wrapping a list of search results."""

    results: list[SearchResult]
    query_collection: str


@router.post("/text", response_model=SearchResponse)
async def search_by_text(
    body: TextSearchRequest,
    encoder: CLIPEncoder = Depends(get_encoder),
    qdrant: QdrantClient = Depends(get_qdrant_client),
) -> SearchResponse:
    """Search a Qdrant collection using a text query encoded by CLIP.

    Args:
        body: Text query and search parameters.
        encoder: CLIP encoder (injected).
        qdrant: Qdrant client (injected).

    Returns:
        Ranked search results.
    """
    query_vector = encoder.encode_text(body.query).tolist()
    raw = query_similar(
        qdrant,
        body.collection,
        query_vector,
        top_k=body.top_k,
        score_threshold=body.score_threshold,
    )
    return SearchResponse(
        results=[SearchResult(**r) for r in raw],
        query_collection=body.collection,
    )


class DuplicateCheckRequest(BaseModel):
    """Request for near-duplicate detection by cosine similarity threshold."""

    artifact_id: str
    collection: Literal["text_embeddings", "image_embeddings"] = "image_embeddings"
    threshold: float = Field(settings.cosine_sim_threshold, ge=0.5, le=1.0)


class DuplicateCheckResponse(BaseModel):
    """Result of a near-duplicate check."""

    is_duplicate: bool
    top_match_id: str | None
    top_score: float | None


@router.post("/duplicate-check", response_model=DuplicateCheckResponse)
async def check_duplicate(
    body: DuplicateCheckRequest,
    qdrant: QdrantClient = Depends(get_qdrant_client),
) -> DuplicateCheckResponse:
    """Check if an artifact already has a near-duplicate in the index.

    Uses the artifact's previously upserted embedding (looked up by UUID5 key)
    to search for similar vectors above the configured threshold.

    Args:
        body: Artifact ID and duplicate-check params.
        qdrant: Qdrant client (injected).

    Returns:
        DuplicateCheckResponse indicating whether a near-duplicate was found.
    """
    import uuid
    suffix = ":text" if "text" in body.collection else ":image"
    point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, body.artifact_id + suffix))

    # Fetch the existing point's vector
    try:
        points = qdrant.retrieve(
            collection_name=body.collection,
            ids=[point_id],
            with_vectors=True,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Point {point_id} not found in collection '{body.collection}'. "
            "Embed the artifact first.",
        ) from exc

    if not points:
        return DuplicateCheckResponse(is_duplicate=False, top_match_id=None, top_score=None)

    query_vector = points[0].vector  # type: ignore[union-attr]
    results = query_similar(
        qdrant,
        body.collection,
        query_vector,  # type: ignore[arg-type]
        top_k=2,  # top-1 will be the point itself; top-2 is the nearest neighbour
        score_threshold=body.threshold,
    )
    # Filter out the query point itself
    neighbours = [r for r in results if r["id"] != point_id]

    if neighbours:
        best = neighbours[0]
        return DuplicateCheckResponse(
            is_duplicate=True,
            top_match_id=best["id"],
            top_score=best["score"],
        )
    return DuplicateCheckResponse(is_duplicate=False, top_match_id=None, top_score=None)

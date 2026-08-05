"""Qdrant client wrapper: collection bootstrap and upsert/query helpers."""

from __future__ import annotations

import logging
from typing import Any

from qdrant_client import QdrantClient  # type: ignore[import]
from qdrant_client.http import models as qmodels  # type: ignore[import]

from app.config import settings

logger = logging.getLogger(__name__)


def get_qdrant_client() -> QdrantClient:
    """Create a Qdrant client from settings.

    Returns:
        Configured QdrantClient instance.
    """
    kwargs: dict[str, Any] = {"url": settings.qdrant_url}
    if settings.qdrant_api_key:
        kwargs["api_key"] = settings.qdrant_api_key
    return QdrantClient(**kwargs)


def _ensure_collection(
    client: QdrantClient,
    name: str,
    dim: int,
    distance: qmodels.Distance = qmodels.Distance.COSINE,
) -> None:
    """Create a Qdrant collection if it does not already exist.

    Args:
        client: Active Qdrant client.
        name: Collection name.
        dim: Vector dimensionality.
        distance: Distance metric for similarity search.
    """
    existing = {c.name for c in client.get_collections().collections}
    if name not in existing:
        client.create_collection(
            collection_name=name,
            vectors_config=qmodels.VectorParams(size=dim, distance=distance),
        )
        logger.info("Created Qdrant collection '%s' (dim=%d).", name, dim)
    else:
        logger.debug("Qdrant collection '%s' already exists.", name)


def bootstrap_collections(client: QdrantClient) -> None:
    """Ensure all required Qdrant collections exist.

    Creates the text, image, and phash collections if absent.

    Args:
        client: Active Qdrant client.
    """
    _ensure_collection(client, settings.text_collection, settings.embedding_dim)
    _ensure_collection(client, settings.image_collection, settings.embedding_dim)
    # pHash index: 64-bit binary hash stored as 64-dim float vector
    _ensure_collection(client, settings.phash_collection, 64, qmodels.Distance.EUCLID)
    logger.info("Qdrant collection bootstrap complete.")


def upsert_embedding(
    client: QdrantClient,
    collection: str,
    point_id: str,
    vector: list[float],
    payload: dict[str, Any],
) -> None:
    """Upsert a single embedding vector into a Qdrant collection.

    Args:
        client: Active Qdrant client.
        collection: Target collection name.
        point_id: Unique identifier (UUID string or integer).
        vector: Embedding vector as a float list.
        payload: Arbitrary metadata to store alongside the vector.
    """
    client.upsert(
        collection_name=collection,
        points=[qmodels.PointStruct(id=point_id, vector=vector, payload=payload)],
    )
    logger.debug("Upserted point %s into collection '%s'.", point_id, collection)


def query_similar(
    client: QdrantClient,
    collection: str,
    query_vector: list[float],
    top_k: int = 10,
    score_threshold: float | None = None,
) -> list[dict[str, Any]]:
    """Query a Qdrant collection for the most similar vectors.

    Args:
        client: Active Qdrant client.
        collection: Collection to search.
        query_vector: Query embedding.
        top_k: Number of results to return.
        score_threshold: Optional minimum similarity score filter.

    Returns:
        List of dicts with keys: ``id``, ``score``, ``payload``.
    """
    results = client.search(
        collection_name=collection,
        query_vector=query_vector,
        limit=top_k,
        score_threshold=score_threshold,
        with_payload=True,
    )
    return [
        {"id": str(r.id), "score": r.score, "payload": r.payload or {}}
        for r in results
    ]

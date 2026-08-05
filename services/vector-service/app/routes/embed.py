"""Routes: /v1/embed — ingest and index an image or text embedding."""

from __future__ import annotations

import hashlib
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from app.clip_encoder import CLIPEncoder
from app.config import settings
from app.qdrant_store import QdrantClient, get_qdrant_client, upsert_embedding

router = APIRouter()


def get_encoder() -> CLIPEncoder:
    """Dependency: return the shared CLIP encoder instance."""
    return CLIPEncoder(settings.clip_model_path)


class EmbedTextRequest(BaseModel):
    """Request body for text embedding ingestion."""

    text: str = Field(..., min_length=1, max_length=10_000)
    artifact_id: str = Field(..., description="Source artifact UUID")
    metadata: dict = Field(default_factory=dict)


class EmbedResponse(BaseModel):
    """Response after successfully indexing an embedding."""

    point_id: str
    collection: str
    embedding_dim: int


@router.post("/text", response_model=EmbedResponse, status_code=status.HTTP_201_CREATED)
async def embed_text(
    body: EmbedTextRequest,
    encoder: CLIPEncoder = Depends(get_encoder),
    qdrant: QdrantClient = Depends(get_qdrant_client),
) -> EmbedResponse:
    """Encode text and upsert into the text_embeddings Qdrant collection.

    Args:
        body: Text and metadata payload.
        encoder: CLIP encoder (injected).
        qdrant: Qdrant client (injected).

    Returns:
        EmbedResponse with point ID and collection info.
    """
    vector = encoder.encode_text(body.text).tolist()
    point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, body.artifact_id + ":text"))
    upsert_embedding(
        qdrant,
        settings.text_collection,
        point_id,
        vector,
        payload={"artifact_id": body.artifact_id, "text_snippet": body.text[:200], **body.metadata},
    )
    return EmbedResponse(
        point_id=point_id,
        collection=settings.text_collection,
        embedding_dim=len(vector),
    )


@router.post("/image", response_model=EmbedResponse, status_code=status.HTTP_201_CREATED)
async def embed_image(
    artifact_id: str = Form(...),
    file: UploadFile = File(...),
    encoder: CLIPEncoder = Depends(get_encoder),
    qdrant: QdrantClient = Depends(get_qdrant_client),
) -> EmbedResponse:
    """Encode an uploaded image and upsert into the image_embeddings collection.

    Args:
        artifact_id: Source artifact UUID.
        file: Uploaded image file.
        encoder: CLIP encoder (injected).
        qdrant: Qdrant client (injected).

    Returns:
        EmbedResponse with point ID and collection info.

    Raises:
        HTTPException 400: If the file is not a supported image type.
    """
    supported = {"image/jpeg", "image/png", "image/webp", "image/gif"}
    if file.content_type not in supported:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported content type: {file.content_type}. Expected image/jpeg|png|webp|gif.",
        )

    image_bytes = await file.read()
    sha256 = hashlib.sha256(image_bytes).hexdigest()

    try:
        vector = encoder.encode_image(image_bytes).tolist()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Image encoding failed: {exc}",
        ) from exc

    point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, artifact_id + ":image"))
    upsert_embedding(
        qdrant,
        settings.image_collection,
        point_id,
        vector,
        payload={
            "artifact_id": artifact_id,
            "sha256": sha256,
            "filename": file.filename,
        },
    )
    return EmbedResponse(
        point_id=point_id,
        collection=settings.image_collection,
        embedding_dim=len(vector),
    )

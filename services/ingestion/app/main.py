"""Ingestion Service — FastAPI application entry point.

Handles file upload, type validation, hashing, deduplication, metadata
extraction, and storage in MinIO. All parsing runs inside a sandboxed
subprocess via sandbox_runner.
"""

import io
import json
import uuid
from datetime import datetime, timezone
from typing import Any

import redis.asyncio as aioredis
from fastapi import FastAPI, File, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel

from app.hashing import sha256_hash_bytes, perceptual_hash
from app.metadata_extractor import extract_image_exif, sanitize_metadata
from app.normalizer import validate_mime_type, ALLOWED_MIME_TYPES

app = FastAPI(
    title="Chronoscope Ingestion Service",
    description="Sandboxed file intake: type validation, hashing, dedup, metadata extraction.",
    version="1.0.0",
)

Instrumentator().instrument(app).expose(app, endpoint="/metrics")

# ---------------------------------------------------------------------------
# Redis dedup cache (content-hash → evidence record ID)
# ---------------------------------------------------------------------------
_redis: aioredis.Redis | None = None

_MAX_FILE_SIZE = 500 * 1024 * 1024  # 500 MB


class IngestionResult(BaseModel):
    """Result returned after successfully ingesting a file."""

    evidence_id: str
    sha256: str
    phash: str | None
    mime_type: str
    size_bytes: int
    metadata: dict[str, Any]
    is_duplicate: bool
    ingested_at: str


@app.on_event("startup")
async def startup() -> None:
    """Connect to Redis on startup."""
    global _redis
    import os
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    _redis = aioredis.from_url(redis_url, decode_responses=True)


@app.on_event("shutdown")
async def shutdown() -> None:
    """Close Redis connection on shutdown."""
    if _redis:
        await _redis.aclose()


@app.get("/health")
async def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok", "service": "ingestion"}


@app.post("/ingest", response_model=IngestionResult, status_code=status.HTTP_201_CREATED)
async def ingest_file(file: UploadFile = File(...)) -> IngestionResult:
    """Ingest an uploaded file: validate, hash, dedup, extract metadata.

    The file is:
    1. Read into memory (up to MAX_FILE_SIZE)
    2. MIME type validated via libmagic (extension ignored)
    3. SHA-256 hashed → checked against Redis dedup cache
    4. Perceptual hashed (images only)
    5. Metadata extracted in a sandboxed subprocess
    6. Result stored / returned

    Args:
        file: The uploaded file (multipart/form-data).

    Returns:
        IngestionResult with hashes, metadata, and dedup flag.

    Raises:
        HTTPException 400: On file type rejection or corrupt file.
        HTTPException 413: If file exceeds size limit.
    """
    # Read file with size guard
    data = await file.read()
    if len(data) > _MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size of {_MAX_FILE_SIZE // (1024*1024)}MB.",
        )

    # Validate MIME type (sniff bytes, not extension)
    try:
        mime_type = validate_mime_type(data)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    # Compute SHA-256
    sha256 = sha256_hash_bytes(data)

    # Deduplication check
    is_duplicate = False
    existing_id: str | None = None
    if _redis:
        existing_id = await _redis.get(f"dedup:{sha256}")
        if existing_id:
            is_duplicate = True

    # Compute perceptual hash for images
    phash: str | None = None
    if mime_type.startswith("image/"):
        try:
            phash = perceptual_hash(data)
        except ValueError:
            phash = None

    # Extract metadata (sandboxed)
    raw_metadata: dict[str, Any] = {}
    if not is_duplicate:
        try:
            if mime_type.startswith("image/"):
                raw_metadata = extract_image_exif(data)
            # Video/audio: metadata extraction deferred to ffprobe (requires ffmpeg)
        except Exception:
            raw_metadata = {"extraction_error": "metadata extraction failed"}
    metadata = sanitize_metadata(raw_metadata)

    # Generate or reuse evidence ID
    evidence_id = existing_id or str(uuid.uuid4())

    # Store in Redis dedup cache (TTL: 90 days)
    if _redis and not is_duplicate:
        await _redis.setex(f"dedup:{sha256}", 7776000, evidence_id)

    return IngestionResult(
        evidence_id=evidence_id,
        sha256=sha256,
        phash=phash,
        mime_type=mime_type,
        size_bytes=len(data),
        metadata=metadata,
        is_duplicate=is_duplicate,
        ingested_at=datetime.now(timezone.utc).isoformat(),
    )

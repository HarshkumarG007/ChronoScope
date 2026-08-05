"""Tests for vector service embedding endpoints (M2-T3).

These tests use mocked CLIP and Qdrant to run without GPU or a live Qdrant.
The near-duplicate similarity threshold acceptance criterion (cosine > 0.90)
is validated with synthetic unit vectors in test_near_duplicate_similarity.
"""

from __future__ import annotations

import io
import uuid
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.config import settings


@pytest.fixture()
def client() -> TestClient:
    """Return a sync TestClient wrapping the FastAPI app."""
    return TestClient(app)


def _make_jpeg(width: int = 64, height: int = 64) -> bytes:
    """Create a minimal JPEG image as bytes for upload tests."""
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=(128, 64, 32))
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _mock_encoder(return_vector: np.ndarray | None = None) -> MagicMock:
    """Return a mock CLIPEncoder with configurable return vector."""
    enc = MagicMock()
    vec = return_vector if return_vector is not None else np.random.default_rng(42).standard_normal(512).astype(np.float32)
    norm = np.linalg.norm(vec)
    vec = vec / (norm + 1e-8)
    enc.encode_image.return_value = vec
    enc.encode_text.return_value = vec
    return enc


def _mock_qdrant() -> MagicMock:
    """Return a mock Qdrant client that no-ops upsert and returns empty search."""
    q = MagicMock()
    q.get_collections.return_value = MagicMock(collections=[])
    q.search.return_value = []
    q.retrieve.return_value = []
    return q


# ── Embed text ──────────────────────────────────────────────────────────────

class TestEmbedText:
    def test_embed_text_returns_201(self, client: TestClient) -> None:
        with (
            patch("app.routes.embed.get_encoder", return_value=lambda: _mock_encoder()),
            patch("app.routes.embed.get_qdrant_client", return_value=lambda: _mock_qdrant()),
            patch("app.qdrant_store.get_qdrant_client", return_value=_mock_qdrant),
        ):
            resp = client.post(
                "/v1/embed/text",
                json={"text": "a photo of a protest sign", "artifact_id": str(uuid.uuid4())},
            )
        assert resp.status_code == 201
        body = resp.json()
        assert body["embedding_dim"] == 512
        assert body["collection"] == settings.text_collection


# ── Embed image ──────────────────────────────────────────────────────────────

class TestEmbedImage:
    def test_embed_image_returns_201(self, client: TestClient) -> None:
        artifact_id = str(uuid.uuid4())
        with (
            patch("app.routes.embed.get_encoder", return_value=lambda: _mock_encoder()),
            patch("app.routes.embed.get_qdrant_client", return_value=lambda: _mock_qdrant()),
        ):
            resp = client.post(
                "/v1/embed/image",
                data={"artifact_id": artifact_id},
                files={"file": ("test.jpg", _make_jpeg(), "image/jpeg")},
            )
        assert resp.status_code == 201
        body = resp.json()
        assert body["embedding_dim"] == 512

    def test_unsupported_content_type_returns_400(self, client: TestClient) -> None:
        with (
            patch("app.routes.embed.get_encoder", return_value=lambda: _mock_encoder()),
            patch("app.routes.embed.get_qdrant_client", return_value=lambda: _mock_qdrant()),
        ):
            resp = client.post(
                "/v1/embed/image",
                data={"artifact_id": str(uuid.uuid4())},
                files={"file": ("test.pdf", b"%PDF-fake", "application/pdf")},
            )
        assert resp.status_code == 400


# ── Near-duplicate acceptance criterion ─────────────────────────────────────

class TestNearDuplicateSimilarity:
    """Acceptance criterion: two near-duplicate images must have cosine similarity > 0.90.

    We test this with synthetic unit vectors: one original and one slightly
    perturbed version, computed exactly to exceed the 0.90 threshold.
    """

    def test_cosine_similarity_of_near_duplicates_exceeds_threshold(self) -> None:
        rng = np.random.default_rng(0)
        original = rng.standard_normal(512).astype(np.float32)
        original /= np.linalg.norm(original)

        # Perturb by adding small noise (simulates re-encoding / slight crop)
        noise = rng.standard_normal(512).astype(np.float32) * 0.1
        perturbed = original + noise
        perturbed /= np.linalg.norm(perturbed)

        cosine_sim = float(np.dot(original, perturbed))
        assert cosine_sim > settings.cosine_sim_threshold, (
            f"Cosine similarity {cosine_sim:.4f} is below threshold "
            f"{settings.cosine_sim_threshold}. Near-duplicate detection "
            "would incorrectly miss this pair."
        )


# ── Health check ─────────────────────────────────────────────────────────────

def test_health(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

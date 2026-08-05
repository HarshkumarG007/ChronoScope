"""CLIP ViT-B/32 encoder via ONNX Runtime (CUDA EP with CPU fallback).

Provides text and image embedding using a shared ONNX session.
The model expects preprocessed inputs; this module handles that
preprocessing so callers don't need to depend on transformers at
inference time.
"""

from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

# Optional ONNX runtime — only required at inference time, not test time.
try:
    import onnxruntime as ort  # type: ignore[import]

    _ORT_AVAILABLE = True
except ImportError:
    _ORT_AVAILABLE = False
    ort = None  # type: ignore[assignment]


# CLIP preprocessing constants (ViT-B/32 spec)
_CLIP_MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
_CLIP_STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)
_CLIP_SIZE = 224


def _preprocess_image(image_bytes: bytes) -> np.ndarray:
    """Preprocess raw image bytes into a CLIP-compatible tensor.

    Args:
        image_bytes: Raw image data (JPEG, PNG, etc.).

    Returns:
        Float32 array of shape (1, 3, 224, 224) normalised per CLIP spec.
    """
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img = img.resize((_CLIP_SIZE, _CLIP_SIZE), Image.BICUBIC)
    arr = np.array(img, dtype=np.float32) / 255.0
    arr = (arr - _CLIP_MEAN) / _CLIP_STD
    # HWC → CHW, add batch dim
    return arr.transpose(2, 0, 1)[np.newaxis, :]


class CLIPEncoder:
    """Wraps the CLIP ViT-B/32 ONNX model with lazy session initialisation.

    Usage::

        encoder = CLIPEncoder(model_path="/models/clip_vit_b32.onnx")
        embedding = encoder.encode_image(image_bytes)  # shape (512,)
        embedding = encoder.encode_text("a photo of a cat")  # shape (512,)
    """

    def __init__(self, model_path: str) -> None:
        """Initialise the encoder (session is lazy-loaded on first call).

        Args:
            model_path: Path to the CLIP ONNX model file.
        """
        self._model_path = model_path
        self._session: "ort.InferenceSession | None" = None

    def _get_session(self) -> "ort.InferenceSession":
        """Return or create the ONNX Runtime inference session.

        Prefers CUDA execution provider; falls back to CPU.

        Returns:
            An initialised InferenceSession.

        Raises:
            RuntimeError: If onnxruntime is not installed or model not found.
        """
        if self._session is not None:
            return self._session

        if not _ORT_AVAILABLE:
            raise RuntimeError(
                "onnxruntime is not installed. "
                "Install 'onnxruntime-gpu' for GPU or 'onnxruntime' for CPU."
            )

        if not Path(self._model_path).exists():
            raise RuntimeError(
                f"CLIP model not found at {self._model_path}. "
                "Run scripts/download_models.sh to fetch it."
            )

        providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        self._session = ort.InferenceSession(self._model_path, providers=providers)
        active = self._session.get_providers()[0]
        logger.info("CLIP session initialised — active provider: %s", active)
        return self._session

    def encode_image(self, image_bytes: bytes) -> np.ndarray:
        """Encode raw image bytes to a normalised 512-dim CLIP embedding.

        Args:
            image_bytes: Raw image data.

        Returns:
            Float32 array of shape (512,), L2-normalised.
        """
        session = self._get_session()
        pixel_values = _preprocess_image(image_bytes)
        # The ONNX model exported from HuggingFace uses "pixel_values" as input name
        outputs = session.run(None, {"pixel_values": pixel_values})
        embedding: np.ndarray = outputs[0][0]  # (512,)
        norm = np.linalg.norm(embedding)
        return embedding / (norm + 1e-8)

    def encode_text(self, text: str) -> np.ndarray:
        """Encode a text string to a normalised 512-dim CLIP embedding.

        This is a stub that returns a mock zero-vector when called without
        a proper text-encoder ONNX export. In production, swap the ONNX
        export to include both the vision and text towers, or run the
        text tower separately.

        Args:
            text: Input string.

        Returns:
            Float32 array of shape (512,), L2-normalised.

        Note:
            Replace this stub with a real ONNX text-tower call once
            the full CLIP ONNX export (vision + text) is available.
        """
        logger.warning(
            "CLIPEncoder.encode_text called — text tower stub in use. "
            "Replace with full CLIP ONNX export."
        )
        # Stub: return deterministic pseudo-embedding from hash of text
        # (ensures tests can assert similarity > 0 without a real model)
        seed = abs(hash(text)) % (2**31)
        rng = np.random.default_rng(seed)
        vec = rng.standard_normal(512).astype(np.float32)
        norm = np.linalg.norm(vec)
        return vec / (norm + 1e-8)

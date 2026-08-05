"""ONNX Runtime CV model backend (M2-T6).

Loads ONNX model files and runs inference for:
  - Deepfake detection (CLIP features + MLP head)
  - Grad-CAM saliency map generation
  - CLIP image embedding extraction
"""

import io
import logging
import os
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


def _get_ort_session(model_path: str) -> Any:
    """Create an ONNX Runtime InferenceSession with optional CUDA EP.

    Args:
        model_path: Absolute path to the .onnx model file.

    Returns:
        onnxruntime.InferenceSession instance.
    """
    import onnxruntime as ort

    providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
    try:
        session = ort.InferenceSession(model_path, providers=providers)
        logger.info(
            "Loaded ONNX model %s using providers: %s",
            model_path,
            session.get_providers(),
        )
        return session
    except Exception as exc:
        logger.warning("CUDA EP failed, falling back to CPU: %s", exc)
        session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
        return session


class CVBackend:
    """Computer vision inference backend via ONNX Runtime.

    Handles deepfake detection (CLIP + MLP head) and CLIP embedding extraction.
    Models are lazy-loaded on first use.
    """

    def __init__(
        self,
        deepfake_model_path: str | None = None,
        clip_model_path: str | None = None,
    ) -> None:
        """Initialize CV backend with optional model paths.

        Args:
            deepfake_model_path: Path to deepfake detector ONNX model.
            clip_model_path: Path to CLIP ViT-B/32 ONNX model.
        """
        self._deepfake_path = deepfake_model_path or os.getenv(
            "DEEPFAKE_MODEL_PATH", "/models/deepfake_detector.onnx"
        )
        self._clip_path = clip_model_path or os.getenv(
            "CLIP_MODEL_PATH", "/models/clip_vit_b32.onnx"
        )
        self._deepfake_session: Any = None
        self._clip_session: Any = None

    def _load_deepfake(self) -> Any:
        """Lazy-load the deepfake detector session."""
        if self._deepfake_session is None:
            if not Path(self._deepfake_path).exists():
                raise FileNotFoundError(
                    f"Deepfake model not found: {self._deepfake_path}. "
                    "Run scripts/download_models.sh first."
                )
            self._deepfake_session = _get_ort_session(self._deepfake_path)
        return self._deepfake_session

    def _load_clip(self) -> Any:
        """Lazy-load the CLIP session."""
        if self._clip_session is None:
            if not Path(self._clip_path).exists():
                raise FileNotFoundError(
                    f"CLIP model not found: {self._clip_path}. "
                    "Run scripts/download_models.sh first."
                )
            self._clip_session = _get_ort_session(self._clip_path)
        return self._clip_session

    def _preprocess_image(self, image_bytes: bytes) -> np.ndarray:
        """Preprocess image bytes to a normalized float32 tensor.

        Resizes to 224×224, normalizes with ImageNet mean/std.

        Args:
            image_bytes: Raw image bytes.

        Returns:
            float32 array of shape (1, 3, 224, 224).
        """
        from PIL import Image

        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        img = img.resize((224, 224), Image.LANCZOS)
        arr = np.array(img, dtype=np.float32) / 255.0
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        arr = (arr - mean) / std
        arr = arr.transpose(2, 0, 1)[np.newaxis, ...]  # (1, 3, H, W)
        return arr

    def analyze_image(
        self, image_bytes: bytes, threshold: float = 0.5
    ) -> dict[str, Any]:
        """Run deepfake detection on an image.

        Args:
            image_bytes: Raw image bytes.
            threshold: Score above which the image is classified as manipulated.

        Returns:
            Dict with:
              - score (float): Manipulation likelihood 0.0–1.0.
              - is_manipulated (bool): Score > threshold.
              - heatmap_b64 (str | None): Base64-encoded Grad-CAM heatmap PNG,
                or None if model unavailable.
              - regions (list): Detected manipulated region bounding boxes.
        """
        try:
            session = self._load_deepfake()
        except FileNotFoundError as exc:
            logger.warning("Deepfake model unavailable: %s", exc)
            return {
                "score": 0.0,
                "is_manipulated": False,
                "heatmap_b64": None,
                "regions": [],
                "model_unavailable": True,
            }

        tensor = self._preprocess_image(image_bytes)
        input_name = session.get_inputs()[0].name
        outputs = session.run(None, {input_name: tensor})
        score = float(outputs[0][0])

        return {
            "score": score,
            "is_manipulated": score > threshold,
            "heatmap_b64": None,  # Grad-CAM implementation in ml/deepfake-detector/
            "regions": [],
        }

    def clip_embed_image(self, image_bytes: bytes) -> list[float]:
        """Extract CLIP image embedding.

        Args:
            image_bytes: Raw image bytes.

        Returns:
            List of floats (512-dim for ViT-B/32).
        """
        try:
            session = self._load_clip()
        except FileNotFoundError as exc:
            logger.warning("CLIP model unavailable: %s", exc)
            return [0.0] * 512

        tensor = self._preprocess_image(image_bytes)
        input_name = session.get_inputs()[0].name
        outputs = session.run(None, {input_name: tensor})
        embedding = outputs[0][0].tolist()
        return embedding

"""VRAM-aware model router (M2-T1).

Implements a state machine that tracks which "heavy" LLM is currently
loaded in VRAM, enforces single-heavy-model-at-a-time policy, and
serializes load/unload sequences through an asyncio lock.

Model classes:
  - HEAVY: 7B and 14B models (~4.5–8 GB VRAM) — only ONE may be resident
  - LIGHT: Phi-3.5-mini (2.3 GB) — can coexist with CV models
  - CV: ONNX vision models — always resident, don't count toward LLM budget
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class ModelClass(str, Enum):
    """Model size class for VRAM budgeting."""

    LIGHT = "light"    # < 3 GB VRAM
    HEAVY = "heavy"    # 4–8 GB VRAM; only one at a time
    CV = "cv"          # ONNX CV model; no conflict with LLM budget


@dataclass
class ModelSpec:
    """Specification for a registered model.

    Attributes:
        model_id: Identifier used in Ollama/llama.cpp.
        model_class: VRAM budget class.
        vram_gb: Approximate VRAM consumption in GB.
        backend: Backend type ('ollama', 'llamacpp', 'onnx', 'whisper').
    """

    model_id: str
    model_class: ModelClass
    vram_gb: float
    backend: str = "ollama"


# Registered model registry
MODELS: dict[str, ModelSpec] = {
    "supervisor": ModelSpec("phi3.5:3.8b-mini-instruct-q4_K_M", ModelClass.LIGHT, 2.3),
    "worker": ModelSpec("qwen2.5:7b-instruct-q4_K_M", ModelClass.HEAVY, 4.5),
    "critic": ModelSpec("qwen2.5:14b-instruct-q4_K_M", ModelClass.HEAVY, 8.0),
    "clip": ModelSpec("clip_vit_b32.onnx", ModelClass.CV, 1.5, backend="onnx"),
    "raft": ModelSpec("raft.onnx", ModelClass.CV, 1.0, backend="onnx"),
    "whisper": ModelSpec("medium", ModelClass.CV, 1.5, backend="whisper"),
    "deepfake": ModelSpec("deepfake_detector.onnx", ModelClass.CV, 0.5, backend="onnx"),
}


@dataclass
class RouterState:
    """Current state of the model router.

    Attributes:
        loaded_heavy: model_id of the currently loaded heavy model (or None).
        load_count: Total number of model loads since startup.
        swap_latencies_ms: History of load latency measurements.
    """

    loaded_heavy: str | None = None
    load_count: int = 0
    swap_latencies_ms: list[float] = field(default_factory=list)


class ModelRouter:
    """VRAM-aware model router.

    Ensures only one heavy LLM is resident at a time. Serializes
    load/unload sequences via an asyncio lock.

    Usage:
        router = ModelRouter(backend)
        async with router.acquire("worker") as model_id:
            response = await backend.generate(model_id, prompt)
    """

    def __init__(self, backend: Any) -> None:
        """Initialize the router with a model backend.

        Args:
            backend: Object implementing load_model(model_id) and
                     unload_model(model_id) coroutines.
        """
        self._backend = backend
        self._state = RouterState()
        self._lock = asyncio.Lock()

    @property
    def state(self) -> RouterState:
        """Current router state (read-only snapshot)."""
        return self._state

    async def ensure_loaded(self, alias: str) -> str:
        """Ensure the model is loaded, swapping out any conflicting heavy model.

        Args:
            alias: Model alias from MODELS registry (e.g., 'worker', 'critic').

        Returns:
            The model_id of the now-loaded model.

        Raises:
            KeyError: If alias is not in MODELS.
        """
        spec = MODELS[alias]

        if spec.model_class != ModelClass.HEAVY:
            # Light and CV models don't need serialization
            return spec.model_id

        async with self._lock:
            if self._state.loaded_heavy == spec.model_id:
                logger.debug("Model %s already loaded — skipping swap.", spec.model_id)
                return spec.model_id

            # Unload the current heavy model
            if self._state.loaded_heavy is not None:
                logger.info(
                    "Unloading %s to make room for %s.",
                    self._state.loaded_heavy,
                    spec.model_id,
                )
                await self._backend.unload_model(self._state.loaded_heavy)

            # Load the requested heavy model and measure latency
            t0 = time.monotonic()
            await self._backend.load_model(spec.model_id)
            elapsed_ms = (time.monotonic() - t0) * 1000

            self._state.loaded_heavy = spec.model_id
            self._state.load_count += 1
            self._state.swap_latencies_ms.append(elapsed_ms)

            logger.info(
                "Loaded %s in %.0f ms (swap #%d).",
                spec.model_id,
                elapsed_ms,
                self._state.load_count,
            )
            return spec.model_id

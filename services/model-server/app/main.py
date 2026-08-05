"""Model Server FastAPI app — exposes /v1/generate, /v1/embed, /v1/analyze-image."""

import os
from typing import Any

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import StreamingResponse
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel

from app.cv_backend import CVBackend
from app.llm_backend import OllamaBackend
from app.router import ModelRouter

app = FastAPI(
    title="Chronoscope Model Server",
    description="VRAM-aware router for LLM, CV, and audio inference.",
    version="1.0.0",
)
Instrumentator().instrument(app).expose(app, endpoint="/metrics")

# Backend instances (initialized at startup)
_llm_backend: OllamaBackend | None = None
_router: ModelRouter | None = None
_cv_backend: CVBackend = CVBackend()


@app.on_event("startup")
async def startup() -> None:
    """Initialize backends on startup."""
    global _llm_backend, _router
    ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    _llm_backend = OllamaBackend(base_url=ollama_url)
    _router = ModelRouter(_llm_backend)


@app.on_event("shutdown")
async def shutdown() -> None:
    """Close backends on shutdown."""
    if _llm_backend:
        await _llm_backend.aclose()


@app.get("/health")
async def health() -> dict[str, str]:
    """Health check."""
    return {"status": "ok", "service": "model-server"}


@app.get("/v1/router/state")
async def router_state() -> dict[str, Any]:
    """Return current router state (loaded model, swap count, latencies)."""
    if not _router:
        raise HTTPException(status_code=503, detail="Router not initialized.")
    state = _router.state
    return {
        "loaded_heavy": state.loaded_heavy,
        "load_count": state.load_count,
        "avg_swap_latency_ms": (
            sum(state.swap_latencies_ms) / len(state.swap_latencies_ms)
            if state.swap_latencies_ms else 0.0
        ),
    }


class GenerateRequest(BaseModel):
    """LLM generation request."""

    model_alias: str
    prompt: str
    system: str | None = None
    temperature: float = 0.1
    max_tokens: int = 2048


class GenerateResponse(BaseModel):
    """LLM generation response."""

    text: str
    model_id: str


@app.post("/v1/generate", response_model=GenerateResponse)
async def generate(req: GenerateRequest) -> GenerateResponse:
    """Generate text from the specified model alias.

    The router ensures the correct model is loaded (swapping if needed).

    Args:
        req: GenerateRequest with model alias and prompt.

    Returns:
        GenerateResponse with generated text and model ID.
    """
    if not _router or not _llm_backend:
        raise HTTPException(status_code=503, detail="Model server not ready.")

    model_id = await _router.ensure_loaded(req.model_alias)
    text = await _llm_backend.generate(
        model_id=model_id,
        prompt=req.prompt,
        system=req.system,
        temperature=req.temperature,
        max_tokens=req.max_tokens,
    )
    return GenerateResponse(text=text, model_id=model_id)


class EmbedRequest(BaseModel):
    """Text embedding request."""

    text: str
    model_alias: str = "worker"


@app.post("/v1/embed")
async def embed(req: EmbedRequest) -> dict[str, Any]:
    """Compute a text embedding.

    Args:
        req: EmbedRequest with text and model alias.

    Returns:
        Dict with 'embedding' (list of floats).
    """
    if not _llm_backend:
        raise HTTPException(status_code=503, detail="Model server not ready.")

    from app.router import MODELS
    spec = MODELS.get(req.model_alias)
    if not spec:
        raise HTTPException(status_code=400, detail=f"Unknown model alias: {req.model_alias}")

    embedding = await _llm_backend.embed(spec.model_id, req.text)
    return {"embedding": embedding, "model_id": spec.model_id}


class AnalyzeImageRequest(BaseModel):
    """Image analysis request (base64-encoded image)."""

    image_b64: str
    threshold: float = 0.5


@app.post("/v1/analyze-image")
async def analyze_image(req: AnalyzeImageRequest) -> dict[str, Any]:
    """Run deepfake detection on a base64-encoded image.

    Args:
        req: AnalyzeImageRequest with base64 image and threshold.

    Returns:
        Dict with score, is_manipulated, heatmap_b64, regions.
    """
    import base64
    try:
        image_bytes = base64.b64decode(req.image_b64)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 image data.")

    result = _cv_backend.analyze_image(image_bytes, threshold=req.threshold)
    return result

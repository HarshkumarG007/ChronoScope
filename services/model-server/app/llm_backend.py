"""Ollama / llama.cpp LLM backend client (M2-T1).

Provides load/unload/generate operations against an Ollama instance
(dev) or a raw llama.cpp HTTP server (prod-like for GPU benchmarks).
"""

import logging
from typing import Any, AsyncIterator

import httpx

logger = logging.getLogger(__name__)


class OllamaBackend:
    """Ollama HTTP API client.

    Supports streaming and non-streaming generation, and explicit
    model load/unload operations via Ollama's keep_alive API.
    """

    def __init__(self, base_url: str = "http://localhost:11434") -> None:
        """Initialize the Ollama backend.

        Args:
            base_url: Base URL of the Ollama server.
        """
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(base_url=self._base_url, timeout=120.0)

    async def load_model(self, model_id: str) -> None:
        """Pre-load a model into Ollama (warms VRAM).

        Uses the /api/generate endpoint with keep_alive=-1 to ensure
        the model stays resident until explicitly unloaded.

        Args:
            model_id: Ollama model name (e.g., 'qwen2.5:7b-instruct-q4_K_M').
        """
        logger.info("Loading model %s into Ollama...", model_id)
        await self._client.post(
            "/api/generate",
            json={"model": model_id, "prompt": "", "keep_alive": -1},
        )

    async def unload_model(self, model_id: str) -> None:
        """Unload a model from Ollama VRAM.

        Uses keep_alive=0 to immediately release GPU memory.

        Args:
            model_id: Ollama model name.
        """
        logger.info("Unloading model %s from Ollama...", model_id)
        await self._client.post(
            "/api/generate",
            json={"model": model_id, "prompt": "", "keep_alive": 0},
        )

    async def generate(
        self,
        model_id: str,
        prompt: str,
        system: str | None = None,
        temperature: float = 0.1,
        max_tokens: int = 2048,
        stream: bool = False,
    ) -> str:
        """Generate a completion from the given model.

        Args:
            model_id: Ollama model name.
            prompt: User prompt.
            system: Optional system prompt.
            temperature: Sampling temperature (lower = more deterministic).
            max_tokens: Maximum output token count.
            stream: If True, uses streaming generation (not currently used here).

        Returns:
            Generated text string.

        Raises:
            httpx.HTTPStatusError: On API error.
        """
        payload: dict[str, Any] = {
            "model": model_id,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        if system:
            payload["system"] = system

        resp = await self._client.post("/api/generate", json=payload)
        resp.raise_for_status()
        return resp.json().get("response", "")

    async def generate_stream(
        self,
        model_id: str,
        prompt: str,
        system: str | None = None,
        temperature: float = 0.1,
    ) -> AsyncIterator[str]:
        """Stream generated tokens one chunk at a time.

        Args:
            model_id: Ollama model name.
            prompt: User prompt.
            system: Optional system prompt.
            temperature: Sampling temperature.

        Yields:
            Text chunks as they are generated.
        """
        import json as _json

        payload: dict[str, Any] = {
            "model": model_id,
            "prompt": prompt,
            "stream": True,
            "options": {"temperature": temperature},
        }
        if system:
            payload["system"] = system

        async with self._client.stream("POST", "/api/generate", json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if line:
                    chunk = _json.loads(line)
                    if text := chunk.get("response"):
                        yield text
                    if chunk.get("done"):
                        break

    async def embed(self, model_id: str, text: str) -> list[float]:
        """Compute a text embedding via Ollama.

        Args:
            model_id: Embedding model name (e.g., 'bge-small-en-v1.5').
            text: Input text to embed.

        Returns:
            List of float embedding values.
        """
        resp = await self._client.post(
            "/api/embeddings", json={"model": model_id, "prompt": text}
        )
        resp.raise_for_status()
        return resp.json().get("embedding", [])

    async def aclose(self) -> None:
        """Close the underlying HTTP client."""
        await self._client.aclose()

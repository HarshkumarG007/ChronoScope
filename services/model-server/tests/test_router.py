"""Tests for the VRAM-aware model router state machine (M2-T1).

Tests run against a mocked backend — no GPU required.
GPU integration tests are marked @pytest.mark.gpu.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.router import ModelRouter, ModelClass, MODELS


@pytest.fixture
def mock_backend():
    """Create a mock backend with load/unload methods."""
    backend = MagicMock()
    backend.load_model = AsyncMock()
    backend.unload_model = AsyncMock()
    return backend


@pytest.fixture
def router(mock_backend):
    """Create a ModelRouter with mocked backend."""
    return ModelRouter(mock_backend)


@pytest.mark.asyncio
async def test_initial_state_has_no_loaded_model(router: ModelRouter) -> None:
    """Router starts with no heavy model loaded."""
    assert router.state.loaded_heavy is None
    assert router.state.load_count == 0


@pytest.mark.asyncio
async def test_loading_heavy_model_updates_state(router: ModelRouter, mock_backend: MagicMock) -> None:
    """Loading a heavy model calls load_model and updates state."""
    model_id = await router.ensure_loaded("worker")

    assert model_id == MODELS["worker"].model_id
    assert router.state.loaded_heavy == MODELS["worker"].model_id
    assert router.state.load_count == 1
    mock_backend.load_model.assert_awaited_once_with(MODELS["worker"].model_id)


@pytest.mark.asyncio
async def test_loading_same_heavy_model_skips_swap(router: ModelRouter, mock_backend: MagicMock) -> None:
    """Loading the same heavy model twice does not trigger a swap."""
    await router.ensure_loaded("worker")
    await router.ensure_loaded("worker")  # Should be a no-op

    assert router.state.load_count == 1  # Only loaded once
    mock_backend.load_model.assert_awaited_once()
    mock_backend.unload_model.assert_not_awaited()


@pytest.mark.asyncio
async def test_swapping_heavy_model_unloads_first(router: ModelRouter, mock_backend: MagicMock) -> None:
    """Loading model B while model A is loaded triggers unload(A) then load(B)."""
    await router.ensure_loaded("worker")
    await router.ensure_loaded("critic")

    assert router.state.loaded_heavy == MODELS["critic"].model_id
    assert router.state.load_count == 2

    # Verify call order: load(worker), unload(worker), load(critic)
    calls = []
    for c in mock_backend.method_calls:
        calls.append((c[0], c[1][0]))

    assert calls == [
        ("load_model", MODELS["worker"].model_id),
        ("unload_model", MODELS["worker"].model_id),
        ("load_model", MODELS["critic"].model_id),
    ]


@pytest.mark.asyncio
async def test_light_model_skips_locking(router: ModelRouter, mock_backend: MagicMock) -> None:
    """Light models (supervisor) bypass the heavy model lock entirely."""
    model_id = await router.ensure_loaded("supervisor")

    assert model_id == MODELS["supervisor"].model_id
    # No load/unload calls — light models are handled by Ollama natively
    mock_backend.load_model.assert_not_awaited()
    mock_backend.unload_model.assert_not_awaited()
    assert router.state.loaded_heavy is None  # Still None


@pytest.mark.asyncio
async def test_swap_latency_recorded(router: ModelRouter, mock_backend: MagicMock) -> None:
    """Swap latency is recorded for each heavy model load."""
    await router.ensure_loaded("worker")
    await router.ensure_loaded("critic")

    assert len(router.state.swap_latencies_ms) == 2
    assert all(lat >= 0 for lat in router.state.swap_latencies_ms)


@pytest.mark.asyncio
async def test_concurrent_load_requests_serialized(router: ModelRouter, mock_backend: MagicMock) -> None:
    """Concurrent ensure_loaded calls are serialized — no double-loads."""
    # Simulate concurrent requests for the same heavy model
    results = await asyncio.gather(
        router.ensure_loaded("worker"),
        router.ensure_loaded("worker"),
        router.ensure_loaded("worker"),
    )

    # All return the same model_id
    assert all(r == MODELS["worker"].model_id for r in results)
    # But load was called only ONCE
    assert router.state.load_count == 1

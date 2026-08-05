#!/usr/bin/env python3
"""M2-T2: Benchmark harness for Chronoscope model and CV services.

Runs a fixed suite of requests against the model-server and vector-service,
captures p50/p95/p99 latency, and outputs a Markdown report.

Usage::

    python bench/run_benchmarks.py [--output bench/results/YYYY-MM-DD.md]

GPU VRAM monitoring is done by sampling ``nvidia-smi`` at 200 ms intervals
in a background thread. Results are reported alongside latency percentiles.

Mark as BLOCKED if GPU hardware is not available — do not fabricate numbers.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import statistics
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

# ── Service base URLs (override via env) ────────────────────────────────────
MODEL_SERVER_URL = os.getenv("MODEL_SERVER_URL", "http://localhost:8002")
VECTOR_SERVICE_URL = os.getenv("VECTOR_SERVICE_URL", "http://localhost:8003")


# ── VRAM sampler ─────────────────────────────────────────────────────────────

def _sample_vram_mb(stop_event: threading.Event, results: list[float]) -> None:
    """Thread target: sample GPU VRAM usage every 200 ms until stop_event is set.

    Args:
        stop_event: Signal to terminate the sampling loop.
        results: Shared list to append VRAM readings (in MB) to.
    """
    try:
        while not stop_event.is_set():
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                text=True,
            )
            readings = [float(x.strip()) for x in out.splitlines() if x.strip()]
            results.extend(readings)
            time.sleep(0.2)
    except FileNotFoundError:
        # nvidia-smi not available — skip VRAM sampling silently
        pass
    except Exception:  # noqa: BLE001
        pass


@dataclass
class BenchResult:
    """Latency and VRAM measurements for a single benchmark scenario.

    Attributes:
        scenario: Human-readable scenario name.
        n_requests: Number of completed requests.
        latencies_ms: Recorded per-request latency in milliseconds.
        errors: Number of failed requests.
        vram_samples_mb: VRAM readings taken during the run.
        blocked: If True, scenario could not run (e.g., missing GPU/model).
        blocked_reason: Explanation for why scenario is blocked.
    """

    scenario: str
    n_requests: int = 0
    latencies_ms: list[float] = field(default_factory=list)
    errors: int = 0
    vram_samples_mb: list[float] = field(default_factory=list)
    blocked: bool = False
    blocked_reason: str = ""

    def p50(self) -> float | None:
        """50th percentile latency in ms, or None if no data."""
        return statistics.median(self.latencies_ms) if self.latencies_ms else None

    def p95(self) -> float | None:
        """95th percentile latency in ms, or None if no data."""
        if not self.latencies_ms:
            return None
        sorted_lats = sorted(self.latencies_ms)
        idx = int(len(sorted_lats) * 0.95)
        return sorted_lats[min(idx, len(sorted_lats) - 1)]

    def p99(self) -> float | None:
        """99th percentile latency in ms, or None if no data."""
        if not self.latencies_ms:
            return None
        sorted_lats = sorted(self.latencies_ms)
        idx = int(len(sorted_lats) * 0.99)
        return sorted_lats[min(idx, len(sorted_lats) - 1)]

    def peak_vram_mb(self) -> float | None:
        """Peak VRAM reading in MB, or None if no GPU samples taken."""
        return max(self.vram_samples_mb) if self.vram_samples_mb else None


# ── Individual scenario runners ──────────────────────────────────────────────

def run_scenario(
    scenario_name: str,
    fn: Any,
    n: int = 20,
) -> BenchResult:
    """Run a benchmark scenario n times and collect latency/VRAM stats.

    Args:
        scenario_name: Human-readable name.
        fn: Callable[[], None] representing one request.
        n: Number of repetitions.

    Returns:
        BenchResult with collected statistics.
    """
    result = BenchResult(scenario=scenario_name)
    stop_event = threading.Event()
    vram_thread = threading.Thread(
        target=_sample_vram_mb, args=(stop_event, result.vram_samples_mb), daemon=True
    )
    vram_thread.start()

    for _ in range(n):
        t0 = time.perf_counter()
        try:
            fn()
        except Exception:  # noqa: BLE001
            result.errors += 1
        else:
            result.n_requests += 1
            result.latencies_ms.append((time.perf_counter() - t0) * 1000)

    stop_event.set()
    vram_thread.join(timeout=1.0)
    return result


def bench_health_model_server(client: httpx.Client) -> BenchResult:
    """Scenario: GET /health on the model server."""
    return run_scenario(
        "model-server /health",
        lambda: client.get(f"{MODEL_SERVER_URL}/health").raise_for_status(),
        n=50,
    )


def bench_health_vector_service(client: httpx.Client) -> BenchResult:
    """Scenario: GET /health on the vector service."""
    return run_scenario(
        "vector-service /health",
        lambda: client.get(f"{VECTOR_SERVICE_URL}/health").raise_for_status(),
        n=50,
    )


def bench_text_embed(client: httpx.Client) -> BenchResult:
    """Scenario: POST /v1/embed/text — text embedding latency."""
    import uuid

    def _req() -> None:
        client.post(
            f"{VECTOR_SERVICE_URL}/v1/embed/text",
            json={
                "text": "A satellite image showing troop movements near the border.",
                "artifact_id": str(uuid.uuid4()),
            },
            timeout=30,
        ).raise_for_status()

    return run_scenario("vector-service /v1/embed/text", _req, n=20)


def bench_llm_generate(client: httpx.Client) -> BenchResult:
    """Scenario: POST /v1/generate — LLM generation (BLOCKED without GPU/model)."""
    # Check model server is reachable first
    try:
        client.get(f"{MODEL_SERVER_URL}/health", timeout=3).raise_for_status()
    except Exception:
        r = BenchResult(scenario="model-server /v1/generate", blocked=True)
        r.blocked_reason = "BLOCKED: model-server not reachable. Start with `make up`."
        return r

    def _req() -> None:
        client.post(
            f"{MODEL_SERVER_URL}/v1/generate",
            json={"model": "supervisor", "prompt": "Summarise this claim in one sentence.", "max_tokens": 60},
            timeout=60,
        ).raise_for_status()

    return run_scenario("model-server /v1/generate", _req, n=10)


# ── Report renderer ──────────────────────────────────────────────────────────

def _fmt(val: float | None, unit: str = "ms") -> str:
    """Format a nullable float with its unit, or return 'N/A'."""
    return f"{val:.1f} {unit}" if val is not None else "N/A"


def render_markdown_report(results: list[BenchResult], run_date: str) -> str:
    """Render benchmark results as a Markdown table.

    Args:
        results: List of BenchResult instances.
        run_date: ISO date string for the report header.

    Returns:
        Markdown-formatted report string.
    """
    lines = [
        f"# Chronoscope Benchmark Report — {run_date}",
        "",
        "| Scenario | N | p50 | p95 | p99 | Errors | Peak VRAM |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in results:
        if r.blocked:
            lines.append(f"| {r.scenario} | — | — | — | — | — | ⚠️ {r.blocked_reason} |")
        else:
            lines.append(
                f"| {r.scenario} | {r.n_requests} "
                f"| {_fmt(r.p50())} | {_fmt(r.p95())} | {_fmt(r.p99())} "
                f"| {r.errors} | {_fmt(r.peak_vram_mb(), 'MB')} |"
            )
    lines += [
        "",
        "> Generated by `bench/run_benchmarks.py`. "
        "GPU VRAM sampled via `nvidia-smi` at 200 ms intervals.",
        "> Latency targets per architecture doc Section 10: "
        "p95 < 2 000 ms for generation, p95 < 200 ms for embedding.",
    ]
    return "\n".join(lines)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    """Run all benchmark scenarios and write a Markdown report."""
    parser = argparse.ArgumentParser(description="Chronoscope benchmark harness")
    default_output = (
        Path("bench/results")
        / f"{datetime.date.today().isoformat()}.md"
    )
    parser.add_argument("--output", default=str(default_output), help="Output .md path")
    args = parser.parse_args()

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print("Running Chronoscope benchmark suite...")
    with httpx.Client(timeout=60.0) as client:
        results = [
            bench_health_model_server(client),
            bench_health_vector_service(client),
            bench_text_embed(client),
            bench_llm_generate(client),
        ]

    run_date = datetime.date.today().isoformat()
    report = render_markdown_report(results, run_date)
    output_path.write_text(report, encoding="utf-8")
    print(report)
    print(f"\nReport written to: {output_path}")


if __name__ == "__main__":
    main()

# Benchmarks

This document tracks performance benchmarks against the target constraints defined in the architecture specification.

## Target Constraints
- **Hardware Profile**: Consumer laptop equipped with an 8GB VRAM GPU (e.g., RTX 3060/4060).
- **Peak VRAM Limit**: &lt; 7.5GB total across all active services.
- **LLM Swap Latency**: The router must unload and load a new heavy model within 5,000ms.
- **Text Generation Latency (p95)**: &lt; 2,000ms time-to-first-token.
- **Embedding Generation Latency (p95)**: &lt; 200ms per text chunk/image.
- **Temporal Graph Queries (As-of)**: &lt; 50ms for a local network of up to 100 related claims.

## CI Benchmark Gate
The `bench/run_benchmarks.py` script runs on the self-hosted GPU runner during the CI pipeline. It concurrently polls `nvidia-smi` at 200ms intervals to verify the VRAM constraint. If the p95 latency for critical paths (generation, embedding) regresses by more than 20% compared to the baseline, the `benchmark-regression.yml` CI job will fail, gating the PR.

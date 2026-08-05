# Chronoscope

> *"See how a story became a lie, one timestamp at a time."*

**Chronoscope** is a fully local, privacy-preserving forensic platform that ingests text, images, video, and audio, builds a temporal knowledge graph tracking how claims and media artifacts mutate across sources and time, and deploys a coordinated team of specialized AI agents to produce a chain-of-custody investigation report a human analyst can trust and defend.

[![CI](https://github.com/your-org/chronoscope/actions/workflows/test.yml/badge.svg)](https://github.com/your-org/chronoscope/actions/workflows/test.yml)
[![Security Scan](https://github.com/your-org/chronoscope/actions/workflows/security-scan.yml/badge.svg)](https://github.com/your-org/chronoscope/actions/workflows/security-scan.yml)

---

## Quick Start

### Prerequisites

- Docker + Docker Compose v2
- NVIDIA GPU with 8GB+ VRAM (RTX 4060 or better) + `nvidia-container-toolkit` (for GPU mode)
- Python 3.11+ (for running scripts outside Docker)
- Node.js 20+ (for frontend development)
- `make`

### 1. Clone & Configure

```bash
git clone https://github.com/your-org/chronoscope.git
cd chronoscope
cp .env.example .env
# Edit .env with your secrets (see .env.example for docs)
```

### 2. Start Infrastructure

```bash
make up            # Starts all infra containers (CPU mode)
make up-gpu        # GPU passthrough mode (requires nvidia-container-toolkit)
```

### 3. Download Models

```bash
bash scripts/download_models.sh
```

### 4. Seed Demo Case

```bash
python scripts/seed_demo_case.py
```

### 5. Open UI

Navigate to [http://localhost:3000](http://localhost:3000)

---

## Architecture

See [docs/architecture.md](docs/architecture.md) for the full system design.

```
Frontend (React + Vite)  →  API Gateway (FastAPI)
  ↓ WebSocket streaming
Agent Orchestrator (LangGraph)  →  6 specialized agents
  ↓
Model Server (Ollama + ONNX Runtime + faster-whisper)
  ↓
Vector DB (Qdrant) + Temporal Knowledge Graph (Neo4j)
```

All components run as Docker Compose services on WSL2/Linux. No external API calls at runtime.

---

## Services

| Service | Port | Description |
|---|---|---|
| `api-gateway` | 8000 | FastAPI REST + WebSocket gateway |
| `ingestion` | 8001 | Sandboxed file intake & processing |
| `agent-orchestrator` | 8002 | LangGraph multi-agent pipeline |
| `model-server` | 8003 | VRAM-aware LLM + CV model router |
| `graph-service` | 8004 | Neo4j bi-temporal graph API |
| `vector-service` | 8005 | Qdrant embedding store |
| `frontend` | 3000 | React web UI |
| `postgres` | 5432 | Case metadata + audit log |
| `minio` | 9000 | S3-compatible blob storage |
| `neo4j` | 7474/7687 | Temporal knowledge graph |
| `qdrant` | 6333 | Vector database |
| `redis` | 6379 | Cache + task queue |

---

## Make Targets

```bash
make up          # Start all infra containers
make up-gpu      # Start with GPU passthrough
make down        # Stop containers (keeps volumes)
make down-clean  # Stop and remove volumes
make logs        # Tail all service logs
make test        # Run full test suite
make lint        # Run ruff + mypy
make bench       # Run benchmark harness
make smoke       # Smoke-test all infra endpoints
```

---

## Environment Variables

See [.env.example](.env.example) for all required variables and documentation.

---

## Development Roadmap

See [ROADMAP.md](docs/ROADMAP.md) for the full 16-week implementation plan.

---

## Security

See [docs/threat-model.md](docs/threat-model.md) for the full security architecture.

Report vulnerabilities via GitHub private advisory.

---

## Ethics & Dual-Use

See [docs/ethics-and-dual-use.md](docs/ethics-and-dual-use.md). The synthetic media generation code in `ml/` exists **only** to produce detector training/evaluation data and is never exposed as a public-facing generation feature.

---

## License

[Apache 2.0](LICENSE)

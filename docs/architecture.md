# Chronoscope Architecture

This document describes the high-level architecture of the Chronoscope platform.

## System Context
Chronoscope is a local-first, multi-agent temporal forensics platform designed specifically for 8GB VRAM constrained environments (e.g., consumer laptops). It analyzes multimodal evidence (text, images, video) to construct a bi-temporal knowledge graph of factual claims and applies deepfake detection to media artifacts.

## Core Components
- **API Gateway (`services/api-gateway`)**: FastAPI REST interface. Handles JWT Authentication, Role-Based Access Control (RBAC), Case CRUD, and routes evidence to the ingestion service. Ensures chain-of-custody via a WORM (Write-Once-Read-Many) audit log enforced at the Postgres database trigger level.
- **Ingestion Service (`services/ingestion`)**: A highly sandboxed (no network egress, seccomp profile) service that parses incoming files. It bypasses file extensions, utilizing `python-magic` for true MIME typing, and extracts metadata/content hashes.
- **Model Server (`services/model-server`)**: A centralized GPU router. Since 8GB VRAM cannot hold multiple large LLMs simultaneously, this service implements an asynchronous lock that unloads and loads models (via Ollama or llama.cpp) dynamically based on agent requests. 
- **Graph Service (`services/graph-service`)**: Interfaces with Neo4j. It enforces a strict bi-temporal schema on all claims, recording when a claim was *asserted* to be true in the real world (`valid_from`/`valid_to`) versus when the system learned about it (`ingested_at`).
- **Vector Service (`services/vector-service`)**: Interfaces with Qdrant. Computes CLIP ViT-B/32 embeddings via ONNX Runtime for images and text, facilitating semantic correlation across evidence items.
- **Agent Orchestrator (`services/agent-orchestrator`)**: The "brain" of the platform. Uses LangGraph to define a rigid, deterministic Directed Acyclic Graph (DAG) for agents (Claim Extraction → OSINT Correlation → Media Forensics → Escalation → Report Synthesis).
- **Frontend (`services/frontend`)**: A React/Vite SPA using TailwindCSS. Features a Cytoscape.js temporal graph explorer with a time-slider, enabling analysts to view the state of the knowledge graph *as of* any specific date.

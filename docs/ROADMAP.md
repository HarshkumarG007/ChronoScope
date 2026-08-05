# Development Roadmap

This document outlines the 16-week implementation plan for the Chronoscope platform, broken down into 5 major milestones. 
*(Note: As of v1.0.0, all milestones have been fully implemented).*

## Milestone 1: Core Scaffolding & Sandboxed Ingestion (Weeks 1-3)
**Goal:** Establish the foundational microservices, API gateway with RBAC, and secure ingestion sandbox.
- [x] Docker Compose multi-service architecture
- [x] API Gateway (FastAPI) with JWT authentication
- [x] Postgres WORM audit log triggers
- [x] Ingestion Service (file hashing, metadata extraction)
- [x] Seccomp profile and network isolation for ingestion container

## Milestone 2: Model Serving Core (Weeks 4-6)
**Goal:** Implement the VRAM-aware inference layer for a strict 8GB budget constraint.
- [x] Model Server with async VRAM locking (Ollama/llama.cpp)
- [x] Vector Service (Qdrant + ONNX CLIP ViT-B/32)
- [x] Audio extraction (faster-whisper)
- [x] Deepfake detector inference pipeline (ONNX)
- [x] Benchmark harness (`nvidia-smi` polling)

## Milestone 3: Knowledge Graph & Agents (Weeks 7-10)
**Goal:** Build the bi-temporal database and the deterministic multi-agent state machine.
- [x] Neo4j graph schema with temporal constraints (`valid_from`, `ingested_at`)
- [x] LangGraph orchestration supervisor (deterministic routing)
- [x] Claim Extraction agent
- [x] OSINT Correlation agent
- [x] Media Forensics agent
- [x] Critic Escalation and Report Synthesis agents

## Milestone 4: Frontend & Temporal UX (Weeks 11-14)
**Goal:** Develop the interactive React UI for analysts to explore the knowledge graph.
- [x] Dashboard and File DropZone (WebSocket streaming)
- [x] Cytoscape.js temporal graph explorer
- [x] Decision Trace / Explainability view
- [x] Report viewing and Citations
- [x] Audit Log viewer

## Milestone 5: Hardening, Evaluation, Release (Weeks 15-16)
**Goal:** Secure the agent pipeline from adversarial attacks and establish long-term observability.
- [x] Prompt-injection filter agent with Quarantine routing
- [x] Supply-chain security scanning (Grype/Syft) in CI
- [x] Evaluation suite and Prometheus/Grafana drift dashboard
- [x] Benchmark regression gating in CI
- [x] Finalize documentation, scripts, and v1.0.0 release tag

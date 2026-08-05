# Changelog

All notable changes to the Chronoscope project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-08-05

### Added
- **API Gateway**: Full FastAPI service with JWT RBAC (viewer, analyst, case_admin) and Case CRUD.
- **Audit Log**: Immutable WORM (Write-Once-Read-Many) audit logging backed by PostgreSQL triggers.
- **Ingestion Service**: Sandboxed file processing with format-agnostic metadata extraction (python-magic, exifread) and dedup hashing.
- **Model Server**: VRAM-aware inference router for Ollama LLMs and ONNX computer vision models ensuring <8GB VRAM footprint.
- **Vector Service**: Qdrant-backed CLIP embedding microservice for semantic search.
- **Knowledge Graph**: Neo4j bi-temporal graph service enforcing temporal constraints on claims (`valid_from`, `valid_to`).
- **Agent Orchestrator**: LangGraph deterministic state machine orchestrating 5 agents (Claim Extraction, OSINT Correlation, Media Forensics, Critic Escalation, Report Synthesis).
- **Security Hardening**: Prompt-injection regex+LLM filter with automatic quarantine flow.
- **Observability**: Prometheus pushgateway integration with Grafana dashboards for performance drift and model evaluation tracking.
- **Frontend**: React/Vite dashboard featuring Cytoscape.js temporal graph exploration and side-by-side explainability views.
- **CI/CD**: GitHub Actions workflows for testing, supply-chain scanning (grype/syft), and benchmark regression gating.

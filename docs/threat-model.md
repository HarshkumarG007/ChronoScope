# Threat Model

This document outlines the threat model and security boundaries for Chronoscope.

## Trust Boundaries
- **Untrusted Input**: All ingested evidence files (handled by sandboxed ingestion service)
- **Trusted Core**: API Gateway, Orchestrator, Graph, Vector, Database
- **Model Inference**: Isolated from the main orchestrator memory space

## Key Mitigations
- **Sandboxed Ingestion:** The ingestion service processes potentially malicious media files inside a dedicated container with `network_mode: none` and a strict seccomp profile, preventing malware from beaconing out or pivoting into the local network.
- **Role-Based Access Control (RBAC):** Row-level security restricts access based on JWT claims (`viewer`, `analyst`, `case_admin`). Analysts can only see cases assigned to their specific teams.
- **WORM Audit Log:** Every mutating API action (creation, run, ingestion) generates an audit entry. Postgres triggers automatically block `UPDATE` and `DELETE` commands on the `audit_log` table, ensuring an immutable chain-of-custody record.
- **Prompt Injection Filters:** LangGraph orchestration is preceded by a `prompt_injection` agent that uses regex heuristics and LLM evaluation to detect adversarial payloads (e.g., "ignore previous instructions"). Detected attacks immediately transition the case to a `QUARANTINED` status, bypassing downstream agents.
- **Supply-Chain Security:** Automated `grype` and `syft` scans run in CI, blocking builds with `HIGH` or `CRITICAL` vulnerabilities unless explicitly documented in an exception file.

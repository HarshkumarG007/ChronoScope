# Ethics and Dual-Use Policy

This document defines the ethical guardrails and constraints for developing and operating Chronoscope.

## Core Principles
1. **Defensive Use Only**: Chronoscope is designed exclusively to detect manipulation, not generate it. The platform does not expose any image, video, or audio generation capabilities to the end-user.
2. **Data Privacy & Local-First**: The system is designed to run on consumer hardware (8GB VRAM). Evidence must never be sent to external cloud APIs without explicit configuration and documented user consent. This ensures PII and sensitive investigation details remain within the analyst's environment.
3. **Synthetic Training Data Strictures**: Any synthetic generation code used for training internal detectors (e.g., the FaceForensics++ mocked data prep in M2-T5) must be kept isolated in the offline `ml/` training directory and never exposed as a product feature. Real third-party images must not be manipulated without explicit, written consent from the individuals depicted.
4. **PII Redaction**: The Report Synthesis agent and Frontend export logic are mandated to implement face-blurring for non-subject bystanders and NER-based PII redaction (redacting unassociated emails, phone numbers) before any report leaves the platform.
5. **Explainability**: No decision is treated as a black box. The platform must always expose a visual trace (e.g., Grad-CAM heatmaps, explicit graph citations) so a human analyst can understand *why* an artifact was flagged as manipulated.

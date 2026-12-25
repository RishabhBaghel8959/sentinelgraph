# Security, privacy, and model governance

## Current controls
- Optional API-key check on model/scoring endpoints (X-API-Key).
- Strict Pydantic request models, field bounds, and configurable batch-size cap.
- Explicit CORS allowlist with credentials disabled.
- Non-root container, read-only Compose filesystem, dropped Linux capabilities, and no-new-privileges.
- Secrets, model artifacts, and raw data excluded from Git by default.
- CI dependency audit and Bandit static analysis; GitLab scanner templates are included for SAST, secret detection, dependency scanning, and container scanning.

## Required before handling real financial data
Use an identity provider or short-lived workload credentials rather than a shared long-lived key; terminate TLS at a trusted ingress; add per-principal rate limits; store secrets in a managed secret store; encrypt data in transit and at rest; define retention/deletion policies; redact logs; threat-model graph re-identification; run SAST/DAST, dependency, and container scanning; sign images; attest build inputs; and perform penetration testing.

Fraud predictions can affect access to financial services. Keep a human review process, provide appeal/escalation paths, monitor disparate impact and calibration, document threshold rationale, and comply with applicable law and institutional policy. Do not use a score as an unreviewed automatic denial decision.

## Artifact trust
Joblib artifacts use Python pickle serialization. Only load model files produced by a trusted SentinelGraph training pipeline and distributed through a controlled artifact channel. Treat the graph-state portion of the model artifact as sensitive because it contains pseudonymous account identifiers and activity summaries.

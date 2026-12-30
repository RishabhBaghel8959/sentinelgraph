# Security, privacy, and model governance

## Current controls
- JWT access tokens signed with a configured HS256 secret; short-lived by default.
- Argon2id password hashing; plaintext passwords are never stored.
- SQL-backed users, account activation status, and role lookup on every protected request.
- Server-side role-based access control for model inspection, transaction scoring, and user administration.
- Public registration is restricted to the viewer role; the first administrator is bootstrapped through an interactive CLI command.
- The API prevents removal of the last active administrator and prevents self-deactivation.
- Strict Pydantic request models, field bounds, and configurable batch-size cap.
- Explicit CORS allowlist with credentials disabled and Authorization header support.
- Non-root container, read-only Compose filesystem, dropped Linux capabilities, and no-new-privileges.
- Secrets, model artifacts, raw data, and local SQL database files excluded from Git by default.
- CI dependency audit and Bandit static analysis; GitLab scanner templates are included for SAST, secret detection, dependency scanning, and container scanning.

## Authentication configuration

Set a unique `SENTINELGRAPH_JWT_SECRET_KEY` of at least 32 characters. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Never use the example placeholder as an operational secret. The access-token lifetime is controlled by `SENTINELGRAPH_JWT_ACCESS_TOKEN_MINUTES` and defaults to 30 minutes.

The local SQLite database defaults to `data/sentinelgraph.db`. Keep it private and backed up. For multi-instance production, use a managed SQL database rather than SQLite. The initial schema is created at startup; production schema evolution must use versioned migrations.

Public registration always creates viewers. An administrator must promote a user before they can score transactions. Public registration needs rate limiting, abuse protection, and a verification workflow before internet exposure.

## Required before handling real financial data
Use an identity provider or short-lived workload credentials where appropriate; terminate TLS at a trusted ingress; add per-principal rate limits; store secrets in a managed secret store; encrypt data in transit and at rest; define retention/deletion policies; redact logs; threat-model graph re-identification; run SAST/DAST, dependency, and container scanning; sign images; attest build inputs; and perform penetration testing.

This initial JWT implementation has access tokens only—no refresh or token-revocation store. Disabling a user takes effect immediately because protected requests re-check the SQL account, but an otherwise-active token remains usable until expiration after the browser signs out. Keep token lifetimes short and use an identity provider/session service for deployments requiring centralized revocation or SSO.

Fraud predictions can affect access to financial services. Keep a human review process, provide appeal/escalation paths, monitor disparate impact and calibration, document threshold rationale, and comply with applicable law and institutional policy. Do not use a score as an unreviewed automatic denial decision.

## Artifact trust
Joblib artifacts use Python pickle serialization. Only load model files produced by a trusted SentinelGraph training pipeline and distributed through a controlled artifact channel. Treat the graph-state portion of the model artifact as sensitive because it contains pseudonymous account identifiers and activity summaries.

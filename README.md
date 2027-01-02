# SentinelGraph

**Temporal Graph Intelligence for Financial Fraud Detection** — an inspectable transaction-risk platform combining tabular machine learning with account-network activity signals.

> **Release:** foundational v0.1.0. This is an engineering/research project, not a certified financial-crime product. Do not use it to block real financial transactions without independent validation, governance, privacy review, and human oversight.

## Capabilities
- Validates and normalizes labeled transaction CSVs.
- Builds a directed account-to-account graph and derives causal activity features.
- Trains an imbalanced-classification baseline with chronological holdout evaluation.
- Monitors online feature distributions against training references using a bounded Population Stability Index (PSI) window.
- Routes predictions to manual review while drift monitoring is warming up, unavailable, or detects drift.
- Reports precision, recall, F1, ROC-AUC, average precision, and confusion matrix.
- Serves health, model status, single-score, and batch-score API endpoints.
- Stores user accounts in SQL with Argon2 password hashes and short-lived JWT access tokens.
- Enforces viewer, analyst, and admin roles server-side for model access, transaction scoring, and user management.
- Returns risk scores, review bands, and observable feature signals.
- Persists transaction inputs, risk assessments, and structured audit events in SQL.
- Provides paginated transaction history, transaction detail, persistent summary, and admin-only audit APIs.
- Provides a fraud investigation workflow with case assignment, analyst notes, resolution outcomes, and audited case activity.
- Includes a React operator dashboard for transaction scoring, persistent history, audit review, model metrics, and PSI drift monitoring.
- Includes containerized development and CI/CD definitions for GitHub and GitLab.

## Architecture
```mermaid
flowchart LR
  A[CSV or event] --> B[Validation]
  B --> C[Temporal graph features]
  B --> D[Transaction features]
  C --> E[Feature assembly]
  D --> E
  E --> F[Model training]
  F --> G[Model and drift reference]
  G --> H[FastAPI scoring]
  H --> I[Rolling PSI monitor]
  I --> J{Drift assessed?}
  J -->|Stable| K[Model decision]
  J -->|Warming or drift| L[Manual review]
```

## Repository structure
```text
frontend/       React, Vite, Tailwind CSS operator dashboard
app/sentinelgraph/
  api/          FastAPI routes and schemas
  core/         Settings and structured logging
  data/         Data contract and validation
  graph/        Directed entity graph
  features/     Causal graph/tabular features
  models/       Training, drift monitoring, inference
  cli.py        Training CLI
tests/          Unit, model, and API tests
scripts/        Synthetic data generator
docs/           Architecture, data, security, operations, drift monitoring, transaction history, case management
.github/        GitHub Actions and Dependabot
.gitlab-ci.yml  GitLab CI/CD with security templates
Dockerfile      Non-root API image
compose.yaml    Hardened local container setup
```

## Quick start
Requires Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
python -m pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
# Generate a secret, then paste it into .env as SENTINELGRAPH_JWT_SECRET_KEY
python -c "import secrets; print(secrets.token_urlsafe(48))"
python scripts/generate_synthetic_data.py --rows 1200
sentinelgraph train --input data/sample_transactions.csv --output artifacts/model.joblib
uvicorn sentinelgraph.api.main:app --host 0.0.0.0 --port 8000
```

OpenAPI: `http://localhost:8000/docs`. Health endpoints: `/health/live` and `/health/ready`. Create the first admin in a second terminal with `sentinelgraph create-admin --email admin@example.com --name "SentinelGraph Admin"`, then sign in to the dashboard. Model metadata: `/api/v1/model`.

Without a trained model artifact, scoring returns HTTP 503 explicitly; it never fabricates a score. Set `SENTINELGRAPH_MODEL_PATH` to the trained online artifact. Configure `SENTINELGRAPH_JWT_SECRET_KEY` and `SENTINELGRAPH_DATABASE_URL` to enable account authentication and SQL storage. See [authentication and RBAC](docs/AUTHENTICATION_AND_RBAC.md) for setup.

## Operator dashboard

A React + Vite + Tailwind CSS dashboard is available in `frontend/`. Start the FastAPI backend first, then in a second terminal run:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open `http://localhost:3000`. The Vite development server proxies `/api` and `/health` to `http://127.0.0.1:8000` by default. Set `SENTINELGRAPH_API_URL` in `frontend/.env` to use another backend. Sign in with a registered account; dashboard permissions follow the user's server-verified role.

The dashboard reads scored transactions and summary counts from SQL-backed API endpoints. Recent history survives browser refreshes; admins can also inspect structured audit events. See [frontend setup and data boundaries](frontend/README.md).

## Fraud investigation workflow

Analysts can create investigation cases from saved risk assessments, claim unassigned work, add append-only comments/findings/evidence references, and resolve cases with an explicit outcome. Administrators can assign or reassign cases, inspect the shared queue, and reopen resolved cases. Every case action creates an audit event. See [case management workflow](docs/CASE_MANAGEMENT.md) for roles, status transitions, and API routes.

## Transaction history and audit trail

Scored transactions, model assessments, and structured user/system actions are stored in SQL. Analysts and admins can browse transaction history; only admins can inspect audit events. Run `alembic upgrade head` after updating to apply the versioned schema. See [transaction history and audit documentation](docs/TRANSACTION_HISTORY_AND_AUDIT.md).

## Authentication and RBAC

SentinelGraph uses Argon2id password hashes, a SQL `users` table, and short-lived JWT access tokens. New self-registered users receive the `viewer` role. Analysts and admins can score transactions; only admins can manage users. Roles are checked against the database on each protected request.

Generate a unique signing key and set it in the root `.env` file:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Use that output for `SENTINELGRAPH_JWT_SECRET_KEY`. Then start the API and create the first administrator with a hidden interactive password prompt:

```powershell
sentinelgraph create-admin --email admin@example.com --name "SentinelGraph Admin"
```

Register users through the dashboard or `POST /api/v1/auth/register`; an administrator can promote selected users to `analyst`. The local default database is `data/sentinelgraph.db`. See [authentication and RBAC setup](docs/AUTHENTICATION_AND_RBAC.md) and [security policy](docs/SECURITY.md) for configuration and deployment limits.

## Drift-aware online scoring

The online model stores reference distributions for its training features. The API maintains a bounded rolling window and returns `drift_alert`, `drift_status`, `drifted_features`, and `review_reason` with every score. During the initial monitoring warm-up, if drift is detected, or when an older artifact has no drift reference, the decision is routed to manual review. `drift_alert=false` means only that no monitored feature crossed the PSI threshold; it is not a guarantee of prediction accuracy.

Defaults can be changed with `SENTINELGRAPH_DRIFT_THRESHOLD=0.25`, `SENTINELGRAPH_DRIFT_WINDOW_SIZE=500`, and `SENTINELGRAPH_DRIFT_MIN_SAMPLES=100`. See [drift monitoring](docs/DRIFT_MONITORING.md) for details and limitations. Retrain the online model after updating the code so its artifact includes a training reference.

## GitLab features
The `.gitlab-ci.yml` pipeline includes validation, container packaging, tests/coverage, static security checks, and GitLab's SAST, secret-detection, SBOM-based dependency-scanning v2, and container-scanning templates. It publishes JUnit and Cobertura coverage artifacts and uses the GitLab Container Registry for commit-tagged images. Merge-request and issue templates are under `.gitlab/`. Scanner availability and security-report presentation depend on GitLab version, runner configuration, and subscription tier. The Docker build job requires a runner configured for Docker-in-Docker.

GitHub Actions mirrors lint, type checks, tests, dependency/static security checks, and container build validation.

## Production boundary
The graph state and drift window currently live in process memory. This is suitable for local demonstration and single-process experimentation, not horizontally scalable or durable operation. Both reset when the API process restarts, and each worker maintains independent state. Before production traffic, externalize point-in-time graph and monitoring state, add authentication/authorization, rate limiting, managed secrets, database retention/backups, telemetry, load testing, model governance, and independent privacy/security review. PSI is a screening alert, not proof of model accuracy or a mechanism that repairs concept drift. See [architecture](docs/ARCHITECTURE.md), [security](docs/SECURITY.md), [operations](docs/OPERATIONS.md), [drift monitoring](docs/DRIFT_MONITORING.md), and [GitLab CI setup](docs/GITLAB_CI.md).

## License
MIT — see [LICENSE](LICENSE).

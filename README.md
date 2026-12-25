# SentinelGraph

**Temporal Graph Intelligence for Financial Fraud Detection** — an inspectable transaction-risk platform combining tabular machine learning with account-network activity signals.

> **Release:** foundational v0.1.0. This is an engineering/research project, not a certified financial-crime product. Do not use it to block real financial transactions without independent validation, governance, privacy review, and human oversight.

## Capabilities
- Validates and normalizes labeled transaction CSVs.
- Builds a directed account-to-account graph and derives causal activity features.
- Trains an imbalanced-classification baseline with chronological holdout evaluation.
- Reports precision, recall, F1, ROC-AUC, average precision, and confusion matrix.
- Serves health, model status, single-score, and batch-score API endpoints.
- Returns risk scores, review bands, and observable feature signals.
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
  F --> G[Evaluation and artifact]
  G --> H[FastAPI scoring]
  H --> I[Analyst review]
```

## Repository structure
```text
app/sentinelgraph/
  api/          FastAPI routes and schemas
  core/         Settings and structured logging
  data/         Data contract and validation
  graph/        Directed entity graph
  features/     Causal graph/tabular features
  models/       Training, evaluation, inference
  cli.py        Training CLI
tests/          Unit, model, and API tests
scripts/        Synthetic data generator
docs/           Architecture, data, security, operations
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
python scripts/generate_synthetic_data.py --rows 1200
sentinelgraph train --input data/sample_transactions.csv --output artifacts/model.joblib
uvicorn sentinelgraph.api.main:app --host 0.0.0.0 --port 8000
```

Explore OpenAPI at `http://localhost:8000/docs`. Health endpoints: `/health/live` and `/health/ready`. Model metadata: `/api/v1/model`.

Without a trained model artifact, scoring returns HTTP 503 explicitly; it never fabricates a score. Set `SENTINELGRAPH_MODEL_PATH` to the trained artifact. Configure `SENTINELGRAPH_API_KEY` to require `X-API-Key` on scoring/model routes.

## GitLab features
The `.gitlab-ci.yml` pipeline includes validation, container packaging, tests/coverage, static security checks, and GitLab's SAST, secret-detection, SBOM-based dependency-scanning v2, and container-scanning templates. It publishes JUnit and Cobertura coverage artifacts and uses the GitLab Container Registry for commit-tagged images. Merge-request and issue templates are under `.gitlab/`. Scanner availability and security-report presentation depend on GitLab version, runner configuration, and subscription tier. The Docker build job requires a runner configured for Docker-in-Docker.

GitHub Actions mirrors lint, type checks, tests, dependency/static security checks, and container build validation.

## Production boundary
This first release intentionally keeps online graph activity in process memory. That is adequate for local demonstration and single-process experimentation, but not horizontally scalable or durable. Before production traffic, externalize point-in-time graph state, add authentication/authorization, rate limiting, managed secrets, durable audit logging, telemetry, load testing, model governance, and independent privacy/security review. See [architecture](docs/ARCHITECTURE.md), [security](docs/SECURITY.md), [operations](docs/OPERATIONS.md), and [GitLab CI setup](docs/GITLAB_CI.md).

## License
MIT — see [LICENSE](LICENSE).

# SentinelGraph

**Temporal Graph Intelligence for Financial Fraud Detection** — an inspectable transaction-risk platform combining tabular machine learning with account-network activity signals.

> **Release:** foundational v0.1.0. This is an engineering/research project, not a certified financial-crime product. Do not use it to block real financial transactions without independent validation, governance, privacy review, and human oversight.

## Capabilities
- Validates and normalizes labeled transaction CSVs.
- Builds a directed account-to-account graph and derives causal activity features.
- Trains an imbalanced-classification baseline with chronological holdout evaluation.
- Monitors online feature distributions against training references using a bounded Population Stability Index (PSI) window.
- Routes predictions to manual review while drift monitoring is warming up, unavailable, or detects drift.
- Includes a separate offline Elliptic++ Bitcoin transaction benchmark with time-step-based evaluation.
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
  F --> G[Model and drift reference]
  G --> H[FastAPI scoring]
  H --> I[Rolling PSI monitor]
  I --> J{Drift assessed?}
  J -->|Stable| K[Model decision]
  J -->|Warming or drift| L[Manual review]
```

## Repository structure
```text
app/sentinelgraph/
  api/          FastAPI routes and schemas
  core/         Settings and structured logging
  data/         Data contracts and dataset loaders
  graph/        Directed entity graph
  features/     Causal graph/tabular features
  models/       Training, drift monitoring, inference
  cli.py        Training CLI
tests/          Unit, model, and API tests
scripts/        Synthetic data generator
docs/           Architecture, data, security, operations, drift monitoring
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

Without a trained model artifact, scoring returns HTTP 503 explicitly; it never fabricates a score. Set `SENTINELGRAPH_MODEL_PATH` to the trained online artifact. Configure `SENTINELGRAPH_API_KEY` to require `X-API-Key` on scoring/model routes.

## Drift-aware online scoring

The online model stores reference distributions for its training features. The API maintains a bounded rolling window and returns `prediction_reliable`, `drift_status`, `drifted_features`, and `review_reason` with every score. During the initial monitoring warm-up, if drift is detected, or when an older artifact has no drift reference, the decision is routed to manual review instead of being presented as an unqualified model decision.

Defaults can be changed with `SENTINELGRAPH_DRIFT_THRESHOLD=0.25`, `SENTINELGRAPH_DRIFT_WINDOW_SIZE=500`, and `SENTINELGRAPH_DRIFT_MIN_SAMPLES=100`. See [drift monitoring](docs/DRIFT_MONITORING.md) for details and limitations. Retrain the online model after updating the code so its artifact includes a training reference.

## Elliptic++ real-data benchmark

SentinelGraph also provides a separate offline benchmark for the public Elliptic++ Bitcoin transaction dataset. Download `txs_features.csv`, `txs_classes.csv`, and `txs_edgelist.csv` from the [official dataset repository](https://github.com/git-disl/EllipticPlusPlus) and place them in `data/elliptic/`.

```powershell
sentinelgraph train-elliptic --data-dir data/elliptic --output artifacts/elliptic_model.joblib
```

The benchmark maps class 1 to illicit, class 2 to licit, and excludes class 3 (unknown) from supervised training and evaluation. By default, time steps 1-34 are used for training and 35-49 for testing. Imputation is fitted on the training partition only. See [the Elliptic++ benchmark guide](docs/ELLIPTIC_PLUS_PLUS.md) for data validation, evaluation details, limitations, and the required dataset citation.

**Important:** `elliptic_model.joblib` is an offline research artifact that expects Elliptic++'s engineered feature schema. It is not compatible with the existing `/api/v1/score` request schema and must not replace `artifacts/model.joblib` or be configured as `SENTINELGRAPH_MODEL_PATH`. The separate transaction edge list is checked for integrity but is not directly converted into extra model inputs. The supplied graph-derived features require point-in-time provenance review before deployment claims.

## GitLab features
The `.gitlab-ci.yml` pipeline includes validation, container packaging, tests/coverage, static security checks, and GitLab's SAST, secret-detection, SBOM-based dependency-scanning v2, and container-scanning templates. It publishes JUnit and Cobertura coverage artifacts and uses the GitLab Container Registry for commit-tagged images. Merge-request and issue templates are under `.gitlab/`. Scanner availability and security-report presentation depend on GitLab version, runner configuration, and subscription tier. The Docker build job requires a runner configured for Docker-in-Docker.

GitHub Actions mirrors lint, type checks, tests, dependency/static security checks, and container build validation.

## Production boundary
The graph state and drift window currently live in process memory. This is suitable for local demonstration and single-process experimentation, not horizontally scalable or durable operation. Both reset when the API process restarts, and each worker maintains independent state. Before production traffic, externalize point-in-time graph and monitoring state, add authentication/authorization, rate limiting, managed secrets, durable audit logging, telemetry, load testing, model governance, and independent privacy/security review. PSI is a screening alert, not proof of model accuracy or a mechanism that repairs concept drift. See [architecture](docs/ARCHITECTURE.md), [security](docs/SECURITY.md), [operations](docs/OPERATIONS.md), [drift monitoring](docs/DRIFT_MONITORING.md), and [GitLab CI setup](docs/GITLAB_CI.md).

## License
MIT — see [LICENSE](LICENSE).

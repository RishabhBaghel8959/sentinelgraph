# Architecture and design

## Components
- **Data contract:** `data.schema` validates identifiers, UTC timestamps, non-negative amounts, unique transaction IDs, and binary labels for training.
- **Graph layer:** NetworkX builds a directed account graph for offline inspection. The model feature path computes causal per-transaction activity counts.
- **Feature layer:** amount and time features are combined with prior sender/receiver activity. Rows are processed chronologically and output order is restored.
- **Training layer:** chronological holdout, scikit-learn preprocessing/classifier pipeline, imbalanced-class weighting, evaluation, and serialized artifact.
- **Inference layer:** loads a trusted artifact, maintains process-local graph activity state, and returns scored results with transparent signal fields.
- **API layer:** FastAPI validation, bounded batch requests, optional API-key guard, health endpoints, and OpenAPI docs.

## Data flow
```mermaid
flowchart TD
  A[CSV or API event] --> B[Schema validation]
  B --> C[Chronological ordering]
  C --> D[Point-in-sequence features]
  D --> E[Imputation and classifier]
  E --> F[Risk probability]
  F --> G[Risk band and observable signals]
  G --> H[Analyst review]
  I[Training history state] --> D
```

## Temporal leakage controls
Feature values for a transaction use only events that precede it in timestamp order. Training uses a chronological split. Holdout feature construction is seeded using the training split's aggregate history only. The model artifact contains a pseudonymous account activity snapshot to seed first inference.

## Scaling boundary
The API's activity state is process-local and protected by a thread lock. It is **not** a distributed or durable online feature store. Multi-worker or horizontally scaled deployments must externalize point-in-time graph state (for example, a transactional feature store or stream processor), guarantee event ordering/idempotency, and test offline/online feature parity before production traffic.

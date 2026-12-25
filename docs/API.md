# API reference

Base path: `/api/v1`. OpenAPI UI is available at `/docs` when the server is running.

## Operations endpoints
- `GET /health/live` — process liveness.
- `GET /health/ready` — returns 503 until a model artifact is available.
- `GET /api/v1/model` — model availability, version, and holdout metrics.

## Scoring endpoints
- `POST /api/v1/score` — score one transaction.
- `POST /api/v1/score/batch` — score 1..`SENTINELGRAPH_MAX_BATCH_SIZE` transactions.

When `SENTINELGRAPH_API_KEY` is configured, include `X-API-Key` for all `/api/v1` endpoints.

### Single transaction request
```json
{
  "transaction_id": "tx-2026-001",
  "timestamp": "2026-12-26T10:15:00Z",
  "sender_id": "acct-pseudonym-01",
  "receiver_id": "acct-pseudonym-09",
  "amount": 2500.0
}
```

Timestamps must include a timezone offset. Events must be newer than the model training cutoff and newer than previously scored events within the same process. A stale/out-of-order request returns 409; a missing model returns 503; invalid payloads return 422; oversized batches return 413.

### Response semantics
`risk_score` is the model's raw positive-class score, not a calibrated probability. `risk_band` and `decision` are threshold-based triage hints. The response's `signals` are observable feature values, not a complete causal explanation.

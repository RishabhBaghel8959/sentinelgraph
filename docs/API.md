# API reference

Base path: `/api/v1`. OpenAPI UI is available at `/docs` when the server is running.

## Operations endpoints
- `GET /health/live` — public process liveness.
- `GET /health/ready` — returns 503 until a model artifact is available.
- `GET /api/v1/model` — requires any authenticated role; returns model availability, version, holdout metrics, and drift configuration.

## Authentication endpoints
- `POST /api/v1/auth/register` — public JSON registration; all new accounts are `viewer`.
- `POST /api/v1/auth/login` — public OAuth2 form login; send `username=<email>` and `password=<password>` as `application/x-www-form-urlencoded`.
- `GET /api/v1/auth/me` — authenticated user profile.
- `GET /api/v1/auth/users` — admin only.
- `PATCH /api/v1/auth/users/{user_id}/role` — admin only; change `role` to `viewer`, `analyst`, or `admin`.
- `PATCH /api/v1/auth/users/{user_id}/active` — admin only; change `is_active`.

Use `Authorization: Bearer <access_token>` on protected endpoints. Tokens expire after 30 minutes by default. See [authentication and RBAC setup](AUTHENTICATION_AND_RBAC.md) for first-admin bootstrapping and configuration.

## Role matrix

| Role | Read model status | Score transactions | Manage users |
|---|---:|---:|---:|
| viewer | Yes | No | No |
| analyst | Yes | Yes | No |
| admin | Yes | Yes | Yes |

## Scoring endpoints
- `POST /api/v1/score` — analyst or admin; score one transaction.
- `POST /api/v1/score/batch` — analyst or admin; score 1..`SENTINELGRAPH_MAX_BATCH_SIZE` transactions.

### Single transaction request
```json
{
  "transaction_id": "tx-2026-001",
  "timestamp": "2026-12-30T10:15:00Z",
  "sender_id": "acct-pseudonym-01",
  "receiver_id": "acct-pseudonym-09",
  "amount": 2500.0
}
```

Timestamps must include a timezone offset. Events must be newer than the model training cutoff and newer than previously scored events within the same process. A stale/out-of-order request returns 409; a missing model returns 503; invalid payloads return 422; oversized batches return 413; unauthenticated requests return 401; authenticated users without the required role receive 403.

### Response semantics
`risk_score` is the model's raw positive-class score, not a calibrated probability. `risk_band` and `decision` are threshold-based triage hints. The response's `signals` are observable feature values, not a complete causal explanation.

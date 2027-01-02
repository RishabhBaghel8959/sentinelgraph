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


## Persistent transaction and audit endpoints

Transaction history is stored in SQL after a successful scoring request. Transaction IDs are unique; a repeated ID returns HTTP 409 and does not overwrite the original record.

- `GET /api/v1/transactions/summary` — analyst/admin; persistent total, risk-band, review, and drift-alert counts.
- `GET /api/v1/transactions` — analyst/admin; paginated history. Optional filters: `transaction_id`, `risk_band`, `decision`, `from_date`, `to_date`, `skip`, and `limit`. Date filters must include a timezone offset.
- `GET /api/v1/transactions/{transaction_id}` — analyst/admin; stored transaction and assessment details, including the model signals.
- `GET /api/v1/audit-events` — admin only; paginated structured account and transaction actions. Optional filters: `action`, `actor_user_id`, `skip`, and `limit`.

Successful score writes, risk assessments, and `transaction.scored` audit events are committed together. Registration, successful login, role updates, and account activation changes also create audit events. Audit payloads intentionally omit passwords, bearer tokens, and request headers.


## Fraud investigation case management

All case endpoints require an authenticated `analyst` or `admin` role. Analysts can see cases assigned to themselves and unassigned cases; administrators can see and manage the entire queue.

- `POST /api/v1/cases` — create one case from a saved scored transaction. A transaction can have only one case.
- `GET /api/v1/cases` — paginated queue with optional `status`, `priority`, `transaction_id`, `assigned_to_me`, `skip`, and `limit` filters.
- `GET /api/v1/cases/summary` — queue counts for open, in-progress, resolved, high-priority, and unassigned cases.
- `GET /api/v1/cases/{case_id}` — case, append-only notes, and case activity timeline.
- `PATCH /api/v1/cases/{case_id}/assignment` — admin can assign/reassign to an active analyst/admin or unassign; analysts can claim only unassigned cases for themselves.
- `PATCH /api/v1/cases/{case_id}/status` — move `open` to `in_progress`, then `in_progress` to `resolved`. Resolution requires `confirmed_fraud`, `false_positive`, or `inconclusive`. Admins may reopen a resolved case by setting status to `in_progress`.
- `POST /api/v1/cases/{case_id}/notes` — append a `comment`, `finding`, or `evidence_reference` note (maximum 4,000 characters). Resolved cases are read-only.

Case creation example:

```json
{
  "transaction_id": "tx-2026-001",
  "title": "Review unusual counterparty activity",
  "description": "Investigate the linked account activity and transaction context.",
  "priority": "high"
}
```

New cases are assigned to the creating analyst/admin. Default priority follows the saved risk band. A duplicate case for the same transaction returns HTTP 409.

Analysts can modify notes/status only on cases assigned to them; they must claim an unassigned case first. The analyst queue shows their assigned and unassigned cases. Admins can reassign cases and reopen resolved cases. Notes are append-only and their content is excluded from audit-event details; the timeline records note type and author separately.

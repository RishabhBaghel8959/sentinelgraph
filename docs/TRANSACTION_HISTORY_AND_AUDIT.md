# Persistent transaction history and audit trail

PR #16 adds SQL-backed transaction history and structured audit events.

## Database tables

- `transaction_records`: one unique record per scored transaction ID, including event timestamp, pseudonymous sender/receiver IDs, amount, and submitting user.
- `risk_assessments`: persisted score, risk band, threshold, decision, model version, signals, PSI/drift result, and review reason.
- `audit_events`: structured account and transaction actions, actor ID, resource, safe event details, and timestamp.

The API rejects a transaction ID that has already been stored with HTTP 409. It does not silently overwrite earlier records. This first release stores one assessment per transaction ID.

## Endpoints and permissions

| Endpoint | Permission | Purpose |
|---|---|---|
| `GET /api/v1/transactions/summary` | analyst/admin | Persistent aggregate counts |
| `GET /api/v1/transactions` | analyst/admin | Paginated, filterable history |
| `GET /api/v1/transactions/{transaction_id}` | analyst/admin | Transaction and assessment details |
| `GET /api/v1/audit-events` | admin | Paginated audit trail |

History filters include `transaction_id`, `risk_band`, `decision`, `from_date`, and `to_date`. Pagination uses `skip` and `limit` (capped at 200).

The score endpoints now save each successful assessment and a corresponding `transaction.scored` event in the same SQL transaction. Account registration, successful login, role changes, and activation changes also write audit events. Passwords, JWTs, and raw request headers are never added to audit details.

## Schema migrations

Alembic is configured for the repository. The initial migration creates the new tables while preserving the existing `users` table and its data.

After updating the repository and installing dependencies, run:

```powershell
alembic upgrade head
```

Set `SENTINELGRAPH_DATABASE_URL` to the same database URL used by the API. The local default is `sqlite:///./data/sentinelgraph.db`. The application currently retains SQLAlchemy `create_all` as a backwards-compatible local bootstrap; Alembic is the versioned schema change mechanism going forward.

Before production, back up the database before every migration and test migration/rollback against a copy. The initial downgrade intentionally leaves the pre-existing `users` table intact.

## Data handling and limits

Transaction IDs and account IDs are stored as supplied by the caller. Use stable pseudonymous identifiers and do not send names, card numbers, bank account numbers, or other direct personal/financial identifiers in these fields. Define retention, deletion, encryption, backup, and access-control rules before production use.

The existing online graph state and rolling PSI window remain process-local. Persisting score records does not make graph state or drift-monitor state distributed across multiple API workers. A transaction is persisted only after inference succeeds. If database persistence fails after inference, the process-local predictor state may have advanced; reconcile such failures before retrying the same transaction ID.

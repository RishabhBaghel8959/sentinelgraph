# Fraud investigation case management

SentinelGraph's case workflow turns a saved risk assessment into a trackable human investigation. It is a review/decision-support workflow; it does not automatically block transactions or declare a transaction fraudulent.

## Case lifecycle

1. An analyst or administrator creates a case from a saved scored transaction.
2. The case is initially assigned to the creator and receives a default priority based on the transaction's saved risk band (high → high, medium → medium, low → low). The creator may provide a title, description, and explicit priority.
3. Analysts work on cases assigned to them. They can claim unassigned cases; they cannot take work assigned to another analyst.
4. The case moves from `open` to `in_progress`.
5. An assigned analyst or administrator resolves an in-progress case with one explicit outcome: `confirmed_fraud`, `false_positive`, or `inconclusive`.
6. An administrator can reopen a resolved case by moving it back to `in_progress`. Reopening clears the current resolution outcome and timestamp; the earlier state change remains in the audit timeline.

Only one case can be created for a transaction record. Attempting to create another returns HTTP 409.

## Roles and visibility

| Action | Analyst | Admin |
|---|---:|---:|
| Create a case from a scored transaction | Yes | Yes |
| View own assigned cases | Yes | Yes |
| View unassigned queue | Yes | Yes |
| View cases assigned to another analyst | No | Yes |
| Claim an unassigned case | Yes | Yes |
| Reassign to another user / unassign | No | Yes |
| Add notes to a case assigned to self | Yes | Yes |
| Change status on a case assigned to self | Yes | Yes |
| Resolve an in-progress case with outcome | Yes | Yes |
| Reopen a resolved case | No | Yes |
| Inspect case audit timeline | Yes, for visible cases | Yes |

Viewers cannot access case endpoints. The backend enforces these rules; dashboard visibility is not an authorization boundary.

## Notes and evidence references

Notes are append-only and have one of three types:

- `comment`: general investigation commentary.
- `finding`: an analyst's observation or finding.
- `evidence_reference`: a text reference to evidence stored elsewhere or a short evidence description.

Each note records its author and creation time. Notes cannot be edited or deleted through this API. Resolved cases are read-only. This release does not upload, scan, or store evidence files; do not put sensitive personal or account information in free-text notes.

The case activity timeline is built from structured `audit_events`. Note contents are never copied into audit-event details; the audit event records only that a note was added and its note type.

## Database tables

- `investigation_cases`: case number, linked transaction, title, description, priority, status, resolution, assignee, creator, and timestamps.
- `case_notes`: append-only note content, note type, author, and timestamp.
- Existing `audit_events`: case creation, assignment, status transitions, reopening, and note-addition events.

The transaction foreign key and unique constraint enforce one case per transaction. User foreign keys prevent deleting referenced users; the transaction foreign key prevents deleting a transaction with an investigation case.

## API endpoints

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/cases` | Create a case from a saved transaction |
| `GET /api/v1/cases` | Filter and paginate the analyst/admin queue |
| `GET /api/v1/cases/summary` | Count visible open, in-progress, resolved, high-priority, and unassigned cases |
| `GET /api/v1/cases/{case_id}` | Read a case, notes, and activity timeline |
| `PATCH /api/v1/cases/{case_id}/assignment` | Claim, assign, reassign, or unassign |
| `PATCH /api/v1/cases/{case_id}/status` | Progress, resolve, or administrator-reopen |
| `POST /api/v1/cases/{case_id}/notes` | Append a note |

All case endpoints require analyst or admin. Filters and pagination are described in [API reference](API.md).

## Migration and local setup

After pulling the change, install dependencies and apply the migration to the same database URL configured for FastAPI:

```powershell
python -m pip install -e ".[dev]"
alembic upgrade head
pytest
```

The new Alembic revision is `20270102_001`, following `20270101_001`. Back up a production database before applying migrations and test the migration on a copy first.

## Operational limitations

- The workflow is a prototype and has no SLA timers, escalation engine, email notifications, or concurrent editing lock.
- Evidence references are text only; file upload, malware scanning, object storage, and retention controls are not included.
- Assignment and case notes are auditable, but the database is not a tamper-evident or externally replicated audit ledger.
- Use pseudonymous transaction/account identifiers. Apply retention, access, encryption, backup, and legal review before loading real customer data.

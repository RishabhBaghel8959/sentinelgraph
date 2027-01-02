# SentinelGraph React dashboard

A browser-based operator dashboard for the SentinelGraph FastAPI service, with JWT sign-in, role-aware controls, persistent transaction history, and an administrator audit trail.

## Features

- Register a viewer account or sign in using email and password.
- Keeps the short-lived JWT in React memory only; reloading the page requires signing in again.
- Reads model availability, model holdout metrics, and drift configuration from `GET /api/v1/model`.
- Checks readiness through the public `GET /health/ready` endpoint.
- Scores transactions through `POST /api/v1/score` for analyst and admin roles.
- Displays risk scores, risk bands, decisions, PSI alert state, flagged features, and warm-up progress.
- Reads persistent SQL transaction history with transaction-ID search and risk-band filters.
- Displays transaction details and scoring signals.
- Shows persistent summary counts for total transactions, review decisions, risk bands, and drift alerts.
- Shows an administrator-only audit feed for account and transaction actions.
- Shows an administrator-only user-management panel for role changes and account activation.
- Provides an investigation case queue for analysts and administrators, including case creation from transaction history, assignment, claim, status transitions, resolution, append-only notes, evidence references, and a case activity timeline.
- Uses a Vite proxy in development so the default browser origin `http://localhost:3000` does not require a new CORS configuration.

## Roles

- `viewer`: can inspect model metadata; cannot score or browse transaction history.
- `analyst`: can inspect model metadata, score transactions, browse transaction history, view assigned/unassigned cases, claim cases, add notes, and progress/resolve assigned cases.
- `admin`: can do everything an analyst can, manage users, assign/reassign cases, inspect all cases and audit events, and reopen resolved cases.

New registrations always receive the `viewer` role. An administrator must promote a trusted user to analyst if they need to score transactions. The API enforces permissions independently of the UI.

## Requirements

- Node.js 20.19+ (or 22.12+)
- The SentinelGraph FastAPI service running on port 8000 with a trained online model artifact.
- A configured JWT signing secret and initialized SQL database.

## Run locally

From the repository root:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open `http://localhost:3000`. By default, Vite proxies `/api` and `/health` to `http://127.0.0.1:8000`. To point at another backend, edit `SENTINELGRAPH_API_URL` in `frontend/.env` and restart Vite.

## Sign-in

First configure `SENTINELGRAPH_JWT_SECRET_KEY` in the root `.env` file, start the API, and bootstrap an administrator with:

```powershell
sentinelgraph create-admin --email admin@example.com --name "SentinelGraph Admin"
```

The password is requested interactively. Sign in as this administrator, then register users and promote the accounts that need analyst access.

## Persistent transaction history

Successful scoring requests are saved to SQL. The history page loads from `GET /api/v1/transactions`, supports transaction-ID and risk-band filters, and retrieves individual details from `GET /api/v1/transactions/{transaction_id}`. The dashboard summary comes from `GET /api/v1/transactions/summary`. The records remain after browser refresh and sign-in.

Admins also see the audit feed from `GET /api/v1/audit-events`. Analysts can browse transaction history but cannot read audit events. The API rejects duplicate transaction IDs with HTTP 409 rather than overwriting an existing record.

## Investigation cases

Create a case from a scored transaction in the transaction history table. The case queue supports status and priority filters. Analysts see their own assignments and the unassigned queue; administrators see all cases and can reassign active analysts/admins. Analysts must claim unassigned cases before changing status or adding notes.

Case workflow: `open` → `in_progress` → `resolved`. Resolution must have an outcome (`confirmed_fraud`, `false_positive`, or `inconclusive`). Only administrators can reopen resolved cases. Notes are append-only; note types include comment, finding, and evidence reference. Evidence references are text references only—this release does not upload or store files.

## Data boundaries

- Model metrics come from the backend's saved holdout evaluation, not live production outcomes.
- User identity, active status, and role are stored in SQL and checked by the backend on each protected request.
- Sender and receiver IDs are persisted as supplied. Use pseudonymous identifiers; do not submit names, card numbers, account numbers, or other direct identifiers.
- The PSI monitor begins in `warming_up` and only assesses a window after its configured minimum sample count. A `drift_alert=false` value is not a guarantee of prediction accuracy.

## Production boundary

Use HTTPS, a managed SQL database, managed JWT secrets, rate limiting on registration/login, audit logging, database backups, retention controls, and versioned schema migrations before internet exposure. The dashboard never stores the JWT in localStorage, but browser-held access tokens remain accessible to same-origin JavaScript while the page is open.

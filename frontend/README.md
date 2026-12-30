# SentinelGraph React dashboard

A browser-based operator dashboard for the SentinelGraph FastAPI service, with JWT sign-in and role-aware controls.

## Features

- Register a viewer account or sign in using email and password.
- Keeps the short-lived JWT in React memory only; reloading the page requires signing in again.
- Reads model availability, model holdout metrics, and drift configuration from `GET /api/v1/model`.
- Checks readiness through the public `GET /health/ready` endpoint.
- Scores transactions through `POST /api/v1/score` for analyst and admin roles.
- Displays risk scores, risk bands, decisions, PSI alert state, flagged features, and warm-up progress.
- Shows recent scoring activity and risk distribution from the current browser session only.
- Shows an administrator-only user-management panel for role changes and account activation.
- Uses a Vite proxy in development so the default browser origin `http://localhost:3000` does not require a new CORS configuration.

## Roles

- `viewer`: can inspect model metadata; cannot score transactions.
- `analyst`: can inspect model metadata and score transactions.
- `admin`: can do everything an analyst can and manage user roles/accounts.

New registrations always receive the `viewer` role. An administrator must promote a trusted user to analyst if they need to score transactions. The API enforces this independently of the UI.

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

## Data boundaries

- Model metrics come from the backend's saved holdout evaluation, not live production outcomes.
- Recent transaction rows, counts, and risk distribution are based only on successful scores made in the currently open browser session.
- Refreshing the page clears this browser-session feed and the in-memory access token.
- User identity, active status, and role are stored in SQL and checked by the backend on each protected request.

The PSI monitor begins in `warming_up` and only assesses a window after its configured minimum sample count. A `drift_alert=false` value is not a guarantee of prediction accuracy.

## Production boundary

Use HTTPS, a managed SQL database, managed JWT secrets, rate limiting on registration/login, audit logging for admin operations, and a backend session/token strategy with centralized revocation if required. Do not expose database credentials or signing secrets in the browser. The dashboard never stores the JWT in localStorage, but any browser-held access token remains accessible to same-origin JavaScript while the page is open.

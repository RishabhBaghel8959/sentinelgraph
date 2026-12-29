# SentinelGraph React dashboard

A browser-based operator dashboard for the existing SentinelGraph FastAPI service.

## Features

- Reads model availability, model holdout metrics, and drift configuration from `GET /api/v1/model`.
- Checks readiness through `GET /health/ready`.
- Scores transactions through `POST /api/v1/score`.
- Displays risk scores, risk bands, decisions, PSI alert state, flagged features, and warm-up progress.
- Shows a recent scoring feed and risk distribution for the current browser session only.
- Accepts an API key when `SENTINELGRAPH_API_KEY` is configured on the backend.
- Uses a Vite proxy in development so the default browser origin `http://localhost:3000` does not require a new CORS configuration.

## Requirements

- Node.js 20.19+ (or 22.12+)
- The SentinelGraph FastAPI service running on port 8000 with a trained online model artifact.

## Run locally

From the repository root:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open `http://localhost:3000`.

By default, Vite proxies `/api` and `/health` to `http://127.0.0.1:8000`. To point at another backend, edit `SENTINELGRAPH_API_URL` in `frontend/.env` and restart Vite.

Alternatively, set `VITE_API_BASE_URL` to an absolute API origin. In that case, configure the backend's `SENTINELGRAPH_CORS_ORIGINS` to include the dashboard's exact origin.

## API key

If the backend has `SENTINELGRAPH_API_KEY` configured, open **Connection** in the dashboard and enter the key. It is held only in React memory for the current page session; it is not written to local storage.

## Data boundaries

The backend currently exposes model metadata and transaction scoring, but it does not expose a durable transaction-history endpoint. Therefore:

- Model metrics come from the backend's saved holdout evaluation.
- Recent transaction rows, counts, and risk distribution are based only on successful scores made in the currently open browser session.
- Refreshing the page clears this browser-session feed.
- The drift panel displays the last returned scoring assessment. Before the first score it shows that monitoring has not started.

The PSI monitor begins in `warming_up` and only assesses a window after its configured minimum sample count. A `drift_alert=false` value is not a guarantee of prediction accuracy.

## Production boundary

This is a local operator dashboard for a research prototype. Do not expose the API key in a public browser deployment. A public deployment should use an authenticated backend-for-frontend, managed secrets, TLS, access controls, and server-side audit storage. The current in-process graph/drift state is not shared across multiple API workers.

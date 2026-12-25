# Operations guide

## Local run
1. Install dependencies: `python -m pip install -e ".[dev]"`.
2. Copy the configuration template: `cp .env.example .env`.
3. Generate the default synthetic demo data:
   `python scripts/generate_synthetic_data.py --rows 1200`
   Alternatively, place a validated, permitted training dataset at
   `data/sample_transactions.csv`.
4. Train the model: `make train`. This writes
   `artifacts/model.joblib` from `data/sample_transactions.csv`.
5. Start the API: `make api`.
6. Verify `GET /health/live`, `GET /health/ready`, and `GET /api/v1/model`.

## Container run
1. Run the local setup and training steps above. The compose service requires
   both `.env` and `artifacts/model.joblib`.
2. Start the read-only, mounted-artifact container:
   `docker compose up --build`.

The compose file reads settings from `.env` and overrides
`SENTINELGRAPH_MODEL_PATH` with `/app/artifacts/model.joblib`; do not remove
the `./artifacts:/app/artifacts:ro` mount or the service will start without
the trained model. The API is published on `http://localhost:8000`.

## Deploy checklist
- [ ] Use immutable image digests and managed secret injection.
- [ ] Configure TLS, ingress authentication, rate limits, and request-size limits.
- [ ] Mount model artifacts read-only and verify artifact provenance.
- [ ] Externalize online graph state before running multiple API workers.
- [ ] Configure centralized redacted logs, metrics, traces, and alerting.
- [ ] Establish retention and privacy controls for account-level state.
- [ ] Run load, failover, backup/restore, and incident-response exercises.
- [ ] Validate quality on representative temporal holdouts and calibrate thresholds.
- [ ] Establish human review, appeal, and model rollback ownership.

## Troubleshooting
- **503 on scoring:** no trusted model artifact loaded; train/deploy a versioned artifact.
- **401 on scoring:** configured API key does not match X-API-Key.
- **413 on batch:** split the request or revise the server-side cap after load testing.
- **422 on request:** payload violates the request schema.
- **Model behavior changes after restart:** process-local online activity is reset to the artifact snapshot; durable shared state is a required production enhancement.

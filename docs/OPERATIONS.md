# Operations guide

## Local run
1. Install: python -m pip install -e ".[dev]".
2. Copy .env.example to .env.
3. Generate the synthetic demo data or supply a validated, permitted dataset.
4. Train the model using make train.
5. Start the API using make api.
6. Verify /health/live, /health/ready, and /api/v1/model.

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

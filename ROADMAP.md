# Roadmap

## v0.1 — engineering foundation
- [x] Typed transaction contract and validation
- [x] Directed account graph and causal activity features
- [x] Chronological train/holdout split and baseline classifier
- [x] Evaluation metrics and model artifact
- [x] FastAPI score/batch/health endpoints
- [x] Unit/API tests, Docker, GitHub Actions, GitLab CI
- [ ] Run both CI providers and publish measured results

## v0.2 — temporal graph intelligence
- [ ] Rolling-window velocity and neighborhood features
- [ ] Synthetic fraud scenario generator with controllable patterns
- [ ] Baseline comparison: logistic regression, random forest, gradient boosting
- [ ] Threshold selection using PR curves and business cost curves
- [ ] Calibration and confidence/reliability analysis

## v0.3 — graph learning and analyst workflow
- [ ] Graph embeddings / GNN benchmark with strict temporal split
- [ ] Subgraph explanations and linked-entity investigation view
- [x] Analyst case-management workflow with assignment, notes, resolution outcomes, and audit history
- [x] Feature/model drift monitoring
- [ ] Analyst feedback with label provenance and controlled promotion into training labels

## v1.0 — operational readiness
- [ ] Chatbot investigation assistant
- [ ] Kafka-based durable event ingestion and external point-in-time feature store
- [ ] Model registry, signed artifacts, reproducible lineage
- [ ] OIDC/service identity, rate limiting, durable audit persistence
- [ ] OpenTelemetry traces, Prometheus metrics, dashboards, alerts
- [ ] Load/chaos testing, threat model, privacy and governance review
- [ ] Kubernetes/Helm deployment, rollout and rollback procedures

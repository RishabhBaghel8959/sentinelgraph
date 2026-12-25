# Threat model

## Assets
- Transaction payloads and pseudonymous account identifiers.
- Model artifact and embedded account-activity snapshot.
- API key and deployment configuration.
- Risk outputs and operational logs.

## Trust boundaries
- Client to API ingress.
- Application process to model artifact and filesystem.
- CI runner to package registries and container registry.
- Developer workstation to source repository.

## Threats and mitigations
| Threat | Mitigation in this release | Remaining work |
|---|---|---|
| Unauthorized scoring access | Optional API-key dependency | OIDC/service identity, rotation, per-principal authorization |
| Oversized/invalid request | Pydantic validation, length bounds, batch cap | Ingress body-size limits and rate limiting |
| Secret leakage | .gitignore, environment config, GitLab secret-detection template | Secret manager and automated revocation process |
| Vulnerable dependencies | pip-audit and GitLab dependency scanner template | SBOM retention, patch SLA, provenance attestations |
| Vulnerable container base | GitLab container-scanning template | Signed images, digest pinning, scheduled rescans |
| Malicious model artifact | Trusted-artifact-only loading warning | Signed artifact manifest and restricted registry |
| Graph re-identification | Pseudonymous IDs and data minimization guidance | Threat model real datasets, access controls, retention/deletion |
| Data leakage across time | Causal feature computation and chronological split | Point-in-time offline/online parity and replay tests |
| Model misuse | Explicit human-review framing | Formal governance, appeal path, monitoring, approval policy |
| State divergence across API replicas | Documented process-local limitation | Shared transactional feature store / event processor |

## Operational assumptions
The current release is for local development and controlled evaluation. It does not implement TLS termination, distributed authentication, rate limiting, durable audit storage, or shared state. These must be supplied by a reviewed deployment platform before exposure to untrusted networks or real financial data.

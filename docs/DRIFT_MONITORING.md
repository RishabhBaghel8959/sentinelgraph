# Online feature-drift monitoring

SentinelGraph's online transaction model now stores a feature-distribution
reference calculated from the chronological training partition. At inference,
the predictor compares a bounded rolling window of newly observed online
features with that reference using the Population Stability Index (PSI).

## Behaviour

- A new model artifact stores a reference histogram for every online feature.
- The monitor accumulates up to 500 scored observations by default.
- Until 100 observations are available, the monitor reports
  `warming_up`; the API recommends manual review because reliability has not
  yet been assessed.
- When one or more feature PSI values reach the configured threshold (0.25 by
  default), the monitor reports `drift_detected` and the predictor overrides
  the normal decision with `manual_review_drift_detected`.
- If no reference is present (for example, an artifact created before this
  feature), the monitor reports `unavailable` and the predictor recommends
  `manual_review_monitor_unavailable`.
- When the window is sufficiently populated and no feature crosses the
  threshold, the monitor reports `stable`; normal threshold-based decisions
  resume.

The numeric risk score is still returned when monitoring is warming up or
drift is detected. `drift_alert` is an alert indicator, not a model-quality guarantee. A
value of `false` means only that no monitored feature crossed the PSI
threshold in the current window; it does not establish prediction accuracy.

## API fields

Each score response includes:

- `drift_alert`: `true` when at least one feature crosses the PSI threshold,
  `false` when assessed with no alert, and `null` while unassessed.
- `drift_status`: `stable`, `drift_detected`, `warming_up`, or
  `unavailable`.
- `drifted_features`: up to ten features with PSI at or above the threshold.
- `drift_sample_count`: observations in the current rolling window.
- `drift_max_psi`: highest feature PSI once the monitor is active.
- `review_reason`: explanation when the normal model decision is overridden.

The `GET /api/v1/model` response reports monitor availability and configuration.

## Configuration

All options use the `SENTINELGRAPH_` environment prefix:

| Variable | Default | Meaning |
|---|---:|---|
| `SENTINELGRAPH_DRIFT_THRESHOLD` | `0.25` | Per-feature PSI alert threshold |
| `SENTINELGRAPH_DRIFT_WINDOW_SIZE` | `500` | Maximum rolling observations |
| `SENTINELGRAPH_DRIFT_MIN_SAMPLES` | `100` | Minimum observations before assessment |

For a small demonstration dataset, lower the minimum sample count only for
testing; production thresholds and sample sizes require validation on the
intended transaction stream.

## Operational limitations

The monitor is a conservative alert, not a drift correction mechanism. It does
not retrain, recalibrate, or repair a model whose ranking performance has
degraded. PSI is a screening statistic; it does not establish causation,
concept drift, or fraud-model performance. A stable feature distribution does
not guarantee that the model is accurate.

The rolling window currently lives in process memory and resets when the API
process restarts. Each worker maintains its own window. Multi-worker or
distributed deployments must move monitoring state to a shared, durable
feature-monitoring service before relying on a global drift status.

The Elliptic++ LightGBM artifact remains an offline research artifact. It has a
different 165-feature contract and is not compatible with the online API's
eight-feature transaction schema. This monitor is trained and served with the
online model artifact only.

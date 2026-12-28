import numpy as np
import pandas as pd

from sentinelgraph.models.drift import FeatureDriftMonitor, build_drift_reference


def test_monitor_warms_up_then_reports_stable_distribution():
    baseline = pd.DataFrame(
        {
            "amount": np.arange(100, dtype=float),
            "hour": np.tile(np.arange(10, dtype=float), 10),
        }
    )
    monitor = FeatureDriftMonitor(
        build_drift_reference(baseline),
        threshold=0.25,
        window_size=100,
        min_samples=20,
    )

    warming = monitor.update(baseline.iloc[:10])
    stable = monitor.update(baseline.iloc[10:])

    assert warming["status"] == "warming_up"
    assert warming["prediction_reliable"] is None
    assert stable["status"] == "stable"
    assert stable["prediction_reliable"] is True
    assert stable["drifted_features"] == []


def test_monitor_flags_large_feature_distribution_shift():
    baseline = pd.DataFrame(
        {
            "amount": np.arange(100, dtype=float),
            "hour": np.tile(np.arange(10, dtype=float), 10),
        }
    )
    monitor = FeatureDriftMonitor(
        build_drift_reference(baseline),
        threshold=0.25,
        window_size=50,
        min_samples=20,
    )
    shifted = pd.DataFrame(
        {
            "amount": np.full(30, 100_000.0),
            "hour": np.tile(np.arange(10, dtype=float), 3),
        }
    )

    result = monitor.update(shifted)

    assert result["status"] == "drift_detected"
    assert result["prediction_reliable"] is False
    assert "amount" in result["drifted_features"]


def test_monitor_without_reference_is_explicitly_unavailable():
    monitor = FeatureDriftMonitor(None)

    result = monitor.update(pd.DataFrame({"amount": [10.0]}))

    assert result["status"] == "unavailable"
    assert result["prediction_reliable"] is None

import pandas as pd
import pytest

from sentinelgraph.models.predictor import OutOfOrderEventError, Predictor
from sentinelgraph.models.trainer import train_model


def test_predictor_scores_newer_event_and_rejects_stale_events(transaction_frame, tmp_path):
    path = tmp_path / "model.joblib"
    train_model(transaction_frame, path)
    predictor = Predictor(str(path))
    next_time = pd.Timestamp(transaction_frame["timestamp"].max()) + pd.Timedelta(hours=1)
    new_event = pd.DataFrame(
        {
            "transaction_id": ["new-event"],
            "timestamp": [next_time],
            "sender_id": ["account-1"],
            "receiver_id": ["account-2"],
            "amount": [850.0],
        }
    )
    scored = predictor.score(new_event)
    assert 0.0 <= scored[0]["risk_score"] <= 1.0
    assert scored[0]["risk_band"] in {"low", "medium", "high"}
    assert scored[0]["drift_status"] == "warming_up"
    assert scored[0]["prediction_reliable"] is None
    assert scored[0]["decision"] == "manual_review_monitor_warming_up"

    stale_event = new_event.copy()
    stale_event["transaction_id"] = "stale-event"
    stale_event["timestamp"] = next_time - pd.Timedelta(minutes=1)
    with pytest.raises(OutOfOrderEventError):
        predictor.score(stale_event)


def test_predictor_overrides_decision_when_feature_drift_is_detected(
    transaction_frame, tmp_path
):
    path = tmp_path / "model.joblib"
    train_model(transaction_frame, path)
    predictor = Predictor(
        str(path),
        drift_threshold=0.25,
        drift_window_size=20,
        drift_min_samples=10,
    )
    start = pd.Timestamp(transaction_frame["timestamp"].max()) + pd.Timedelta(hours=1)
    events = pd.DataFrame(
        {
            "transaction_id": [f"shift-{index}" for index in range(12)],
            "timestamp": [start + pd.Timedelta(minutes=index) for index in range(12)],
            "sender_id": ["account-1"] * 12,
            "receiver_id": ["account-2"] * 12,
            "amount": [100_000_000.0] * 12,
        }
    )

    scored = predictor.score(events)

    assert all(item["drift_status"] == "drift_detected" for item in scored)
    assert all(item["prediction_reliable"] is False for item in scored)
    assert all(item["decision"] == "manual_review_drift_detected" for item in scored)
    assert "amount" in scored[0]["drifted_features"]

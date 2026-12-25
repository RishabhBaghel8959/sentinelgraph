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

    stale_event = new_event.copy()
    stale_event["transaction_id"] = "stale-event"
    stale_event["timestamp"] = next_time - pd.Timedelta(minutes=1)
    with pytest.raises(OutOfOrderEventError):
        predictor.score(stale_event)

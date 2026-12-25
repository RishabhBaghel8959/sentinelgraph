from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Any

import joblib
import pandas as pd

from sentinelgraph.features.engineering import build_features


class ModelNotAvailableError(RuntimeError):
    """Raised when no trained SentinelGraph model artifact is configured."""


class OutOfOrderEventError(ValueError):
    """Raised when a scoring event is not newer than the model's current graph state."""


class Predictor:
    def __init__(self, artifact_path: str):
        self.path = Path(artifact_path)
        self.artifact: dict[str, Any] | None = None
        self._lock = Lock()
        self._graph_state: dict[str, dict[str, int]] = {}
        self._last_event_timestamp: pd.Timestamp | None = None
        if self.path.is_file():
            # Only load artifacts produced by a trusted SentinelGraph training run.
            self.artifact = joblib.load(self.path)
            self._graph_state = dict(self.artifact.get("graph_state", {}))
            cutoff = self.artifact.get("training_cutoff")
            if cutoff:
                self._last_event_timestamp = pd.Timestamp(datetime.fromisoformat(cutoff))

    @property
    def available(self) -> bool:
        return self.artifact is not None

    def score(self, transactions: pd.DataFrame) -> list[dict]:
        if self.artifact is None:
            raise ModelNotAvailableError("No model artifact is loaded. Train a model first.")
        # Protect mutable in-process graph state. Multi-worker deployments need a shared
        # point-in-time feature store; this lock is not a distributed consistency mechanism.
        with self._lock:
            validated_times = pd.to_datetime(transactions["timestamp"], utc=True, errors="coerce")
            if validated_times.isna().any():
                raise ValueError("timestamp contains invalid values")
            if self._last_event_timestamp is not None:
                if (validated_times <= self._last_event_timestamp).any():
                    raise OutOfOrderEventError(
                        "Scoring timestamps must be newer than the model's latest processed event"
                    )
            features, next_state = build_features(
                transactions, initial_state=self._graph_state, return_state=True
            )
            probabilities = self.artifact["model"].predict_proba(features)[:, 1]
            threshold = float(self.artifact.get("threshold", 0.5))
            results = []
            for index, probability in enumerate(probabilities):
                results.append(
                    {
                        "risk_score": round(float(probability), 6),
                        "risk_band": (
                            "high"
                            if probability >= max(threshold, 0.75)
                            else "medium"
                            if probability >= threshold
                            else "low"
                        ),
                        "threshold": threshold,
                        "signals": [
                            {
                                "name": "transaction_amount",
                                "value": round(float(features.iloc[index]["amount"]), 2),
                            },
                            {
                                "name": "sender_prior_activity",
                                "value": int(features.iloc[index]["sender_prior_out_tx_count"]),
                            },
                        ],
                        "decision": "review_recommended" if probability >= threshold else "no_flag",
                    }
                )
            self._graph_state = next_state
            self._last_event_timestamp = validated_times.max()
            return results

from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Any

import joblib
import pandas as pd

from sentinelgraph.features.engineering import build_features
from sentinelgraph.models.drift import FeatureDriftMonitor


class ModelNotAvailableError(RuntimeError):
    """Raised when no trained SentinelGraph model artifact is configured."""


class OutOfOrderEventError(ValueError):
    """Raised when a scoring event is not newer than the model's current graph state."""


class Predictor:
    def __init__(
        self,
        artifact_path: str,
        *,
        drift_threshold: float = 0.25,
        drift_window_size: int = 500,
        drift_min_samples: int = 100,
    ):
        self.path = Path(artifact_path)
        self.artifact: dict[str, Any] | None = None
        self._lock = Lock()
        self._graph_state: dict[str, dict[str, int]] = {}
        self._last_event_timestamp: pd.Timestamp | None = None
        self.drift_threshold = drift_threshold
        self.drift_window_size = drift_window_size
        self.drift_min_samples = drift_min_samples
        if self.path.is_file():
            # Only load artifacts produced by a trusted SentinelGraph training run.
            self.artifact = joblib.load(self.path)
            self._graph_state = dict(self.artifact.get("graph_state", {}))
            cutoff = self.artifact.get("training_cutoff")
            if cutoff:
                self._last_event_timestamp = pd.Timestamp(datetime.fromisoformat(cutoff))
        reference = self.artifact.get("drift_reference") if self.artifact else None
        self.drift_monitor = FeatureDriftMonitor(
            reference,
            threshold=drift_threshold,
            window_size=drift_window_size,
            min_samples=drift_min_samples,
        )

    @property
    def available(self) -> bool:
        return self.artifact is not None

    @property
    def drift_monitor_available(self) -> bool:
        return self.drift_monitor.available

    def score(self, transactions: pd.DataFrame) -> list[dict]:
        if self.artifact is None:
            raise ModelNotAvailableError("No model artifact is loaded. Train a model first.")
        # Protect mutable in-process graph and drift state. Multi-worker deployments need
        # shared point-in-time feature and monitoring stores.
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
            drift = self.drift_monitor.update(features)
            probabilities = self.artifact["model"].predict_proba(features)[:, 1]
            threshold = float(self.artifact.get("threshold", 0.5))

            drift_status = str(drift["status"])
            if drift_status == "drift_detected":
                decision = "manual_review_drift_detected"
                review_reason = (
                    f"Feature drift exceeded PSI threshold {self.drift_threshold:.3f}: "
                    f"{', '.join(drift['drifted_features'])}."
                )
            elif drift_status == "warming_up":
                decision = "manual_review_monitor_warming_up"
                review_reason = (
                    "Drift monitoring is collecting observations "
                    f"({drift['sample_count']}/{self.drift_min_samples})."
                )
            elif drift_status == "unavailable":
                decision = "manual_review_monitor_unavailable"
                review_reason = (
                    "This model artifact has no training feature reference. "
                    "Retrain the online model to enable drift monitoring."
                )
            else:
                decision = None
                review_reason = None

            results = []
            for index, probability in enumerate(probabilities):
                model_decision = (
                    "review_recommended" if probability >= threshold else "no_flag"
                )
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
                        "decision": decision or model_decision,
                        "prediction_reliable": drift["prediction_reliable"],
                        "drift_status": drift_status,
                        "drifted_features": drift["drifted_features"],
                        "drift_sample_count": drift["sample_count"],
                        "drift_max_psi": drift["max_psi"],
                        "review_reason": review_reason,
                    }
                )
            self._graph_state = next_state
            self._last_event_timestamp = validated_times.max()
            return results

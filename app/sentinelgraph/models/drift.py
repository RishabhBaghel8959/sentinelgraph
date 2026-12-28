from collections import deque
from typing import Any

import numpy as np
import pandas as pd


def build_drift_reference(features: pd.DataFrame, *, bins: int = 10) -> dict[str, Any]:
    """Build fixed training-distribution histograms for population stability monitoring."""
    if features.empty:
        raise ValueError("Drift reference requires at least one training row")
    if bins < 2:
        raise ValueError("bins must be at least 2")

    reference: dict[str, Any] = {}
    for column in features.columns:
        values = pd.to_numeric(features[column], errors="coerce").to_numpy(dtype=float)
        finite = values[np.isfinite(values)]
        if finite.size:
            levels = np.linspace(0.0, 1.0, min(bins + 1, finite.size + 1))
            internal_edges = np.unique(np.quantile(finite, levels)[1:-1])
            edges = np.concatenate(([-np.inf], internal_edges, [np.inf]))
        else:
            edges = np.array([-np.inf, np.inf])

        counts = np.histogram(finite, bins=edges)[0].astype(float)
        missing_count = float(values.size - finite.size)
        distribution = np.append(counts, missing_count) / float(values.size)
        reference[str(column)] = {
            "edges": edges.tolist(),
            "expected": distribution.tolist(),
        }

    return {
        "method": "population_stability_index",
        "baseline_size": int(len(features)),
        "features": reference,
    }


def _population_stability_index(expected: np.ndarray, observed: np.ndarray) -> float:
    """Calculate PSI with small additive smoothing for empty histogram bins."""
    epsilon = 1e-6
    expected = (expected + epsilon) / (expected.sum() + epsilon * len(expected))
    observed = (observed + epsilon) / (observed.sum() + epsilon * len(observed))
    return float(np.sum((observed - expected) * np.log(observed / expected)))


class FeatureDriftMonitor:
    """Monitor a bounded rolling window against a model's training feature distributions."""

    def __init__(
        self,
        reference: dict[str, Any] | None,
        *,
        threshold: float = 0.25,
        window_size: int = 500,
        min_samples: int = 100,
    ) -> None:
        if threshold <= 0:
            raise ValueError("drift threshold must be greater than zero")
        if window_size < 1:
            raise ValueError("drift window size must be positive")
        if min_samples < 1 or min_samples > window_size:
            raise ValueError("drift minimum samples must be between 1 and window size")

        raw_features = reference.get("features", {}) if isinstance(reference, dict) else {}
        self._reference = {
            str(name): values
            for name, values in raw_features.items()
            if isinstance(values, dict)
            and isinstance(values.get("edges"), list)
            and isinstance(values.get("expected"), list)
        }
        self.threshold = float(threshold)
        self.window_size = int(window_size)
        self.min_samples = int(min_samples)
        self._window: dict[str, deque[float]] = {
            name: deque(maxlen=self.window_size) for name in self._reference
        }
        self._available = bool(self._reference)

    @property
    def available(self) -> bool:
        return self._available

    def update(self, features: pd.DataFrame) -> dict[str, Any]:
        """Add a scored batch to the rolling window and return a compact drift assessment."""
        if not self.available:
            return {
                "status": "unavailable",
                "prediction_reliable": None,
                "sample_count": 0,
                "window_size": self.window_size,
                "threshold": self.threshold,
                "max_psi": None,
                "drifted_features": [],
            }

        feature_names = list(self._window)
        comparable = features.reindex(columns=feature_names)
        for row in comparable.itertuples(index=False, name=None):
            for name, value in zip(feature_names, row, strict=True):
                try:
                    numeric_value = float(value)
                except (TypeError, ValueError):
                    numeric_value = float("nan")
                self._window[name].append(numeric_value)

        sample_count = len(next(iter(self._window.values())))
        base_result: dict[str, Any] = {
            "sample_count": sample_count,
            "window_size": self.window_size,
            "threshold": self.threshold,
            "drifted_features": [],
            "max_psi": None,
        }
        if sample_count < self.min_samples:
            return {
                **base_result,
                "status": "warming_up",
                "prediction_reliable": None,
            }

        feature_scores: dict[str, float] = {}
        for name, reference in self._reference.items():
            edges = np.asarray(reference["edges"], dtype=float)
            expected = np.asarray(reference["expected"], dtype=float)
            values = np.asarray(self._window[name], dtype=float)
            finite = values[np.isfinite(values)]
            counts = np.histogram(finite, bins=edges)[0].astype(float)
            missing_count = float(values.size - finite.size)
            observed = np.append(counts, missing_count)
            if expected.size != observed.size:
                continue
            feature_scores[name] = _population_stability_index(expected, observed)

        if not feature_scores:
            return {
                **base_result,
                "status": "unavailable",
                "prediction_reliable": None,
            }

        drifted = sorted(
            (name for name, score in feature_scores.items() if score >= self.threshold),
            key=lambda name: feature_scores[name],
            reverse=True,
        )
        max_psi = max(feature_scores.values())
        return {
            **base_result,
            "status": "drift_detected" if drifted else "stable",
            "prediction_reliable": not bool(drifted),
            "max_psi": round(float(max_psi), 6),
            "drifted_features": drifted[:10],
        }

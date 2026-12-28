from dataclasses import asdict, dataclass
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline

from sentinelgraph.data.schema import validate_transactions
from sentinelgraph.features.engineering import build_features
from sentinelgraph.models.drift import build_drift_reference


@dataclass
class Evaluation:
    precision: float
    recall: float
    f1: float
    roc_auc: float | None
    average_precision: float
    confusion_matrix: list[list[int]]
    threshold: float
    support: int

    def to_dict(self) -> dict:
        return asdict(self)


def chronological_split(frame: pd.DataFrame, test_fraction: float = 0.2):
    ordered = frame.sort_values(
        ["timestamp", "transaction_id"], kind="stable"
    ).reset_index(drop=True)
    unique_times = ordered["timestamp"].drop_duplicates().sort_values().tolist()
    if len(unique_times) < 2:
        raise ValueError("At least two distinct timestamps are required for a chronological split")
    split = max(1, min(len(unique_times) - 1, int(len(unique_times) * (1 - test_fraction))))
    cutoff = unique_times[split]
    train = ordered.loc[ordered["timestamp"] < cutoff].copy()
    test = ordered.loc[ordered["timestamp"] >= cutoff].copy()
    return train.reset_index(drop=True), test.reset_index(drop=True)


def train_model(frame: pd.DataFrame, output: str | Path, random_state: int = 42) -> dict:
    data = validate_transactions(frame, require_label=True)
    if len(data) < 10:
        raise ValueError("At least 10 labeled transactions are required for training")
    train, test = chronological_split(data)
    if train["is_fraud"].nunique() < 2:
        raise ValueError("Training split must contain both fraud and non-fraud examples")

    x_train, graph_state = build_features(train, return_state=True)
    # Seed holdout graph features with training history only; never with future rows.
    x_test = build_features(test, initial_state=graph_state)
    y_train, y_test = train["is_fraud"], test["is_fraud"]

    pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=250,
                    max_depth=12,
                    min_samples_leaf=2,
                    class_weight="balanced_subsample",
                    random_state=random_state,
                    n_jobs=-1,
                ),
            ),
        ]
    )
    pipeline.fit(x_train, y_train)
    probabilities = pipeline.predict_proba(x_test)[:, 1]
    threshold = 0.5
    predictions = (probabilities >= threshold).astype(int)
    has_both_classes = y_test.nunique() == 2
    evaluation = Evaluation(
        precision=float(precision_score(y_test, predictions, zero_division=0)),
        recall=float(recall_score(y_test, predictions, zero_division=0)),
        f1=float(f1_score(y_test, predictions, zero_division=0)),
        roc_auc=float(roc_auc_score(y_test, probabilities)) if has_both_classes else None,
        average_precision=float(average_precision_score(y_test, probabilities))
        if has_both_classes
        else 0.0,
        confusion_matrix=confusion_matrix(y_test, predictions, labels=[0, 1]).tolist(),
        threshold=threshold,
        support=len(test),
    )
    artifact = {
        "model": pipeline,
        "feature_names": list(x_train.columns),
        "threshold": threshold,
        "metrics": evaluation.to_dict(),
        "version": "0.1.0",
        "drift_reference": build_drift_reference(x_train),
        # Aggregated pseudonymous history enables online inference to use prior activity.
        # Treat this artifact as sensitive and restrict access accordingly.
        "graph_state": graph_state,
        "training_cutoff": train["timestamp"].max().isoformat(),
    }
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, path)
    return {"artifact_path": str(path), "metrics": evaluation.to_dict()}

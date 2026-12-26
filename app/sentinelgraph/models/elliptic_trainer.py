from pathlib import Path
from typing import Any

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

from sentinelgraph.data.elliptic import load_elliptic_dataset


def train_elliptic_model(
    data_dir: str | Path,
    output: str | Path,
    *,
    train_through_step: int = 34,
    threshold: float = 0.5,
    random_state: int = 42,
) -> dict[str, Any]:
    """Train an offline Elliptic++ transaction classifier with a time-based holdout.

    The published dataset has 49 discrete time steps. By default, steps 1-34
    are used for training and steps 35-49 for testing. Unknown class-3 rows are
    excluded. Imputation is fitted on the training split only.
    """
    if not 1 <= train_through_step <= 48:
        raise ValueError("train_through_step must be between 1 and 48")
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be between 0 and 1")

    dataset = load_elliptic_dataset(data_dir)
    data = dataset.transactions
    train = data.loc[data["Time step"] <= train_through_step].copy()
    test = data.loc[data["Time step"] > train_through_step].copy()
    if train.empty or test.empty:
        raise ValueError(
            "The chronological split produced an empty partition; check the selected time step"
        )
    if train["is_fraud"].nunique() != 2:
        raise ValueError("Training partition must contain both licit and illicit transactions")

    # Remove columns with no observed values in the training period. The imputer
    # and classifier are fitted only on the training partition to avoid preprocessing leakage.
    feature_names = [
        name for name in dataset.feature_columns if train[name].notna().any()
    ]
    if not feature_names:
        raise ValueError("No transaction features have observed values in the training period")

    x_train = train.loc[:, feature_names]
    x_test = test.loc[:, feature_names]
    y_train = train["is_fraud"]
    y_test = test["is_fraud"]

    pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=300,
                    max_depth=16,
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
    predictions = (probabilities >= threshold).astype("int8")
    test_class_counts = y_test.value_counts().to_dict()
    positive_count = int(test_class_counts.get(1, 0))
    negative_count = int(test_class_counts.get(0, 0))
    both_test_classes = positive_count > 0 and negative_count > 0

    metrics: dict[str, Any] = {
        "precision": float(precision_score(y_test, predictions, zero_division=0)),
        "recall": float(recall_score(y_test, predictions, zero_division=0)),
        "f1": float(f1_score(y_test, predictions, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_test, probabilities)) if both_test_classes else None,
        "average_precision": (
            float(average_precision_score(y_test, probabilities)) if positive_count else None
        ),
        "confusion_matrix": confusion_matrix(y_test, predictions, labels=[0, 1]).tolist(),
        "threshold": threshold,
        "support": int(len(test)),
        "positive_support": positive_count,
        "negative_support": negative_count,
        "train_support": int(len(train)),
        "train_class_counts": {
            "licit": int((y_train == 0).sum()),
            "illicit": int((y_train == 1).sum()),
        },
        "test_class_counts": {
            "licit": negative_count,
            "illicit": positive_count,
        },
        "training_time_steps": [
            int(train["Time step"].min()),
            int(train["Time step"].max()),
        ],
        "testing_time_steps": [
            int(test["Time step"].min()),
            int(test["Time step"].max()),
        ],
        "feature_count": len(feature_names),
        "unknown_transactions_excluded": dataset.summary["unknown_count"],
        "edge_count": dataset.summary["edge_count"],
        "edges_with_missing_transaction_endpoint": dataset.summary[
            "edges_with_missing_transaction_endpoint"
        ],
    }

    artifact = {
        "artifact_type": "elliptic_plus_plus_offline_classifier",
        "dataset": "Elliptic++ Transactions",
        "dataset_source": "https://github.com/git-disl/EllipticPlusPlus",
        "model": pipeline,
        "feature_names": feature_names,
        "threshold": threshold,
        "metrics": metrics,
        "version": "0.2.0",
        "training_time_step_cutoff": train_through_step,
        "label_mapping": {"0": "licit", "1": "illicit"},
        "unknown_class_excluded": True,
        "edge_list_used_as_direct_model_input": False,
        "serving_compatible": False,
        "serving_note": (
            "This research artifact expects the Elliptic++ engineered feature schema. "
            "It is not compatible with the existing /api/v1/score request schema."
        ),
    }
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, path)
    return {
        "artifact_path": str(path),
        "dataset": dataset.summary,
        "metrics": metrics,
    }

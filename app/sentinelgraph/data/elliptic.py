from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


class EllipticDataError(ValueError):
    """Raised when Elliptic++ files do not satisfy the expected data contract."""


@dataclass(frozen=True)
class EllipticDataset:
    """Known-label Elliptic++ transactions plus graph edges and dataset metadata."""

    transactions: pd.DataFrame
    edges: pd.DataFrame
    feature_columns: tuple[str, ...]
    summary: dict[str, Any]


def load_elliptic_dataset(data_dir: str | Path) -> EllipticDataset:
    """Load and validate the three transaction-level Elliptic++ CSV files.

    Label mapping: class 1 = illicit (is_fraud=1), class 2 = licit (is_fraud=0),
    and class 3 = unknown (excluded from supervised training and evaluation).
    """
    root = Path(data_dir)
    features_path = root / "txs_features.csv"
    classes_path = root / "txs_classes.csv"
    edges_path = root / "txs_edgelist.csv"
    for path in (features_path, classes_path, edges_path):
        if not path.is_file():
            raise EllipticDataError(f"Required Elliptic++ file not found: {path}")

    header = list(pd.read_csv(features_path, nrows=0).columns)
    required_feature_metadata = {"txId", "Time step"}
    missing = required_feature_metadata - set(header)
    if missing:
        raise EllipticDataError(
            f"txs_features.csv is missing columns: {', '.join(sorted(missing))}"
        )

    # The labels file is authoritative. Never allow a class column in the feature
    # file to enter the model matrix, even if a dataset copy includes one.
    feature_columns = tuple(
        column for column in header if column not in {"txId", "Time step", "class"}
    )
    if not feature_columns:
        raise EllipticDataError("No numeric transaction feature columns were found")

    use_columns = ["txId", "Time step", *feature_columns]
    dtypes: dict[str, str] = {
        "txId": "int64",
        "Time step": "int16",
        **{column: "float32" for column in feature_columns},
    }
    features = pd.read_csv(
        features_path,
        usecols=use_columns,
        dtype=dtypes,
        low_memory=False,
    )
    if features.empty:
        raise EllipticDataError("txs_features.csv contains no transactions")
    if features["txId"].duplicated().any():
        raise EllipticDataError("txs_features.csv contains duplicate txId values")
    if features["Time step"].isna().any() or not features["Time step"].between(1, 49).all():
        raise EllipticDataError("Time step must contain integer values from 1 through 49")

    # Infinite values are treated as missing and imputed using training rows only.
    features.loc[:, feature_columns] = features.loc[:, feature_columns].replace(
        [np.inf, -np.inf], np.nan
    )

    classes = pd.read_csv(classes_path, dtype={"txId": "int64"}, low_memory=False)
    if not {"txId", "class"}.issubset(classes.columns):
        raise EllipticDataError("txs_classes.csv must contain txId and class columns")
    classes = classes.loc[:, ["txId", "class"]].copy()
    if classes["txId"].duplicated().any():
        raise EllipticDataError("txs_classes.csv contains duplicate txId values")
    labels = pd.to_numeric(classes["class"], errors="coerce")
    if labels.isna().any() or not set(labels.unique()).issubset({1, 2, 3}):
        raise EllipticDataError(
            "Elliptic++ class values must be 1 (illicit), 2 (licit), or 3 (unknown)"
        )
    classes["class"] = labels.astype("int8")

    merged = features.merge(
        classes,
        on="txId",
        how="outer",
        validate="one_to_one",
        indicator=True,
    )
    unmatched = int(merged["_merge"].ne("both").sum())
    if unmatched:
        raise EllipticDataError(
            f"Feature/label txId mismatch: {unmatched} transaction IDs do not match"
        )
    merged = merged.drop(columns="_merge")

    edges = pd.read_csv(edges_path, dtype={"txId1": "int64", "txId2": "int64"})
    if not {"txId1", "txId2"}.issubset(edges.columns):
        raise EllipticDataError("txs_edgelist.csv must contain txId1 and txId2 columns")
    edges = edges.loc[:, ["txId1", "txId2"]].copy()
    if edges.empty:
        raise EllipticDataError("txs_edgelist.csv contains no transaction edges")

    feature_ids = set(features["txId"].tolist())
    missing_edge_endpoints = int(
        (~edges["txId1"].isin(feature_ids) | ~edges["txId2"].isin(feature_ids)).sum()
    )

    class_counts = classes["class"].value_counts().to_dict()
    known = merged.loc[merged["class"].isin([1, 2])].copy()
    known["is_fraud"] = known["class"].eq(1).astype("int8")
    known = known.sort_values(["Time step", "txId"], kind="stable").reset_index(drop=True)

    summary: dict[str, Any] = {
        "dataset": "Elliptic++ Transactions",
        "transaction_count": int(len(features)),
        "illicit_count": int(class_counts.get(1, 0)),
        "licit_count": int(class_counts.get(2, 0)),
        "unknown_count": int(class_counts.get(3, 0)),
        "known_labeled_count": int(len(known)),
        "edge_count": int(len(edges)),
        "edges_with_missing_transaction_endpoint": missing_edge_endpoints,
        "time_step_min": int(features["Time step"].min()),
        "time_step_max": int(features["Time step"].max()),
        "feature_count": len(feature_columns),
    }
    return EllipticDataset(
        transactions=known,
        edges=edges,
        feature_columns=feature_columns,
        summary=summary,
    )

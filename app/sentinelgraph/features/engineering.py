from collections import defaultdict
from typing import Literal, overload

import pandas as pd

from sentinelgraph.data.schema import validate_transactions

FEATURE_NAMES = [
    "amount",
    "hour",
    "day_of_week",
    "is_weekend",
    "sender_prior_out_tx_count",
    "sender_prior_in_tx_count",
    "receiver_prior_in_tx_count",
    "receiver_prior_out_tx_count",
]


@overload
def build_features(
    transactions: pd.DataFrame,
    initial_state: dict[str, dict[str, int]] | None = None,
    *,
    return_state: Literal[True],
) -> tuple[pd.DataFrame, dict[str, dict[str, int]]]: ...


@overload
def build_features(
    transactions: pd.DataFrame,
    initial_state: dict[str, dict[str, int]] | None = None,
    *,
    return_state: Literal[False] = False,
) -> pd.DataFrame: ...


def build_features(
    transactions: pd.DataFrame,
    initial_state: dict[str, dict[str, int]] | None = None,
    *,
    return_state: bool = False,
) -> pd.DataFrame | tuple[pd.DataFrame, dict[str, dict[str, int]]]:
    """Build causal per-transaction features; only events strictly prior to each row are visible.

    The optional state maps pseudonymous entity IDs to prior in/out transaction counts.
    Rows are processed chronologically, but output is restored to caller input order.
    """
    data = validate_transactions(transactions, require_label="is_fraud" in transactions.columns)
    in_counts: defaultdict[str, int] = defaultdict(int)
    out_counts: defaultdict[str, int] = defaultdict(int)
    for entity, values in (initial_state or {}).items():
        in_counts[str(entity)] = int(values.get("in_count", 0))
        out_counts[str(entity)] = int(values.get("out_count", 0))

    features = pd.DataFrame(index=data.index, columns=FEATURE_NAMES, dtype=float)
    ordered = data.sort_values(["timestamp", "transaction_id"], kind="stable")
    # Events sharing a timestamp are treated as simultaneous: none can influence another.
    for _, timestamp_group in ordered.groupby("timestamp", sort=True):
        group_rows = list(timestamp_group.itertuples())
        for row in group_rows:
            sender, receiver = str(row.sender_id), str(row.receiver_id)
            timestamp = row.timestamp
            features.loc[row.Index] = [
                float(row.amount),
                float(timestamp.hour),
                float(timestamp.dayofweek),
                float(timestamp.dayofweek >= 5),
                float(out_counts[sender]),
                float(in_counts[sender]),
                float(in_counts[receiver]),
                float(out_counts[receiver]),
            ]
        # Apply the whole timestamp group after all its features have been materialized.
        for row in group_rows:
            out_counts[str(row.sender_id)] += 1
            in_counts[str(row.receiver_id)] += 1

    result = features.astype(float).fillna(0.0)
    state = {
        entity: {"in_count": in_counts[entity], "out_count": out_counts[entity]}
        for entity in set(in_counts) | set(out_counts)
    }
    return (result, state) if return_state else result

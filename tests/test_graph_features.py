import pandas as pd

from sentinelgraph.features.engineering import build_features
from sentinelgraph.graph.builder import build_entity_graph


def test_graph_aggregates_repeated_edges():
    frame = pd.DataFrame(
        {
            "transaction_id": ["a", "b"],
            "timestamp": ["2025-01-01T10:00:00Z", "2025-01-01T11:00:00Z"],
            "sender_id": ["x", "x"],
            "receiver_id": ["y", "y"],
            "amount": [10, 20],
        }
    )
    graph = build_entity_graph(frame)
    assert graph["x"]["y"]["transaction_count"] == 2
    assert graph.number_of_nodes() == 2


def test_features_are_causal_and_restore_input_order():
    frame = pd.DataFrame(
        {
            "transaction_id": ["later", "earlier"],
            "timestamp": ["2025-01-01T11:00:00Z", "2025-01-01T10:00:00Z"],
            "sender_id": ["x", "x"],
            "receiver_id": ["z", "y"],
            "amount": [20, 10],
        }
    )
    features = build_features(frame)
    assert features.index.tolist() == [0, 1]
    assert features.loc[1, "sender_prior_out_tx_count"] == 0
    assert features.loc[0, "sender_prior_out_tx_count"] == 1


def test_features_accept_historical_state():
    frame = pd.DataFrame(
        {
            "transaction_id": ["next"],
            "timestamp": ["2025-01-02T10:00:00Z"],
            "sender_id": ["x"],
            "receiver_id": ["y"],
            "amount": [5],
        }
    )
    features = build_features(frame, initial_state={"x": {"out_count": 7, "in_count": 2}})
    assert features.iloc[0]["sender_prior_out_tx_count"] == 7
    assert features.iloc[0]["sender_prior_in_tx_count"] == 2


def test_same_timestamp_transactions_do_not_influence_each_other():
    frame = pd.DataFrame(
        {
            "transaction_id": ["first", "second", "later"],
            "timestamp": [
                "2025-01-01T10:00:00Z",
                "2025-01-01T10:00:00Z",
                "2025-01-01T11:00:00Z",
            ],
            "sender_id": ["x", "x", "x"],
            "receiver_id": ["y", "z", "w"],
            "amount": [10, 20, 30],
        }
    )
    features = build_features(frame)
    assert features.loc[0, "sender_prior_out_tx_count"] == 0
    assert features.loc[1, "sender_prior_out_tx_count"] == 0
    assert features.loc[2, "sender_prior_out_tx_count"] == 2

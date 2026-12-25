import joblib

from sentinelgraph.models.trainer import chronological_split, train_model


def test_training_writes_reproducible_artifact(transaction_frame, tmp_path):
    artifact_path = tmp_path / "model.joblib"
    result = train_model(transaction_frame, artifact_path)
    assert artifact_path.is_file()
    assert result["metrics"]["support"] == 12
    artifact = joblib.load(artifact_path)
    assert artifact["version"] == "0.1.0"
    assert artifact["graph_state"]
    assert artifact["training_cutoff"]
    assert "average_precision" in artifact["metrics"]


def test_chronological_split_never_splits_same_timestamp_group(transaction_frame):
    transaction_frame.loc[1, "timestamp"] = transaction_frame.loc[0, "timestamp"]
    train, test = chronological_split(transaction_frame)
    assert train["timestamp"].max() < test["timestamp"].min()

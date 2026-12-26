import joblib
import pandas as pd
import pytest

from sentinelgraph.data.elliptic import EllipticDataError, load_elliptic_dataset
from sentinelgraph.models.elliptic_trainer import train_elliptic_model


@pytest.fixture
def elliptic_dir(tmp_path):
    root = tmp_path / "elliptic"
    root.mkdir()
    features = pd.DataFrame(
        {
            "txId": list(range(101, 110)),
            "Time step": [1, 1, 2, 2, 35, 35, 36, 36, 36],
            "Local_feature_1": [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9],
            "Aggregate_feature_1": [1.0, None, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5],
        }
    )
    classes = pd.DataFrame(
        {
            "txId": list(range(101, 110)),
            "class": [1, 2, 1, 2, 1, 2, 1, 2, 3],
        }
    )
    edges = pd.DataFrame(
        {"txId1": [101, 102, 103, 104], "txId2": [102, 103, 104, 105]}
    )
    features.to_csv(root / "txs_features.csv", index=False)
    classes.to_csv(root / "txs_classes.csv", index=False)
    edges.to_csv(root / "txs_edgelist.csv", index=False)
    return root


def test_elliptic_loader_maps_labels_and_excludes_unknown(elliptic_dir):
    dataset = load_elliptic_dataset(elliptic_dir)

    assert len(dataset.transactions) == 8
    assert dataset.summary["unknown_count"] == 1
    assert dataset.summary["illicit_count"] == 4
    assert dataset.summary["licit_count"] == 4
    assert dataset.transactions["is_fraud"].value_counts().to_dict() == {1: 4, 0: 4}
    assert "class" not in dataset.feature_columns
    assert len(dataset.edges) == 4


def test_elliptic_loader_rejects_unmatched_transaction_ids(elliptic_dir):
    classes = pd.read_csv(elliptic_dir / "txs_classes.csv")
    classes.loc[0, "txId"] = 999
    classes.to_csv(elliptic_dir / "txs_classes.csv", index=False)

    with pytest.raises(EllipticDataError, match="txId mismatch"):
        load_elliptic_dataset(elliptic_dir)


def test_elliptic_training_uses_chronological_holdout_and_writes_artifact(
    elliptic_dir, tmp_path
):
    output = tmp_path / "artifacts" / "elliptic_model.joblib"
    result = train_elliptic_model(
        elliptic_dir,
        output,
        train_through_step=2,
        random_state=7,
    )

    assert output.is_file()
    assert result["metrics"]["training_time_steps"] == [1, 2]
    assert result["metrics"]["testing_time_steps"] == [35, 36]
    assert result["metrics"]["support"] == 4
    assert result["metrics"]["unknown_transactions_excluded"] == 1

    artifact = joblib.load(output)
    assert artifact["artifact_type"] == "elliptic_plus_plus_offline_classifier"
    assert artifact["serving_compatible"] is False
    assert "class" not in artifact["feature_names"]

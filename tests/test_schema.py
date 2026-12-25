import pytest

from sentinelgraph.data.schema import DataValidationError, validate_transactions


def test_validation_normalizes_timestamp_and_label(transaction_frame):
    data = validate_transactions(transaction_frame)
    assert str(data["timestamp"].dtype).startswith("datetime64")
    assert str(data["is_fraud"].dtype) == "int8"


def test_missing_column_is_rejected(transaction_frame):
    with pytest.raises(DataValidationError, match="Missing required columns"):
        validate_transactions(transaction_frame.drop(columns=["amount"]))


def test_negative_amount_is_rejected(transaction_frame):
    transaction_frame.loc[0, "amount"] = -1
    with pytest.raises(DataValidationError, match="non-negative"):
        validate_transactions(transaction_frame)


def test_duplicate_transaction_ids_are_rejected(transaction_frame):
    transaction_frame.loc[1, "transaction_id"] = transaction_frame.loc[0, "transaction_id"]
    with pytest.raises(DataValidationError, match="unique"):
        validate_transactions(transaction_frame)


def test_infinite_amount_is_rejected(transaction_frame):
    transaction_frame.loc[0, "amount"] = float("inf")
    with pytest.raises(DataValidationError, match="finite"):
        validate_transactions(transaction_frame)

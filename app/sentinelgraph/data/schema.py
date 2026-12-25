import numpy as np
import pandas as pd

REQUIRED_COLUMNS = {
    "transaction_id",
    "timestamp",
    "sender_id",
    "receiver_id",
    "amount",
    "is_fraud",
}
SCORING_COLUMNS = REQUIRED_COLUMNS - {"is_fraud"}


class DataValidationError(ValueError):
    """Raised when input data violates the SentinelGraph transaction contract."""


def validate_transactions(frame: pd.DataFrame, require_label: bool = True) -> pd.DataFrame:
    required = REQUIRED_COLUMNS if require_label else SCORING_COLUMNS
    missing = required - set(frame.columns)
    if missing:
        raise DataValidationError(f"Missing required columns: {', '.join(sorted(missing))}")
    if frame.empty:
        raise DataValidationError("Dataset must contain at least one transaction")

    data = frame.copy()
    for column in ("transaction_id", "sender_id", "receiver_id"):
        data[column] = data[column].astype("string").str.strip()
        if data[column].isna().any() or data[column].eq("").any():
            raise DataValidationError(f"{column} cannot contain empty values")

    data["timestamp"] = pd.to_datetime(data["timestamp"], utc=True, errors="coerce")
    if data["timestamp"].isna().any():
        raise DataValidationError("timestamp contains invalid values")

    data["amount"] = pd.to_numeric(data["amount"], errors="coerce")
    if (
        data["amount"].isna().any()
        or not np.isfinite(data["amount"].to_numpy(dtype=float)).all()
        or (data["amount"] < 0).any()
    ):
        raise DataValidationError("amount must contain finite, non-negative numeric values")

    if require_label:
        labels = pd.to_numeric(data["is_fraud"], errors="coerce")
        if labels.isna().any() or not set(labels.unique()).issubset({0, 1}):
            raise DataValidationError("is_fraud must contain only binary labels 0 or 1")
        data["is_fraud"] = labels.astype("int8")

    if data["transaction_id"].duplicated().any():
        raise DataValidationError("transaction_id must be unique")
    return data

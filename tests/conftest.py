import pandas as pd
import pytest


@pytest.fixture
def transaction_frame():
    rows = []
    for index in range(60):
        rows.append(
            {
                "transaction_id": f"tx-{index:03d}",
                "timestamp": pd.Timestamp("2025-01-01T00:00:00Z") + pd.Timedelta(hours=index),
                "sender_id": f"account-{index % 8}",
                "receiver_id": f"account-{(index + 1) % 8}",
                "amount": float(100 + (index % 11) * 200 + (1500 if index % 9 == 0 else 0)),
                "is_fraud": int(index % 9 == 0 or index % 13 == 0),
            }
        )
    return pd.DataFrame(rows)

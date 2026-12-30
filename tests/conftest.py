import pandas as pd
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

import sentinelgraph.api.main as main_module
from sentinelgraph.core.config import Settings
from sentinelgraph.models.predictor import Predictor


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


@pytest.fixture
def api_client(monkeypatch, tmp_path):
    missing_artifact = tmp_path / "missing-model.joblib"
    monkeypatch.setattr(
        main_module,
        "Predictor",
        lambda *_args, **_kwargs: Predictor(str(missing_artifact)),
    )
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'sentinelgraph_test.db'}",
        jwt_secret_key=SecretStr("test-only-secret-that-is-longer-than-32-characters"),
        jwt_access_token_minutes=30,
        max_batch_size=1,
    )
    application = main_module.create_app(settings)
    with TestClient(application) as client:
        yield client

import pytest
from fastapi.testclient import TestClient

import sentinelgraph.api.main as main_module
from sentinelgraph.api.main import app
from sentinelgraph.models.predictor import Predictor


@pytest.fixture
def client(monkeypatch, tmp_path):
    missing_artifact = tmp_path / "missing-model.joblib"
    monkeypatch.setattr(
        main_module,
        "Predictor",
        lambda *_args, **_kwargs: Predictor(str(missing_artifact)),
    )
    with TestClient(app) as test_client:
        yield test_client


def test_liveness(client):
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "alive"


def test_model_status_without_artifact(client):
    response = client.get("/api/v1/model")
    assert response.status_code == 200
    assert response.json()["available"] is False
    assert response.json()["drift_monitoring"]["available"] is False


def test_score_fails_explicitly_without_model(client):
    response = client.post(
        "/api/v1/score",
        json={
            "transaction_id": "t1",
            "timestamp": "2025-01-01T10:00:00Z",
            "sender_id": "a",
            "receiver_id": "b",
            "amount": 100,
        },
    )
    assert response.status_code == 503


def test_invalid_api_payload_is_rejected(client):
    response = client.post(
        "/api/v1/score",
        json={
            "transaction_id": "t1",
            "timestamp": "2025-01-01T10:00:00",
            "sender_id": "a",
            "receiver_id": "b",
            "amount": -1,
        },
    )
    assert response.status_code == 422


def test_readiness_is_unavailable_without_model(client):
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"


def test_batch_limit_is_enforced(client):
    client.app.state.settings.max_batch_size = 1
    payload = {
        "transactions": [
            {
                "transaction_id": f"t{index}",
                "timestamp": f"2026-12-26T10:0{index}:00Z",
                "sender_id": "a",
                "receiver_id": "b",
                "amount": 10,
            }
            for index in range(2)
        ]
    }
    response = client.post("/api/v1/score/batch", json=payload)
    assert response.status_code == 413


def test_api_key_is_enforced_when_configured(monkeypatch, client):
    from types import SimpleNamespace

    import sentinelgraph.api.dependencies as dependencies

    monkeypatch.setattr(
        dependencies, "get_settings", lambda: SimpleNamespace(api_key="test-secret")
    )
    assert client.get("/api/v1/model").status_code == 401
    authorized = client.get("/api/v1/model", headers={"X-API-Key": "test-secret"})
    assert authorized.status_code == 200

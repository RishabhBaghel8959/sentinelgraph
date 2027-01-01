from fastapi.testclient import TestClient

from sentinelgraph.core.security import hash_password
from sentinelgraph.models.user import User


class StubPredictor:
    available = True
    artifact = {"version": "test-model-v1"}
    drift_monitor_available = True
    drift_threshold = 0.25
    drift_window_size = 500
    drift_min_samples = 100

    def score(self, frame):
        return [
            {
                "risk_score": 0.91,
                "risk_band": "high",
                "threshold": 0.5,
                "signals": [
                    {
                        "name": "transaction_amount",
                        "value": float(row["amount"]),
                    }
                ],
                "decision": "manual_review_monitor_warming_up",
                "drift_alert": None,
                "drift_status": "warming_up",
                "drifted_features": [],
                "drift_sample_count": index + 1,
                "drift_max_psi": None,
                "review_reason": "Monitoring is warming up.",
            }
            for index, row in enumerate(frame.to_dict(orient="records"))
        ]


def create_admin(client: TestClient) -> str:
    with client.app.state.session_factory() as db:
        user = User(
            email="history-admin@example.com",
            full_name="History Admin",
            password_hash=hash_password("History-Admin-Password-84!"),
            role="admin",
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        email = user.email

    response = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": "History-Admin-Password-84!"},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def score_payload(transaction_id: str, minute: int = 0) -> dict:
    return {
        "transaction_id": transaction_id,
        "timestamp": f"2026-12-31T10:{minute:02d}:00Z",
        "sender_id": "sender-pseudo-001",
        "receiver_id": "receiver-pseudo-009",
        "amount": 8500.0,
    }


def test_scoring_persists_transaction_assessment_and_audit_event(api_client):
    token = create_admin(api_client)
    api_client.app.state.predictor = StubPredictor()

    response = api_client.post(
        "/api/v1/score",
        json=score_payload("persisted-tx-001"),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["risk_band"] == "high"

    history = api_client.get(
        "/api/v1/transactions",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert history.status_code == 200
    assert history.json()["total"] == 1
    item = history.json()["items"][0]
    assert item["transaction_id"] == "persisted-tx-001"
    assert item["risk_score"] == 0.91
    assert item["model_version"] == "test-model-v1"

    detail = api_client.get(
        "/api/v1/transactions/persisted-tx-001",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert detail.status_code == 200
    assert detail.json()["signals"][0]["name"] == "transaction_amount"

    summary = api_client.get(
        "/api/v1/transactions/summary",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert summary.status_code == 200
    assert summary.json() == {
        "total_transactions": 1,
        "high_risk": 1,
        "medium_risk": 0,
        "low_risk": 0,
        "review_recommended": 1,
        "drift_alerts": 0,
    }

    audit = api_client.get(
        "/api/v1/audit-events?action=transaction.scored",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert audit.status_code == 200
    assert audit.json()["total"] == 1
    assert audit.json()["items"][0]["resource_id"] == "persisted-tx-001"


def test_duplicate_transaction_id_is_rejected_without_second_record(api_client):
    token = create_admin(api_client)
    api_client.app.state.predictor = StubPredictor()
    headers = {"Authorization": f"Bearer {token}"}

    first = api_client.post(
        "/api/v1/score",
        json=score_payload("duplicate-tx-001"),
        headers=headers,
    )
    duplicate = api_client.post(
        "/api/v1/score",
        json=score_payload("duplicate-tx-001", minute=1),
        headers=headers,
    )
    assert first.status_code == 200
    assert duplicate.status_code == 409

    history = api_client.get("/api/v1/transactions", headers=headers)
    assert history.json()["total"] == 1


def test_transaction_history_filters_and_pagination(api_client):
    token = create_admin(api_client)
    api_client.app.state.predictor = StubPredictor()
    headers = {"Authorization": f"Bearer {token}"}

    batch = api_client.post(
        "/api/v1/score/batch",
        json={
            "transactions": [
                score_payload("filter-tx-001"),
                score_payload("filter-tx-002", 1),
            ]
        },
        headers=headers,
    )
    assert batch.status_code == 200
    assert batch.json()["count"] == 2

    filtered = api_client.get(
        "/api/v1/transactions?risk_band=high&skip=1&limit=1",
        headers=headers,
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 2
    assert len(filtered.json()["items"]) == 1
    assert filtered.json()["skip"] == 1


def test_analyst_can_read_history_but_cannot_read_admin_audit_feed(api_client):
    admin_token = create_admin(api_client)
    registration = api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "history-analyst@example.com",
            "full_name": "History Analyst",
            "password": "History-Analyst-Password-84!",
        },
    )
    assert registration.status_code == 201
    viewer_id = registration.json()["id"]
    promotion = api_client.patch(
        f"/api/v1/auth/users/{viewer_id}/role",
        json={"role": "analyst"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert promotion.status_code == 200
    login = api_client.post(
        "/api/v1/auth/login",
        data={
            "username": "history-analyst@example.com",
            "password": "History-Analyst-Password-84!",
        },
    )
    analyst_token = login.json()["access_token"]

    history = api_client.get(
        "/api/v1/transactions",
        headers={"Authorization": f"Bearer {analyst_token}"},
    )
    audit = api_client.get(
        "/api/v1/audit-events",
        headers={"Authorization": f"Bearer {analyst_token}"},
    )
    assert history.status_code == 200
    assert audit.status_code == 403


def test_viewer_cannot_read_transaction_history(api_client):
    registration = api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "history-viewer@example.com",
            "full_name": "History Viewer",
            "password": "History-Viewer-Password-84!",
        },
    )
    assert registration.status_code == 201
    login = api_client.post(
        "/api/v1/auth/login",
        data={
            "username": "history-viewer@example.com",
            "password": "History-Viewer-Password-84!",
        },
    )
    token = login.json()["access_token"]
    response = api_client.get(
        "/api/v1/transactions",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403

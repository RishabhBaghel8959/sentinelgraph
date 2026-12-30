from fastapi.testclient import TestClient


def register_and_login(
    client: TestClient,
    email: str = "viewer@example.com",
    password: str = "Correct-Horse-Battery-42!",
) -> tuple[dict, str]:
    registered = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Test Viewer", "password": password},
    )
    assert registered.status_code == 201
    token_response = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )
    assert token_response.status_code == 200
    return registered.json(), token_response.json()["access_token"]


def create_admin(client: TestClient) -> tuple[dict, str]:
    from sentinelgraph.core.security import hash_password
    from sentinelgraph.models.user import User

    with client.app.state.session_factory() as db:
        admin = User(
            email="admin@example.com",
            full_name="Test Admin",
            password_hash=hash_password("Admin-Horse-Battery-84!"),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        admin_id = admin.id

    response = client.post(
        "/api/v1/auth/login",
        data={"username": "admin@example.com", "password": "Admin-Horse-Battery-84!"},
    )
    assert response.status_code == 200
    return {"id": admin_id, **response.json()["user"]}, response.json()["access_token"]


def test_liveness_is_public(api_client):
    response = api_client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "alive"


def test_readiness_is_public_and_reports_missing_model(api_client):
    response = api_client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"


def test_model_endpoint_requires_login_and_allows_viewer(api_client):
    assert api_client.get("/api/v1/model").status_code == 401
    user, token = register_and_login(api_client)
    response = api_client.get("/api/v1/model", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["available"] is False
    assert user["role"] == "viewer"


def test_viewer_cannot_score_transactions(api_client):
    _, token = register_and_login(api_client)
    payload = {
        "transaction_id": "tx-forbidden",
        "timestamp": "2026-12-30T10:00:00Z",
        "sender_id": "sender-1",
        "receiver_id": "receiver-1",
        "amount": 100.0,
    }
    response = api_client.post(
        "/api/v1/score",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_invalid_transaction_payload_is_rejected_after_authentication(api_client):
    _, token = register_and_login(api_client)
    response = api_client.post(
        "/api/v1/score",
        json={
            "transaction_id": "tx-invalid",
            "timestamp": "2026-12-30T10:00:00",
            "sender_id": "sender-1",
            "receiver_id": "receiver-1",
            "amount": -1,
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422


def test_analyst_passes_rbac_but_model_must_still_be_available(api_client):
    _, admin_token = create_admin(api_client)
    viewer, viewer_token = register_and_login(api_client)
    promotion = api_client.patch(
        f"/api/v1/auth/users/{viewer['id']}/role",
        json={"role": "analyst"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert promotion.status_code == 200
    assert promotion.json()["role"] == "analyst"

    payload = {
        "transaction_id": "tx-analyst",
        "timestamp": "2026-12-30T10:00:00Z",
        "sender_id": "sender-1",
        "receiver_id": "receiver-1",
        "amount": 100.0,
    }
    response = api_client.post(
        "/api/v1/score",
        json=payload,
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert response.status_code == 503
    assert response.json()["detail"].startswith("No model artifact")

from fastapi.testclient import TestClient

from sentinelgraph.core.security import hash_password
from sentinelgraph.models.user import User


def create_admin(client: TestClient, email: str = "owner@example.com") -> tuple[User, str]:
    with client.app.state.session_factory() as db:
        user = User(
            email=email,
            full_name="Workspace Administrator",
            password_hash=hash_password("Administrator-Password-42!"),
            role="admin",
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        user_id = user.id

    response = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": "Administrator-Password-42!"},
    )
    assert response.status_code == 200
    with client.app.state.session_factory() as db:
        stored = db.get(User, user_id)
        assert stored is not None
        return stored, response.json()["access_token"]


def register_user(
    client: TestClient,
    email: str = "analyst@example.com",
    password: str = "New-Account-Password-42!",
) -> tuple[dict, str]:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "New Account", "password": password},
    )
    assert response.status_code == 201
    user = response.json()
    assert user["role"] == "viewer"
    assert "password_hash" not in user

    login = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )
    assert login.status_code == 200
    return user, login.json()["access_token"]


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_registration_forces_viewer_role_and_rejects_role_override(api_client):
    response = api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "new@example.com",
            "full_name": "New User",
            "password": "Secure-Password-123!",
            "role": "admin",
        },
    )
    assert response.status_code == 422

    user, token = register_user(api_client)
    assert user["role"] == "viewer"
    profile = api_client.get("/api/v1/auth/me", headers=bearer(token))
    assert profile.status_code == 200
    assert profile.json()["email"] == "analyst@example.com"


def test_registration_duplicate_and_password_validation(api_client):
    register_user(api_client)
    duplicate = api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "analyst@example.com",
            "full_name": "Duplicate User",
            "password": "Secure-Password-123!",
        },
    )
    assert duplicate.status_code == 409

    short_password = api_client.post(
        "/api/v1/auth/register",
        json={"email": "short@example.com", "full_name": "Short User", "password": "short"},
    )
    assert short_password.status_code == 422


def test_login_failure_uses_generic_error(api_client):
    response = api_client.post(
        "/api/v1/auth/login",
        data={"username": "missing@example.com", "password": "Wrong-Password-123!"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_admin_can_list_users_and_promote_viewer_to_analyst(api_client):
    _, admin_token = create_admin(api_client)
    viewer, viewer_token = register_user(api_client)

    denied = api_client.get("/api/v1/auth/users", headers=bearer(viewer_token))
    assert denied.status_code == 403

    listing = api_client.get("/api/v1/auth/users", headers=bearer(admin_token))
    assert listing.status_code == 200
    assert any(item["id"] == viewer["id"] for item in listing.json())

    promotion = api_client.patch(
        f"/api/v1/auth/users/{viewer['id']}/role",
        json={"role": "analyst"},
        headers=bearer(admin_token),
    )
    assert promotion.status_code == 200
    assert promotion.json()["role"] == "analyst"

    # Roles are read from SQL on every request, so the existing token sees the new role.
    score_attempt = api_client.post(
        "/api/v1/score",
        json={
            "transaction_id": "role-updated",
            "timestamp": "2026-12-30T10:00:00Z",
            "sender_id": "a",
            "receiver_id": "b",
            "amount": 1,
        },
        headers=bearer(viewer_token),
    )
    assert score_attempt.status_code == 503


def test_last_active_admin_cannot_be_demoted_or_deactivated(api_client):
    admin, token = create_admin(api_client)
    demotion = api_client.patch(
        f"/api/v1/auth/users/{admin.id}/role",
        json={"role": "viewer"},
        headers=bearer(token),
    )
    assert demotion.status_code == 409

    deactivation = api_client.patch(
        f"/api/v1/auth/users/{admin.id}/active",
        json={"is_active": False},
        headers=bearer(token),
    )
    assert deactivation.status_code == 409


def test_admin_can_disable_user_and_their_existing_token_is_rejected(api_client):
    _, admin_token = create_admin(api_client)
    user, user_token = register_user(api_client, email="disable-me@example.com")

    disabled = api_client.patch(
        f"/api/v1/auth/users/{user['id']}/active",
        json={"is_active": False},
        headers=bearer(admin_token),
    )
    assert disabled.status_code == 200
    assert disabled.json()["is_active"] is False

    profile = api_client.get("/api/v1/auth/me", headers=bearer(user_token))
    assert profile.status_code == 401


def test_invalid_bearer_token_is_rejected(api_client):
    response = api_client.get(
        "/api/v1/auth/me",
        headers=bearer("not-a-valid-jwt"),
    )
    assert response.status_code == 401

from fastapi.testclient import TestClient
from sentinelgraph.core.security import hash_password
from sentinelgraph.models.user import User


class CaseStubPredictor:
    available = True
    artifact = {"version": "case-test-v1"}
    drift_monitor_available = True
    drift_threshold = 0.25
    drift_window_size = 500
    drift_min_samples = 100

    def score(self, frame):
        results = []
        for index, row in enumerate(frame.to_dict(orient="records")):
            results.append(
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
            )
        return results


def create_user(
    client: TestClient,
    email: str,
    role: str,
) -> tuple[int, str]:
    with client.app.state.session_factory() as db:
        user = User(
            email=email,
            full_name=f"{role.title()} User",
            password_hash=hash_password("Case-Management-Password-84!"),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        user_id = user.id

    login = client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": "Case-Management-Password-84!",
        },
    )
    assert login.status_code == 200
    return user_id, login.json()["access_token"]


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def score_transaction(client: TestClient, token: str, transaction_id: str) -> dict:
    client.app.state.predictor = CaseStubPredictor()
    response = client.post(
        "/api/v1/score",
        json={
            "transaction_id": transaction_id,
            "timestamp": "2026-12-31T10:00:00Z",
            "sender_id": "case-sender-pseudo",
            "receiver_id": "case-receiver-pseudo",
            "amount": 12500.0,
        },
        headers=bearer(token),
    )
    assert response.status_code == 200
    return response.json()


def create_case(client: TestClient, token: str, transaction_id: str) -> dict:
    response = client.post(
        "/api/v1/cases",
        json={
            "transaction_id": transaction_id,
            "title": f"Review {transaction_id}",
            "description": "Check the unusual transaction pattern.",
        },
        headers=bearer(token),
    )
    assert response.status_code == 201
    return response.json()


def test_case_creation_from_scored_transaction_and_duplicate_protection(api_client):
    _, admin_token = create_user(api_client, "case-admin@example.com", "admin")
    score_transaction(api_client, admin_token, "case-tx-create-001")

    created = create_case(api_client, admin_token, "case-tx-create-001")
    case = created["case"]
    assert case["case_number"].startswith("SG-")
    assert case["transaction_id"] == "case-tx-create-001"
    assert case["priority"] == "high"
    assert case["status"] == "open"
    assert case["assigned_to_name"] == "Admin User"
    assert any(event["action"] == "case.created" for event in created["activity"])

    duplicate = api_client.post(
        "/api/v1/cases",
        json={"transaction_id": "case-tx-create-001"},
        headers=bearer(admin_token),
    )
    assert duplicate.status_code == 409

    missing = api_client.post(
        "/api/v1/cases",
        json={"transaction_id": "not-a-scored-transaction"},
        headers=bearer(admin_token),
    )
    assert missing.status_code == 404


def test_case_assignment_visibility_claim_and_append_only_notes(api_client):
    _, admin_token = create_user(api_client, "case-owner@example.com", "admin")
    analyst_id, analyst_token = create_user(api_client, "case-analyst@example.com", "analyst")
    other_analyst_id, other_analyst_token = create_user(
        api_client, "case-other@example.com", "analyst"
    )
    score_transaction(api_client, admin_token, "case-tx-assignment-001")
    created = create_case(api_client, admin_token, "case-tx-assignment-001")
    case_id = created["case"]["id"]

    assigned = api_client.patch(
        f"/api/v1/cases/{case_id}/assignment",
        json={"assigned_to_user_id": analyst_id},
        headers=bearer(admin_token),
    )
    assert assigned.status_code == 200
    assert assigned.json()["assigned_to_user_id"] == analyst_id
    assert assigned.json()["assigned_to_name"] == "Analyst User"

    visible = api_client.get("/api/v1/cases", headers=bearer(analyst_token))
    assert visible.status_code == 200
    assert visible.json()["total"] == 1

    hidden = api_client.get(
        f"/api/v1/cases/{case_id}",
        headers=bearer(other_analyst_token),
    )
    assert hidden.status_code == 404

    forbidden_reassign = api_client.patch(
        f"/api/v1/cases/{case_id}/assignment",
        json={"assigned_to_user_id": other_analyst_id},
        headers=bearer(analyst_token),
    )
    assert forbidden_reassign.status_code == 403

    note = api_client.post(
        f"/api/v1/cases/{case_id}/notes",
        json={"note_type": "finding", "content": "Counterparty activity needs review."},
        headers=bearer(analyst_token),
    )
    assert note.status_code == 201
    assert note.json()["content"] == "Counterparty activity needs review."

    detail = api_client.get(
        f"/api/v1/cases/{case_id}",
        headers=bearer(analyst_token),
    )
    assert detail.status_code == 200
    assert len(detail.json()["notes"]) == 1
    note_events = [
        event for event in detail.json()["activity"] if event["action"] == "case.note_added"
    ]
    assert note_events
    assert "Counterparty activity needs review." not in str(note_events[0]["details"])


def test_case_lifecycle_requires_assignment_and_resolution_outcome(api_client):
    _, admin_token = create_user(api_client, "case-life-admin@example.com", "admin")
    analyst_id, analyst_token = create_user(
        api_client, "case-life-analyst@example.com", "analyst"
    )
    score_transaction(api_client, admin_token, "case-tx-lifecycle-001")
    created = create_case(api_client, admin_token, "case-tx-lifecycle-001")
    case_id = created["case"]["id"]

    assigned = api_client.patch(
        f"/api/v1/cases/{case_id}/assignment",
        json={"assigned_to_user_id": analyst_id},
        headers=bearer(admin_token),
    )
    assert assigned.status_code == 200

    start = api_client.patch(
        f"/api/v1/cases/{case_id}/status",
        json={"status": "in_progress"},
        headers=bearer(analyst_token),
    )
    assert start.status_code == 200
    assert start.json()["status"] == "in_progress"

    missing_outcome = api_client.patch(
        f"/api/v1/cases/{case_id}/status",
        json={"status": "resolved"},
        headers=bearer(analyst_token),
    )
    assert missing_outcome.status_code == 422

    resolved = api_client.patch(
        f"/api/v1/cases/{case_id}/status",
        json={"status": "resolved", "resolution_outcome": "false_positive"},
        headers=bearer(analyst_token),
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolution_outcome"] == "false_positive"
    assert resolved.json()["resolved_at"] is not None

    note_after_close = api_client.post(
        f"/api/v1/cases/{case_id}/notes",
        json={"note_type": "comment", "content": "This should not be accepted."},
        headers=bearer(analyst_token),
    )
    assert note_after_close.status_code == 409

    analyst_reopen = api_client.patch(
        f"/api/v1/cases/{case_id}/status",
        json={"status": "in_progress"},
        headers=bearer(analyst_token),
    )
    assert analyst_reopen.status_code == 409

    admin_reopen = api_client.patch(
        f"/api/v1/cases/{case_id}/status",
        json={"status": "in_progress"},
        headers=bearer(admin_token),
    )
    assert admin_reopen.status_code == 200
    assert admin_reopen.json()["status"] == "in_progress"
    assert admin_reopen.json()["resolution_outcome"] is None
    assert admin_reopen.json()["resolved_at"] is None


def test_viewer_cannot_read_or_create_investigation_cases(api_client):
    _, admin_token = create_user(api_client, "case-rbac-admin@example.com", "admin")
    score_transaction(api_client, admin_token, "case-tx-rbac-001")
    created = create_case(api_client, admin_token, "case-tx-rbac-001")
    _, viewer_token = create_user(api_client, "case-viewer@example.com", "viewer")

    listing = api_client.get("/api/v1/cases", headers=bearer(viewer_token))
    detail = api_client.get(
        f"/api/v1/cases/{created['case']['id']}",
        headers=bearer(viewer_token),
    )
    create_attempt = api_client.post(
        "/api/v1/cases",
        json={"transaction_id": "case-tx-rbac-001"},
        headers=bearer(viewer_token),
    )
    assert listing.status_code == 403
    assert detail.status_code == 403
    assert create_attempt.status_code == 403


def test_admin_cannot_assign_case_to_viewer_account(api_client):
    _, admin_token = create_user(api_client, "case-assign-admin@example.com", "admin")
    viewer_id, _ = create_user(api_client, "case-assign-viewer@example.com", "viewer")
    score_transaction(api_client, admin_token, "case-tx-assign-role-001")
    created = create_case(api_client, admin_token, "case-tx-assign-role-001")

    response = api_client.patch(
        f"/api/v1/cases/{created['case']['id']}/assignment",
        json={"assigned_to_user_id": viewer_id},
        headers=bearer(admin_token),
    )
    assert response.status_code == 422

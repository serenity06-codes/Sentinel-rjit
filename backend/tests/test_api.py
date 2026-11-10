"""End-to-end tests for the public, admin, and legacy APIs."""

from __future__ import annotations

import re

from app import create_app


TRACKING_PATTERN = re.compile(r"^RJIT-\d{4}-[A-F0-9]{8}$")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def test_health_and_catalog(client):
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.get_json()["data"]["status"] == "ok"

    categories = client.get("/api/v1/categories")
    assert categories.status_code == 200
    data = categories.get_json()["data"]
    slugs = {category["slug"] for category in data["categories"]}
    assert {"hostel", "academics", "safety", "sanitation", "food"} <= slugs
    assert data["statuses"][0] == "Pending"
    assert data["priorities"] == ["Low", "Medium", "High"]


def test_submit_and_track_complaint(client, make_complaint, admin_headers):
    result = make_complaint(name="Asha Verma", anonymous=False, priority="Low")
    complaint = result["complaint"]

    assert TRACKING_PATTERN.match(complaint["tracking_id"])
    assert complaint["status"] == "Pending"
    assert complaint["name"] == "Asha Verma"
    assert complaint["is_anonymous"] is False
    # Safety's default priority is High, but hostel with an explicit Low stays Low.
    assert complaint["priority"] == "Low"
    assert complaint["category"]["department"] == "Estate & Maintenance"
    assert complaint["available_transitions"] == [
        "Acknowledged",
        "In Progress",
        "Resolved",
        "Rejected",
    ]
    assert result["remaining"] == 2

    tracked = client.get(f"/api/v1/complaints/{complaint['tracking_id'].lower()}")
    assert tracked.status_code == 200
    tracked_data = tracked.get_json()["data"]
    assert tracked_data["tracking_id"] == complaint["tracking_id"]
    assert tracked_data["name"] == "Anonymous"
    assert [entry["status"] for entry in tracked_data["history"]] == ["Pending"]

    # The response team can still see who submitted a named complaint.
    admin_detail = client.get(
        f"/api/v1/admin/complaints/{complaint['tracking_id']}", headers=admin_headers
    ).get_json()["data"]
    assert admin_detail["name"] == "Asha Verma"


def test_submit_defaults_to_anonymous(client):
    response = client.post(
        "/api/v1/complaints",
        json={
            "category": "it",
            "complaint": "The campus Wi-Fi keeps dropping in the library reading room.",
        },
        headers={"X-Forwarded-For": "198.51.100.11"},
    )
    assert response.status_code == 201
    complaint = response.get_json()["data"]["complaint"]
    assert complaint["is_anonymous"] is True
    assert complaint["name"] == "Anonymous"
    assert complaint["priority"] == "Medium"


def test_submission_validation(client):
    missing_category = client.post(
        "/api/v1/complaints",
        json={"complaint": "A long enough description of the issue."},
    )
    assert missing_category.status_code == 422
    assert missing_category.get_json()["error"]["details"]["field"] == "category"

    short_description = client.post(
        "/api/v1/complaints",
        json={"category": "hostel", "complaint": "broken"},
    )
    assert short_description.status_code == 422

    named_without_name = client.post(
        "/api/v1/complaints",
        json={
            "category": "hostel",
            "complaint": "A long enough description of the issue.",
            "anonymous": False,
        },
    )
    assert named_without_name.status_code == 422
    assert named_without_name.get_json()["error"]["details"]["field"] == "name"

    not_json = client.post("/api/v1/complaints", data="hello", content_type="text/plain")
    assert not_json.status_code == 400


def test_unknown_tracking_id(client):
    response = client.get("/api/v1/complaints/RJIT-2026-NOTREAL1")
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "not_found"


def test_monthly_rate_limit(client):
    headers = {"X-Forwarded-For": "203.0.113.7"}
    for index in range(3):
        response = client.post(
            "/api/v1/complaints",
            json={
                "category": "food",
                "complaint": f"Mess dinner quality issue number {index} with undercooked food.",
            },
            headers=headers,
        )
        assert response.status_code == 201, response.get_json()

    blocked = client.post(
        "/api/v1/complaints",
        json={
            "category": "food",
            "complaint": "One more complaint that should be blocked by the monthly limit.",
        },
        headers=headers,
    )
    assert blocked.status_code == 429
    error = blocked.get_json()["error"]
    assert error["code"] == "rate_limited"
    assert error["details"]["limit"] == 3


def test_feedback_linking(client, make_complaint):
    tracking_id = make_complaint()["complaint"]["tracking_id"]

    created = client.post(
        "/api/v1/feedback",
        json={
            "rating": "good",
            "message": "The repair team came the next morning. Thank you!",
            "tracking_id": tracking_id,
            "name": "Rahul",
        },
    )
    assert created.status_code == 201
    item = created.get_json()["data"]
    assert item["rating"] == 4
    assert item["tracking_id"] == tracking_id

    tracked = client.get(f"/api/v1/complaints/{tracking_id}").get_json()["data"]
    assert tracked["feedback"]["rating"] == 4
    assert "repair team" in tracked["feedback"]["message"]

    missing = client.post(
        "/api/v1/feedback",
        json={"rating": 5, "message": "Great work", "tracking_id": "RJIT-2026-MISSING1"},
    )
    assert missing.status_code == 404

    invalid_rating = client.post(
        "/api/v1/feedback",
        json={"rating": 9, "message": "Great work"},
    )
    assert invalid_rating.status_code == 422


def test_public_stats(client, make_complaint):
    make_complaint()
    make_complaint(category="safety", complaint="A corridor light is out and the area feels unsafe at night.")

    response = client.get("/api/v1/stats")
    assert response.status_code == 200
    stats = response.get_json()["data"]
    assert stats["total_complaints"] == 2
    assert stats["open"] == 2
    assert stats["resolved"] == 0
    assert stats["categories"] == 8
    assert len(stats["trend"]) == 7
    assert stats["feedback"]["count"] == 0


# ---------------------------------------------------------------------------
# Admin API
# ---------------------------------------------------------------------------


def test_admin_authentication(client, admin_headers):
    missing = client.get("/api/v1/admin/complaints")
    assert missing.status_code == 401
    assert missing.get_json()["error"]["code"] == "unauthorized"

    denied = client.post("/api/v1/admin/session", json={"token": "wrong-token"})
    assert denied.status_code == 401

    accepted = client.post("/api/v1/admin/session", json={"token": "test-admin-token"})
    assert accepted.status_code == 200
    assert accepted.get_json()["data"]["authenticated"] is True

    header_auth = client.get("/api/v1/admin/session", headers={"X-Admin-Token": "test-admin-token"})
    assert header_auth.status_code == 200
    assert client.get("/api/v1/admin/stats", headers=admin_headers).status_code == 200


def test_status_workflow_and_history(client, make_complaint, admin_headers):
    tracking_id = make_complaint()["complaint"]["tracking_id"]

    invalid = client.patch(
        f"/api/v1/admin/complaints/{tracking_id}",
        json={"status": "Resolved"},
        headers=admin_headers,
    )
    # Pending -> Resolved is allowed by the transition map.
    assert invalid.status_code == 200

    reopened = client.patch(
        f"/api/v1/admin/complaints/{tracking_id}",
        json={"status": "Acknowledged"},
        headers=admin_headers,
    )
    assert reopened.status_code == 409
    assert reopened.get_json()["error"]["code"] == "invalid_transition"

    second = make_complaint(category="academics")
    second_id = second["complaint"]["tracking_id"]
    for status, note in [
        ("Acknowledged", "Assigned to the academic office."),
        ("In Progress", "Meeting scheduled with the department."),
        ("Resolved", "Timetable corrected."),
    ]:
        response = client.patch(
            f"/api/v1/admin/complaints/{second_id}",
            json={"status": status, "note": note},
            headers=admin_headers,
        )
        assert response.status_code == 200, response.get_json()
        assert response.get_json()["data"]["status"] == status

    detail = client.get(
        f"/api/v1/admin/complaints/{second_id}", headers=admin_headers
    ).get_json()["data"]
    assert detail["resolved_at"]
    assert [entry["status"] for entry in detail["history"]] == [
        "Pending",
        "Acknowledged",
        "In Progress",
        "Resolved",
    ]
    assert detail["available_transitions"] == ["Reopened"]

    unknown = client.patch(
        "/api/v1/admin/complaints/RJIT-2026-NOTREAL1",
        json={"status": "Acknowledged"},
        headers=admin_headers,
    )
    assert unknown.status_code == 404

    bad_status = client.patch(
        f"/api/v1/admin/complaints/{second_id}",
        json={"status": "Closed"},
        headers=admin_headers,
    )
    assert bad_status.status_code == 422


def test_admin_filtering_and_feedback(client, make_complaint, admin_headers):
    make_complaint(category="hostel")
    make_complaint(category="food", complaint="The mess served cold food three days in a row this week.")
    tracking_id = make_complaint(category="safety")["complaint"]["tracking_id"]

    filtered = client.get(
        "/api/v1/admin/complaints?status=open&category=hostel",
        headers=admin_headers,
    )
    assert filtered.status_code == 200
    assert filtered.get_json()["meta"]["total"] == 1
    assert filtered.get_json()["data"][0]["category"]["slug"] == "hostel"

    searched = client.get(
        f"/api/v1/admin/complaints?q={tracking_id[-5:]}",
        headers=admin_headers,
    )
    assert searched.get_json()["meta"]["total"] == 1

    prioritized = client.get("/api/v1/admin/complaints?sort=priority", headers=admin_headers)
    priorities = [item["priority"] for item in prioritized.get_json()["data"]]
    assert priorities == sorted(priorities, key=lambda value: {"High": 0, "Medium": 1, "Low": 2}[value])

    client.post(
        "/api/v1/feedback",
        json={"rating": 5, "message": "Very quick and polite response.", "tracking_id": tracking_id},
    )
    feedback = client.get("/api/v1/admin/feedback", headers=admin_headers)
    assert feedback.status_code == 200
    assert feedback.get_json()["meta"]["total"] == 1
    assert feedback.get_json()["data"][0]["tracking_id"] == tracking_id

    bad_filter = client.get("/api/v1/admin/complaints?status=Nope", headers=admin_headers)
    assert bad_filter.status_code == 422


def test_admin_stats_and_csv_export(client, make_complaint, admin_headers):
    tracking_id = make_complaint()["complaint"]["tracking_id"]
    client.patch(
        f"/api/v1/admin/complaints/{tracking_id}",
        json={"status": "Resolved", "note": "Fixed."},
        headers=admin_headers,
    )

    stats = client.get("/api/v1/admin/stats", headers=admin_headers).get_json()["data"]
    assert stats["totals"]["all"] == 1
    assert stats["totals"]["resolved"] == 1
    assert stats["totals"]["open"] == 0
    assert stats["resolution_rate"] == 100.0
    assert len(stats["trend"]) == 14
    assert stats["by_category"]

    export = client.get("/api/v1/admin/export.csv", headers=admin_headers)
    assert export.status_code == 200
    assert "text/csv" in export.content_type
    assert "attachment" in export.headers["Content-Disposition"]
    text = export.data.decode("utf-8-sig")
    assert "Tracking ID" in text
    assert tracking_id in text

    unauthorized = client.get("/api/v1/admin/export.csv")
    assert unauthorized.status_code == 401


# ---------------------------------------------------------------------------
# Legacy compatibility and persistence
# ---------------------------------------------------------------------------


def test_legacy_endpoints(client, admin_headers):
    submitted = client.post(
        "/submit",
        json={
            "category": "Hostel & Infrastructure",
            "complaint": "The corridor lights on the ground floor are not working at night.",
        },
        headers={"X-Forwarded-For": "198.51.100.44"},
    )
    assert submitted.status_code == 200
    body = submitted.get_json()
    tracking_id = body["data"]["tracking_id"]
    assert TRACKING_PATTERN.match(tracking_id)
    assert submitted.headers["Deprecation"] == "true"

    tracked = client.get(f"/track/{tracking_id}")
    assert tracked.status_code == 200
    assert tracked.get_json()["data"]["tracking_id"] == tracking_id

    listed = client.get("/complaints", headers=admin_headers)
    assert listed.status_code == 200
    assert listed.get_json()["meta"]["total"] == 1

    status = client.post(
        f"/update-status/{tracking_id}",
        json={"status": "Acknowledged", "note": "Caretaker informed."},
        headers=admin_headers,
    )
    assert status.status_code == 200
    assert status.get_json()["data"]["status"] == "Acknowledged"

    legacy_feedback = client.post("/feedback", json={"rating": "average", "message": "Okay"})
    assert legacy_feedback.status_code == 200
    assert legacy_feedback.get_json()["data"]["feedback"]["rating"] == 3

    feedback_list = client.get("/feedbacks", headers=admin_headers)
    assert feedback_list.status_code == 200
    assert feedback_list.get_json()["meta"]["total"] == 1


def test_data_survives_a_restart(tmp_path):
    database_path = str(tmp_path / "persistent.db")
    config = {
        "TESTING": True,
        "DATABASE_PATH": database_path,
        "ADMIN_TOKEN": "token",
        "MONTHLY_COMPLAINT_LIMIT": 3,
    }

    first_app = create_app(config)
    with first_app.test_client() as first_client:
        response = first_client.post(
            "/api/v1/complaints",
            json={
                "category": "transport",
                "complaint": "The 8am bus has skipped the main gate stop twice this week.",
            },
        )
        assert response.status_code == 201
        tracking_id = response.get_json()["data"]["complaint"]["tracking_id"]

    second_app = create_app(config)
    with second_app.test_client() as second_client:
        persisted = second_client.get(f"/api/v1/complaints/{tracking_id}")
        assert persisted.status_code == 200
        assert persisted.get_json()["data"]["complaint"].startswith("The 8am bus")


def test_forwarded_header_is_ignored_without_trust(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "proxy.db"),
            "ADMIN_TOKEN": "token",
            "MONTHLY_COMPLAINT_LIMIT": 1,
            "TRUST_PROXY": False,
        }
    )
    with application.test_client() as proxy_client:
        first = proxy_client.post(
            "/api/v1/complaints",
            json={"category": "it", "complaint": "The lab printer is offline and needs attention."},
            headers={"X-Forwarded-For": "203.0.113.1"},
        )
        assert first.status_code == 201

        # A spoofed header cannot reset the rate limit when proxies are untrusted.
        second = proxy_client.post(
            "/api/v1/complaints",
            json={"category": "it", "complaint": "A second complaint from the same real client."},
            headers={"X-Forwarded-For": "203.0.113.2"},
        )
        assert second.status_code == 429


def test_security_headers_and_frontend_fallback(client):
    response = client.get("/api/v1/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"

    # With SERVE_FRONTEND=false the root becomes a small API index.
    root = client.get("/")
    assert root.status_code == 200
    assert root.get_json()["data"]["api"] == "/api/v1"

    unknown = client.get("/api/v1/does-not-exist")
    assert unknown.status_code == 404
    assert unknown.get_json()["success"] is False

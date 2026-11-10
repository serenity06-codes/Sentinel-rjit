"""Test fixtures and import path setup."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "test.db"),
            "ADMIN_TOKEN": "test-admin-token",
            "MONTHLY_COMPLAINT_LIMIT": 3,
            "IP_HASH_SALT": "test-salt",
            "TRUST_PROXY": True,
            "SERVE_FRONTEND": False,
            "ALLOWED_ORIGINS": "*",
        }
    )
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin_headers():
    return {"Authorization": "Bearer test-admin-token"}


@pytest.fixture()
def make_complaint(client):
    def _make(**overrides):
        payload = {
            "category": "hostel",
            "complaint": "The water cooler on the second floor has been leaking since Monday.",
            "location": "Hostel B, second floor",
            "priority": "Medium",
            "anonymous": True,
        }
        payload.update(overrides)
        response = client.post(
            "/api/v1/complaints",
            json=payload,
            headers={"X-Forwarded-For": "198.51.100.10"},
        )
        assert response.status_code == 201, response.get_json()
        return response.get_json()["data"]

    return _make

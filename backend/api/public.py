"""Public, student-facing API endpoints."""

from __future__ import annotations

from flask import Blueprint, request

from catalog import CATEGORIES, CATEGORY_ORDER, PRIORITIES, STATUSES, STATUS_META
from security import client_ip
from services import create_complaint, create_feedback, get_complaint, public_stats
from utils import response, utc_now

bp = Blueprint("public", __name__, url_prefix="/api/v1")


@bp.get("")
@bp.get("/")
def api_index():
    return response(
        {
            "name": "RJIT Sentinel API",
            "version": "v1",
            "documentation": "See README.md",
            "endpoints": {
                "health": "/api/v1/health",
                "categories": "/api/v1/categories",
                "stats": "/api/v1/stats",
                "submit": "POST /api/v1/complaints",
                "track": "/api/v1/complaints/<tracking_id>",
                "feedback": "POST /api/v1/feedback",
            },
        }
    )


@bp.get("/health")
def health():
    return response(
        {"status": "ok", "service": "rjit-sentinel", "time": utc_now()},
        message="Service is healthy.",
    )


@bp.get("/categories")
def categories():
    return response(
        {
            "categories": [CATEGORIES[slug] for slug in CATEGORY_ORDER],
            "priorities": PRIORITIES,
            "statuses": STATUSES,
            "status_meta": STATUS_META,
        }
    )


@bp.get("/stats")
def stats():
    return response(public_stats())


@bp.post("/complaints")
def submit():
    payload = request.get_json(silent=True)
    result = create_complaint(payload, client_ip())
    return response(
        result,
        message="Complaint submitted successfully.",
        status=201,
    )


@bp.get("/complaints/<tracking_id>")
def track(tracking_id: str):
    return response(get_complaint(tracking_id, include_history=True, public=True))


@bp.post("/feedback")
def feedback():
    payload = request.get_json(silent=True)
    item = create_feedback(payload)
    return response(
        item,
        message="Thank you for your feedback.",
        status=201,
    )

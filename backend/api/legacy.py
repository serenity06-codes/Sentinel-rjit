"""Backwards-compatible aliases for the original beginner API.

The old frontend used these paths. They keep working, but responses are marked
deprecated so clients can migrate to /api/v1.
"""

from __future__ import annotations

from flask import Blueprint, request

from security import client_ip, require_admin
from services import (
    create_complaint,
    create_feedback,
    get_complaint,
    list_complaints,
    list_feedback,
    update_status,
)
from utils import response

bp = Blueprint("legacy", __name__)


@bp.after_request
def mark_deprecated(response_obj):
    response_obj.headers["Deprecation"] = "true"
    response_obj.headers["Link"] = '</api/v1>; rel="successor-version"'
    return response_obj


@bp.post("/submit")
def submit():
    result = create_complaint(request.get_json(silent=True), client_ip())
    return response(
        {
            "message": "Complaint submitted successfully",
            "tracking_id": result["complaint"]["tracking_id"],
            "remaining": result["remaining"],
        }
    )


@bp.get("/track/<tracking_id>")
def track(tracking_id: str):
    item = get_complaint(tracking_id, include_history=True, public=True)
    return response(item)


@bp.get("/complaints")
@require_admin
def complaints():
    items, meta = list_complaints(request.args, include_history=False)
    return response(items, meta=meta)


@bp.post("/update-status/<tracking_id>")
@require_admin
def update(tracking_id: str):
    payload = request.get_json(silent=True) or {}
    item = update_status(tracking_id, str(payload.get("status", "")).strip(), payload.get("note"))
    return response(item, message="Status updated successfully")


@bp.post("/feedback")
def feedback():
    item = create_feedback(request.get_json(silent=True))
    return response({"message": "Feedback submitted successfully", "feedback": item})


@bp.get("/feedbacks")
@require_admin
def feedback_list():
    items, meta = list_feedback(request.args)
    return response(items, meta=meta)

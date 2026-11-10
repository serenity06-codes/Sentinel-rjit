"""Admin API endpoints. Every route here requires a bearer token."""

from __future__ import annotations

import csv
import hmac
import io
from datetime import datetime, timezone

from flask import Blueprint, Response, current_app, request

from security import _extract_token, require_admin
from services import (
    admin_stats,
    export_rows,
    get_complaint,
    list_complaints,
    list_feedback,
    update_status,
)
from utils import ApiError, response, utc_now

bp = Blueprint("admin", __name__, url_prefix="/api/v1/admin")


@bp.post("/session")
def create_session():
    payload = request.get_json(silent=True) or {}
    supplied = str(payload.get("token") or _extract_token() or "").strip()
    expected = current_app.config.get("ADMIN_TOKEN", "")
    if not expected or not supplied or not hmac.compare_digest(supplied, expected):
        raise ApiError("Invalid admin token.", 401, "unauthorized")
    return response(
        {"authenticated": True, "role": "admin", "issued_at": utc_now()},
        message="Admin session verified.",
    )


@bp.get("/complaints")
@require_admin
def complaints():
    include_history = str(request.args.get("history", "")).lower() in {"1", "true", "yes"}
    items, meta = list_complaints(request.args, include_history=include_history)
    return response(items, meta=meta)


@bp.get("/complaints/<tracking_id>")
@require_admin
def complaint_detail(tracking_id: str):
    return response(get_complaint(tracking_id, include_history=True))


@bp.patch("/complaints/<tracking_id>")
@require_admin
def update_complaint(tracking_id: str):
    payload = request.get_json(silent=True) or {}
    status = payload.get("status")
    note = payload.get("note")
    if not isinstance(status, str):
        raise ApiError("A status is required.", 422, "validation_error", {"field": "status"})
    item = update_status(tracking_id, status.strip(), note)
    return response(item, message=f"Complaint moved to {item['status']}.")


# Compatibility with the original endpoint name.
@bp.post("/complaints/<tracking_id>/status")
@require_admin
def update_complaint_status(tracking_id: str):
    return update_complaint(tracking_id)


@bp.get("/stats")
@require_admin
def stats():
    return response(admin_stats())


@bp.get("/feedback")
@require_admin
def feedback():
    items, meta = list_feedback(request.args)
    return response(items, meta=meta)


@bp.get("/export.csv")
@require_admin
def export_csv():
    rows = export_rows(request.args)
    buffer = io.StringIO(newline="")
    fieldnames = list(rows[0].keys()) if rows else [
        "Tracking ID",
        "Name",
        "Category",
        "Department",
        "Location",
        "Complaint",
        "Status",
        "Priority",
        "Created At",
        "Updated At",
        "Resolved At",
    ]
    writer = csv.DictWriter(buffer, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

    # The BOM helps Excel detect UTF-8 correctly.
    body = "\ufeff" + buffer.getvalue()
    filename = f"rjit-complaints-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M')}.csv"
    return Response(
        body,
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@bp.get("/session")
@require_admin
def session_info():
    return response({"authenticated": True, "role": "admin", "checked_at": utc_now()})

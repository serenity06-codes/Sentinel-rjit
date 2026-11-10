"""Business logic for complaints, feedback, and analytics.

Routes stay thin; this module owns validation, persistence, and serialization.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from flask import current_app

from catalog import (
    CATEGORIES,
    CATEGORY_ORDER,
    OPEN_STATUSES,
    PRIORITIES,
    STATUSES,
    STATUS_META,
    get_category,
    max_priority,
    next_statuses,
)
from database import get_db
from security import hash_ip
from utils import (
    ApiError,
    clean_text,
    pagination,
    pagination_meta,
    parse_bool,
    parse_int,
    utc_now,
)

SORT_OPTIONS = {
    "newest": "COALESCE(created_at, date) DESC",
    "oldest": "COALESCE(created_at, date) ASC",
    "updated": "COALESCE(updated_at, created_at, date) DESC",
    "priority": (
        "CASE priority WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END ASC, "
        "COALESCE(created_at, date) DESC"
    ),
    "status": "status ASC, COALESCE(created_at, date) DESC",
}

LEGACY_RATINGS = {
    "excellent": 5,
    "very good": 5,
    "good": 4,
    "average": 3,
    "poor": 2,
    "very poor": 1,
}


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------

def _parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except ValueError:
        return None


def _sla_info(created_at: str, category: dict, status: str) -> dict:
    created = _parse_timestamp(created_at) or datetime.now(timezone.utc)
    due = created + timedelta(hours=category["sla_hours"])
    overdue = status in OPEN_STATUSES and datetime.now(timezone.utc) > due
    return {
        "hours": category["sla_hours"],
        "due_at": due.isoformat().replace("+00:00", "Z"),
        "overdue": overdue,
    }


def _serialize_history(rows: list) -> list[dict]:
    history = []
    for row in rows:
        data = dict(row)
        old_status = data.get("old_status")
        new_status = data.get("new_status")
        if not old_status and new_status == "Pending":
            label = "Complaint submitted"
        elif old_status:
            label = f"Moved to {new_status}"
        else:
            label = new_status
        note = data.get("note")
        if note and label and note.strip().lower() == label.strip().lower():
            note = None
        history.append(
            {
                "status": new_status,
                "previous_status": old_status,
                "label": label,
                "note": note,
                "changed_by": data.get("changed_by"),
                "tone": STATUS_META.get(new_status, {}).get("tone", "neutral"),
                "created_at": data.get("created_at"),
            }
        )
    return history


def _serialize_feedback(row, *, include_name: bool = True) -> dict:
    data = dict(row)
    item = {
        "id": data.get("id"),
        "tracking_id": data.get("linked_tracking") or data.get("tracking_id"),
        "rating": data.get("rating"),
        "message": data.get("message"),
        "created_at": data.get("created_at"),
    }
    if include_name:
        item["name"] = data.get("name") or "Anonymous"
    if data.get("linked_category"):
        category = get_category(data["linked_category"])
        item["category"] = category
        item["complaint_status"] = data.get("linked_status")
    return item


def serialize_complaint(
    row,
    history: list | None = None,
    feedback: dict | None = None,
    *,
    public: bool = False,
) -> dict:
    data = dict(row)
    category = get_category(data.get("category")) or get_category("other")
    status = data.get("status") or "Pending"
    created_at = data.get("created_at") or data.get("date") or utc_now()

    raw_name = (data.get("name") or "").strip()
    is_anonymous = data.get("is_anonymous")
    if is_anonymous is None:
        is_anonymous = raw_name.lower() in {"", "anonymous"}

    item = {
        "tracking_id": data.get("tracking_id"),
        # Public tracking never reveals a student's name, even if they chose to
        # share it with the response team on submission.
        "name": "Anonymous" if (public or is_anonymous) else (raw_name or "Anonymous"),
        "category": category,
        "complaint": data.get("complaint") or "",
        "location": data.get("location"),
        "status": status,
        "status_meta": STATUS_META.get(
            status, {"tone": "neutral", "description": "Status unavailable."}
        ),
        "priority": data.get("priority") or category["default_priority"],
        "is_anonymous": bool(is_anonymous),
        "created_at": created_at,
        "updated_at": data.get("updated_at") or created_at,
        "resolved_at": data.get("resolved_at"),
        "date": data.get("date") or created_at,
        "sla": _sla_info(created_at, category, status),
        "available_transitions": next_statuses(status),
    }
    if history is not None:
        item["history"] = _serialize_history(history)
    if feedback is not None:
        item["feedback"] = feedback
    return item


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------

def _get_row(db, tracking_id: str | None):
    if not tracking_id:
        return None
    return db.execute(
        "SELECT * FROM complaints WHERE UPPER(tracking_id) = ?",
        (tracking_id.strip().upper(),),
    ).fetchone()


def _history_for(db, complaint_id: int) -> list:
    return db.execute(
        "SELECT * FROM status_history WHERE complaint_id = ? ORDER BY created_at ASC, id ASC",
        (complaint_id,),
    ).fetchall()


def _latest_feedback_for(db, complaint_id: int) -> dict | None:
    row = db.execute(
        "SELECT * FROM feedback WHERE complaint_id = ? ORDER BY created_at DESC, id DESC LIMIT 1",
        (complaint_id,),
    ).fetchone()
    return _serialize_feedback(row, include_name=False) if row else None


def _new_tracking_id(db) -> str:
    year = datetime.now(timezone.utc).year
    for _ in range(12):
        candidate = f"RJIT-{year}-{secrets.token_hex(4).upper()}"
        if not db.execute(
            "SELECT 1 FROM complaints WHERE tracking_id = ?", (candidate,)
        ).fetchone():
            return candidate
    raise ApiError("Could not allocate a tracking ID. Please retry.", 500, "server_error")


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _match_status(raw: str) -> str:
    match = next((status for status in STATUSES if status.lower() == raw.lower()), None)
    if match is None:
        raise ApiError(
            f"Unknown status filter '{raw}'.",
            422,
            "validation_error",
            {"allowed": STATUSES},
        )
    return match


def _complaint_filters(args) -> tuple[list[str], list[Any]]:
    where: list[str] = []
    params: list[Any] = []

    raw_status = (args.get("status") or "").strip()
    if raw_status:
        expanded: list[str] = []
        for part in raw_status.split(","):
            key = part.strip()
            if not key:
                continue
            if key.lower() in {"all", "any"}:
                expanded = []
                break
            if key.lower() in {"open", "active"}:
                expanded.extend(OPEN_STATUSES)
            else:
                expanded.append(_match_status(key))
        if expanded:
            where.append(f"status IN ({','.join('?' for _ in expanded)})")
            params.extend(expanded)

    raw_category = (args.get("category") or "").strip()
    if raw_category:
        category = get_category(raw_category)
        if category is None:
            raise ApiError(
                f"Unknown category '{raw_category}'.",
                422,
                "validation_error",
                {"allowed": CATEGORY_ORDER},
            )
        where.append("category = ?")
        params.append(category["slug"])

    raw_priority = (args.get("priority") or "").strip()
    if raw_priority:
        priority = next((p for p in PRIORITIES if p.lower() == raw_priority.lower()), None)
        if priority is None:
            raise ApiError(
                f"Unknown priority '{raw_priority}'.",
                422,
                "validation_error",
                {"allowed": PRIORITIES},
            )
        where.append("priority = ?")
        params.append(priority)

    query = clean_text(args.get("q"), "Search", max_length=120)
    if query:
        like = f"%{_escape_like(query)}%"
        where.append(
            "(tracking_id LIKE ? ESCAPE '\\' OR name LIKE ? ESCAPE '\\' "
            "OR complaint LIKE ? ESCAPE '\\' OR location LIKE ? ESCAPE '\\')"
        )
        params.extend([like, like, like, like])

    return where, params


# ---------------------------------------------------------------------------
# Complaints
# ---------------------------------------------------------------------------

def create_complaint(payload: Any, ip: str) -> dict:
    if not isinstance(payload, dict):
        raise ApiError("Send a JSON object.", 400, "bad_request")

    category = get_category(payload.get("category"))
    if category is None:
        raise ApiError(
            "Choose a valid complaint category.",
            422,
            "validation_error",
            {"field": "category", "allowed": CATEGORY_ORDER},
        )

    description = clean_text(
        payload.get("complaint") or payload.get("description") or payload.get("message"),
        "Complaint",
        required=True,
        min_length=10,
        max_length=5000,
        multiline=True,
    )
    location = clean_text(payload.get("location"), "Location", max_length=120)
    supplied_name = clean_text(payload.get("name"), "Name", max_length=80)
    anonymous = parse_bool(payload.get("anonymous"), default=not bool(supplied_name))
    if not anonymous and not supplied_name:
        raise ApiError(
            "Enter your name or choose to submit anonymously.",
            422,
            "validation_error",
            {"field": "name"},
        )

    priority_raw = clean_text(payload.get("priority"), "Priority", max_length=20)
    if priority_raw:
        priority = next(
            (p for p in PRIORITIES if p.lower() == priority_raw.lower()), None
        )
        if priority is None:
            raise ApiError(
                "Choose a valid priority.",
                422,
                "validation_error",
                {"field": "priority", "allowed": PRIORITIES},
            )
    else:
        priority = category["default_priority"]
    priority = max_priority(priority, category.get("min_priority", "Low"))

    db = get_db()
    digest = hash_ip(ip)
    now = utc_now()
    month = now[:7]
    limit = int(current_app.config.get("MONTHLY_COMPLAINT_LIMIT", 3))

    try:
        db.execute("BEGIN IMMEDIATE")
        usage = db.execute(
            "SELECT id, count FROM ip_limits WHERE ip = ? AND month = ?", (digest, month)
        ).fetchone()
        used = int(usage["count"]) if usage else 0
        if limit > 0 and used >= limit:
            raise ApiError(
                "You have reached this month's complaint limit. Please contact the "
                "student welfare office if the matter is urgent.",
                429,
                "rate_limited",
                {"limit": limit, "used": used, "month": month},
            )

        tracking_id = _new_tracking_id(db)
        cursor = db.execute(
            """
            INSERT INTO complaints
                (tracking_id, name, category, department, complaint, location,
                 status, priority, is_anonymous, ip_hash, date, created_at,
                 updated_at, resolved_at)
            VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?, ?, ?, ?, NULL)
            """,
            (
                tracking_id,
                "Anonymous" if anonymous or not supplied_name else supplied_name,
                category["slug"],
                category["department"],
                description,
                location,
                priority,
                int(anonymous),
                digest,
                now,
                now,
                now,
            ),
        )
        complaint_id = cursor.lastrowid
        if usage:
            db.execute(
                "UPDATE ip_limits SET count = count + 1 WHERE id = ?", (usage["id"],)
            )
        else:
            db.execute(
                "INSERT INTO ip_limits (ip, month, count) VALUES (?, ?, 1)",
                (digest, month),
            )
        db.execute(
            """
            INSERT INTO status_history
                (complaint_id, old_status, new_status, note, changed_by, created_at)
            VALUES (?, NULL, 'Pending', 'Complaint submitted', 'student', ?)
            """,
            (complaint_id, now),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    row = _get_row(db, tracking_id)
    complaint = serialize_complaint(row)
    remaining = max(0, limit - (used + 1)) if limit > 0 else None
    return {
        "complaint": complaint,
        "remaining": remaining,
        "monthly_limit": limit if limit > 0 else None,
    }


def get_complaint(
    tracking_id: str,
    *,
    include_history: bool = True,
    public: bool = False,
) -> dict:
    db = get_db()
    row = _get_row(db, tracking_id)
    if row is None:
        raise ApiError("Tracking ID not found.", 404, "not_found", {"tracking_id": tracking_id})
    history = _history_for(db, row["id"]) if include_history else None
    feedback = _latest_feedback_for(db, row["id"])
    return serialize_complaint(row, history=history, feedback=feedback, public=public)


def list_complaints(args, *, include_history: bool = False) -> tuple[list[dict], dict]:
    db = get_db()
    page, per_page = pagination(args.get("page"), args.get("per_page"), 10)
    where, params = _complaint_filters(args)
    where_sql = f" WHERE {' AND '.join(where)}" if where else ""
    order_by = SORT_OPTIONS.get((args.get("sort") or "newest").lower(), SORT_OPTIONS["newest"])

    total = db.execute(
        f"SELECT COUNT(*) AS total FROM complaints{where_sql}", params
    ).fetchone()["total"]
    rows = db.execute(
        f"""
        SELECT * FROM complaints{where_sql}
        ORDER BY {order_by}
        LIMIT ? OFFSET ?
        """,
        (*params, per_page, (page - 1) * per_page),
    ).fetchall()

    items = []
    for row in rows:
        history = _history_for(db, row["id"]) if include_history else None
        items.append(serialize_complaint(row, history=history))

    return items, pagination_meta(page, per_page, int(total))


def export_rows(args) -> list[dict]:
    db = get_db()
    where, params = _complaint_filters(args)
    where_sql = f" WHERE {' AND '.join(where)}" if where else ""
    rows = db.execute(
        f"""
        SELECT * FROM complaints{where_sql}
        ORDER BY {SORT_OPTIONS['newest']}
        LIMIT 10000
        """,
        params,
    ).fetchall()

    output = []
    for row in rows:
        data = dict(row)
        category = get_category(data.get("category")) or get_category("other")
        output.append(
            {
                "Tracking ID": data.get("tracking_id"),
                "Name": "Anonymous"
                if data.get("is_anonymous")
                else (data.get("name") or "Anonymous"),
                "Category": category["label"],
                "Department": category["department"],
                "Location": data.get("location") or "",
                "Complaint": data.get("complaint") or "",
                "Status": data.get("status") or "Pending",
                "Priority": data.get("priority") or category["default_priority"],
                "Created At": data.get("created_at") or data.get("date") or "",
                "Updated At": data.get("updated_at") or "",
                "Resolved At": data.get("resolved_at") or "",
            }
        )
    return output


def update_status(tracking_id: str, new_status: str, note: str | None = None) -> dict:
    if new_status not in STATUSES:
        raise ApiError(
            "Choose a valid complaint status.",
            422,
            "validation_error",
            {"field": "status", "allowed": STATUSES},
        )
    note = clean_text(note, "Note", max_length=500)

    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        row = _get_row(db, tracking_id)
        if row is None:
            raise ApiError(
                "Complaint not found.", 404, "not_found", {"tracking_id": tracking_id}
            )
        old_status = row["status"] or "Pending"
        if old_status == new_status:
            raise ApiError(
                f"This complaint is already marked {new_status}.",
                409,
                "invalid_transition",
                {"status": old_status},
            )
        allowed = next_statuses(old_status)
        if new_status not in allowed:
            raise ApiError(
                f"Cannot move a complaint from {old_status} to {new_status}.",
                409,
                "invalid_transition",
                {"from": old_status, "to": new_status, "allowed": allowed},
            )

        now = utc_now()
        if new_status == "Resolved":
            resolved_at = now
        elif new_status == "Reopened":
            resolved_at = None
        else:
            resolved_at = row["resolved_at"]

        db.execute(
            """
            UPDATE complaints
            SET status = ?, updated_at = ?, resolved_at = ?
            WHERE id = ?
            """,
            (new_status, now, resolved_at, row["id"]),
        )
        db.execute(
            """
            INSERT INTO status_history
                (complaint_id, old_status, new_status, note, changed_by, created_at)
            VALUES (?, ?, ?, ?, 'admin', ?)
            """,
            (
                row["id"],
                old_status,
                new_status,
                note or f"Status changed to {new_status}.",
                now,
            ),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    return get_complaint(tracking_id, include_history=True)


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

def _parse_rating(value: Any) -> int:
    if isinstance(value, str) and value.strip().lower() in LEGACY_RATINGS:
        return LEGACY_RATINGS[value.strip().lower()]
    return parse_int(value, "rating", minimum=1, maximum=5)


def create_feedback(payload: Any) -> dict:
    if not isinstance(payload, dict):
        raise ApiError("Send a JSON object.", 400, "bad_request")

    rating = _parse_rating(payload.get("rating"))
    message = clean_text(
        payload.get("message") or payload.get("feedback"),
        "Feedback",
        required=True,
        min_length=3,
        max_length=1000,
        multiline=True,
    )
    name = clean_text(payload.get("name"), "Name", max_length=80)
    tracking_input = clean_text(payload.get("tracking_id"), "Tracking ID", max_length=40)

    db = get_db()
    complaint_id = None
    tracking_id = None
    if tracking_input:
        complaint = _get_row(db, tracking_input)
        if complaint is None:
            raise ApiError(
                "That tracking ID does not exist.",
                404,
                "not_found",
                {"tracking_id": tracking_input.upper()},
            )
        complaint_id = complaint["id"]
        tracking_id = complaint["tracking_id"]

    now = utc_now()
    try:
        cursor = db.execute(
            """
            INSERT INTO feedback
                (complaint_id, tracking_id, name, rating, message, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (complaint_id, tracking_id, name, rating, message, now),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    row = db.execute("SELECT * FROM feedback WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return _serialize_feedback(row, include_name=False)


def list_feedback(args) -> tuple[list[dict], dict]:
    db = get_db()
    page, per_page = pagination(args.get("page"), args.get("per_page"), 10)
    where: list[str] = []
    params: list[Any] = []
    query = clean_text(args.get("q"), "Search", max_length=120)
    if query:
        like = f"%{_escape_like(query)}%"
        where.append(
            "(f.message LIKE ? ESCAPE '\\' OR f.name LIKE ? ESCAPE '\\' "
            "OR c.tracking_id LIKE ? ESCAPE '\\')"
        )
        params.extend([like, like, like])
    where_sql = f" WHERE {' AND '.join(where)}" if where else ""

    total = db.execute(
        f"""
        SELECT COUNT(*) AS total
        FROM feedback f
        LEFT JOIN complaints c ON c.id = f.complaint_id
        {where_sql}
        """,
        params,
    ).fetchone()["total"]

    rows = db.execute(
        f"""
        SELECT f.*, c.tracking_id AS linked_tracking, c.category AS linked_category,
               c.status AS linked_status
        FROM feedback f
        LEFT JOIN complaints c ON c.id = f.complaint_id
        {where_sql}
        ORDER BY f.created_at DESC, f.id DESC
        LIMIT ? OFFSET ?
        """,
        (*params, per_page, (page - 1) * per_page),
    ).fetchall()

    items = [_serialize_feedback(row, include_name=True) for row in rows]
    return items, pagination_meta(page, per_page, int(total))


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

def _avg_resolution_hours(db) -> float:
    row = db.execute(
        """
        SELECT AVG((julianday(resolved_at) - julianday(created_at)) * 24) AS hours
        FROM complaints
        WHERE resolved_at IS NOT NULL AND created_at IS NOT NULL
        """
    ).fetchone()
    return round(float(row["hours"]), 1) if row and row["hours"] is not None else 0.0


def _feedback_stats(db) -> dict:
    row = db.execute(
        "SELECT COUNT(*) AS total, AVG(rating) AS average FROM feedback"
    ).fetchone()
    distribution = {str(score): 0 for score in range(1, 6)}
    for score_row in db.execute(
        "SELECT rating, COUNT(*) AS total FROM feedback GROUP BY rating"
    ).fetchall():
        distribution[str(score_row["rating"])] = int(score_row["total"])
    return {
        "count": int(row["total"]),
        "average": round(float(row["average"]), 2) if row["average"] is not None else 0.0,
        "distribution": distribution,
    }


def _trend(db, days: int) -> list[dict]:
    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=days - 1)
    rows = db.execute(
        """
        SELECT substr(created_at, 1, 10) AS day, COUNT(*) AS total
        FROM complaints
        WHERE created_at >= ?
        GROUP BY day
        """,
        (f"{start.isoformat()}T00:00:00Z",),
    ).fetchall()
    counts = {row["day"]: int(row["total"]) for row in rows}
    return [
        {
            "date": (start + timedelta(days=offset)).isoformat(),
            "label": (start + timedelta(days=offset)).strftime("%b %d"),
            "count": counts.get((start + timedelta(days=offset)).isoformat(), 0),
        }
        for offset in range(days)
    ]


def _sla_compliance(db) -> float:
    rows = db.execute(
        """
        SELECT category, created_at, resolved_at
        FROM complaints
        WHERE resolved_at IS NOT NULL AND created_at IS NOT NULL
        """
    ).fetchall()
    if not rows:
        return 0.0
    compliant = 0
    for row in rows:
        category = get_category(row["category"]) or get_category("other")
        created = _parse_timestamp(row["created_at"])
        resolved = _parse_timestamp(row["resolved_at"])
        if not created or not resolved:
            continue
        if (resolved - created) <= timedelta(hours=category["sla_hours"]):
            compliant += 1
    return round((compliant / len(rows)) * 100, 1)


def _overdue_count(db) -> int:
    rows = db.execute(
        "SELECT category, created_at, status FROM complaints WHERE status IN (?, ?, ?, ?)",
        tuple(OPEN_STATUSES),
    ).fetchall()
    count = 0
    for row in rows:
        category = get_category(row["category"]) or get_category("other")
        created = _parse_timestamp(row["created_at"])
        if created and datetime.now(timezone.utc) > created + timedelta(hours=category["sla_hours"]):
            count += 1
    return count


def public_stats() -> dict:
    db = get_db()
    total = int(db.execute("SELECT COUNT(*) AS n FROM complaints").fetchone()["n"])
    resolved = int(
        db.execute("SELECT COUNT(*) AS n FROM complaints WHERE status = 'Resolved'").fetchone()["n"]
    )
    open_count = int(
        db.execute(
            "SELECT COUNT(*) AS n FROM complaints WHERE status IN (?, ?, ?, ?)",
            tuple(OPEN_STATUSES),
        ).fetchone()["n"]
    )
    feedback = _feedback_stats(db)
    last_30 = db.execute(
        "SELECT COUNT(*) AS n FROM complaints WHERE created_at >= ?",
        ((datetime.now(timezone.utc) - timedelta(days=30)).isoformat().replace("+00:00", "Z"),),
    ).fetchone()["n"]
    return {
        "total_complaints": total,
        "resolved": resolved,
        "open": open_count,
        "resolution_rate": round((resolved / total) * 100, 1) if total else 0.0,
        "avg_resolution_hours": _avg_resolution_hours(db),
        "feedback": feedback,
        "last_30_days": int(last_30),
        "categories": len(CATEGORIES),
        "trend": _trend(db, 7),
        "generated_at": utc_now(),
    }


def admin_stats() -> dict:
    db = get_db()
    status_counts = {status: 0 for status in STATUSES}
    for row in db.execute(
        "SELECT status, COUNT(*) AS total FROM complaints GROUP BY status"
    ).fetchall():
        status_counts[row["status"]] = int(row["total"])

    priority_counts = {priority: 0 for priority in PRIORITIES}
    for row in db.execute(
        "SELECT priority, COUNT(*) AS total FROM complaints GROUP BY priority"
    ).fetchall():
        priority_counts[row["priority"]] = int(row["total"])

    total = sum(status_counts.values())
    resolved = status_counts.get("Resolved", 0)
    rejected = status_counts.get("Rejected", 0)
    open_count = sum(status_counts.get(status, 0) for status in OPEN_STATUSES)
    today = datetime.now(timezone.utc).date().isoformat()

    by_category = []
    for slug in CATEGORY_ORDER:
        category = CATEGORIES[slug]
        count = int(
            db.execute("SELECT COUNT(*) AS n FROM complaints WHERE category = ?", (slug,)).fetchone()["n"]
        )
        open_for_category = int(
            db.execute(
                "SELECT COUNT(*) AS n FROM complaints WHERE category = ? AND status IN (?, ?, ?, ?)",
                (slug, *sorted(OPEN_STATUSES)),
            ).fetchone()["n"]
        )
        by_category.append(
            {
                "slug": slug,
                "label": category["label"],
                "short_label": category["short_label"],
                "department": category["department"],
                "icon": category["icon"],
                "sla_hours": category["sla_hours"],
                "count": count,
                "open": open_for_category,
            }
        )

    recent_rows = db.execute(
        "SELECT * FROM complaints ORDER BY COALESCE(created_at, date) DESC LIMIT 6"
    ).fetchall()

    return {
        "totals": {
            "all": total,
            "open": open_count,
            "resolved": resolved,
            "rejected": rejected,
            "pending": status_counts.get("Pending", 0),
            "acknowledged": status_counts.get("Acknowledged", 0),
            "in_progress": status_counts.get("In Progress", 0),
            "reopened": status_counts.get("Reopened", 0),
            "today": int(
                db.execute(
                    "SELECT COUNT(*) AS n FROM complaints WHERE substr(created_at, 1, 10) = ?",
                    (today,),
                ).fetchone()["n"]
            ),
            "overdue": _overdue_count(db),
        },
        "resolution_rate": round((resolved / total) * 100, 1) if total else 0.0,
        "avg_resolution_hours": _avg_resolution_hours(db),
        "sla_compliance": _sla_compliance(db),
        "by_status": status_counts,
        "by_priority": priority_counts,
        "by_category": by_category,
        "trend": _trend(db, 14),
        "feedback": _feedback_stats(db),
        "recent": [serialize_complaint(row) for row in recent_rows],
        "generated_at": utc_now(),
    }

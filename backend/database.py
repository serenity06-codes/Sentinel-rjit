"""SQLite connection handling, schema creation, and lightweight migrations."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from flask import current_app, g

from catalog import get_category
from security import hash_ip
from utils import utc_now

SCHEMA = """
CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tracking_id TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL DEFAULT 'Anonymous',
    category TEXT NOT NULL,
    department TEXT,
    complaint TEXT NOT NULL,
    location TEXT,
    status TEXT NOT NULL DEFAULT 'Pending',
    priority TEXT NOT NULL DEFAULT 'Medium',
    is_anonymous INTEGER NOT NULL DEFAULT 1,
    ip_hash TEXT,
    date TEXT,
    created_at TEXT,
    updated_at TEXT,
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS status_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER NOT NULL,
    old_status TEXT,
    new_status TEXT NOT NULL,
    note TEXT,
    changed_by TEXT NOT NULL DEFAULT 'system',
    created_at TEXT NOT NULL,
    FOREIGN KEY (complaint_id) REFERENCES complaints (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER,
    tracking_id TEXT,
    name TEXT,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    message TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (complaint_id) REFERENCES complaints (id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS ip_limits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ip TEXT NOT NULL,
    month TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 0
);
"""

INDEXES = """
CREATE INDEX IF NOT EXISTS idx_complaints_status ON complaints (status);
CREATE INDEX IF NOT EXISTS idx_complaints_category ON complaints (category);
CREATE INDEX IF NOT EXISTS idx_complaints_priority ON complaints (priority);
CREATE INDEX IF NOT EXISTS idx_complaints_created_at ON complaints (created_at);
CREATE INDEX IF NOT EXISTS idx_history_complaint ON status_history (complaint_id);
CREATE INDEX IF NOT EXISTS idx_feedback_complaint ON feedback (complaint_id);
CREATE INDEX IF NOT EXISTS idx_feedback_created_at ON feedback (created_at);
"""


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        database_path = Path(current_app.config["DATABASE_PATH"])
        database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        g.db = connection
    return g.db


def close_db(_error: BaseException | None = None) -> None:
    database = g.pop("db", None)
    if database is not None:
        database.close()


def init_app(app) -> None:
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()


def init_db() -> None:
    db = get_db()

    try:
        db.execute("PRAGMA journal_mode = WAL")
    except sqlite3.DatabaseError:  # e.g. read-only or unusual filesystem
        pass

    db.executescript(SCHEMA)
    _migrate_legacy_schema(db)
    db.executescript(INDEXES)
    db.commit()


def _column_names(db: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in db.execute(f"PRAGMA table_info({table})").fetchall()}


def _add_column(db: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    if column not in _column_names(db, table):
        db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def _migrate_legacy_schema(db: sqlite3.Connection) -> None:
    """Bring the original beginner schema (id/name/category/status/ip/date) forward."""
    for column, definition in {
        "department": "TEXT",
        "location": "TEXT",
        "priority": "TEXT",
        "is_anonymous": "INTEGER",
        "ip_hash": "TEXT",
        "created_at": "TEXT",
        "updated_at": "TEXT",
        "resolved_at": "TEXT",
    }.items():
        _add_column(db, "complaints", column, definition)

    # Legacy rows only have the old "date" string, so fill the new fields.
    for row in db.execute("SELECT * FROM complaints").fetchall():
        data = dict(row)
        category = get_category(data.get("category")) or get_category("other")
        created_at = data.get("created_at") or _legacy_date_to_iso(data.get("date")) or utc_now()
        updated_at = data.get("updated_at") or created_at
        status = data.get("status") or "Pending"
        resolved_at = data.get("resolved_at")
        if status == "Resolved" and not resolved_at:
            resolved_at = updated_at

        name = (data.get("name") or "").strip()
        is_anonymous = data.get("is_anonymous")
        if is_anonymous is None:
            is_anonymous = 1 if name.lower() in {"", "anonymous"} else 0

        raw_ip = data.get("ip_hash") or data.get("ip")
        legacy_ip_hash = hash_ip(raw_ip) if raw_ip and not data.get("ip_hash") else raw_ip

        db.execute(
            """
            UPDATE complaints SET
                department = COALESCE(NULLIF(department, ''), ?),
                priority = COALESCE(NULLIF(priority, ''), ?),
                is_anonymous = COALESCE(is_anonymous, ?),
                ip_hash = COALESCE(NULLIF(ip_hash, ''), ?),
                created_at = COALESCE(NULLIF(created_at, ''), ?),
                updated_at = COALESCE(NULLIF(updated_at, ''), ?),
                resolved_at = COALESCE(resolved_at, ?),
                date = COALESCE(NULLIF(date, ''), ?)
            WHERE id = ?
            """,
            (
                category["department"],
                category["default_priority"],
                int(is_anonymous),
                legacy_ip_hash,
                created_at,
                updated_at,
                resolved_at,
                created_at,
                data["id"],
            ),
        )

        if not db.execute(
            "SELECT 1 FROM status_history WHERE complaint_id = ? LIMIT 1", (data["id"],)
        ).fetchone():
            db.execute(
                """
                INSERT INTO status_history
                    (complaint_id, old_status, new_status, note, changed_by, created_at)
                VALUES (?, NULL, 'Pending', 'Complaint submitted', 'student', ?)
                """,
                (data["id"], created_at),
            )
            if status != "Pending":
                db.execute(
                    """
                    INSERT INTO status_history
                        (complaint_id, old_status, new_status, note, changed_by, created_at)
                    VALUES (?, 'Pending', ?, 'Imported from the legacy database', 'system', ?)
                    """,
                    (data["id"], status, updated_at),
                )

    try:
        db.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_ip_limits_ip_month ON ip_limits (ip, month)"
        )
    except sqlite3.DatabaseError:
        # Duplicate legacy rows would prevent a unique index; the service still
        # performs a safe select-then-upsert, so this is non-fatal.
        pass


def _legacy_date_to_iso(value: str | None) -> str | None:
    if not value:
        return None
    from datetime import datetime, timezone

    for pattern in ("%d-%m-%Y %H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(value.strip(), pattern).replace(tzinfo=timezone.utc)
            return parsed.isoformat().replace("+00:00", "Z")
        except ValueError:
            continue
    return None

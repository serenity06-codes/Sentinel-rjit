"""Populate a database with realistic demo complaints for screenshots or a demo.

Usage (from the backend folder):
    python scripts/seed_demo.py --database demo.db --reset
    DATABASE_PATH=demo.db python app.py

The script never touches the default database unless you point it there, and it
refuses to run on a non-empty database without ``--reset``.
"""

from __future__ import annotations

import argparse
import hashlib
import random
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from catalog import get_category  # noqa: E402

DEMO_COMPLAINTS = [
    ("hostel", "Water leak in the second-floor washroom is flooding the corridor near Room 214.", "Hostel B, second floor", "High", "Resolved", "Asha Verma", 12, 36),
    ("food", "Dinner has been served cold for three days and the dal was undercooked on Tuesday.", "Mess hall", "Medium", "Resolved", "Rahul Singh", 11, 10),
    ("it", "Campus Wi-Fi disconnects every few minutes in the library reading room.", "Central library", "Medium", "In Progress", "Anonymous", 9, 0),
    ("safety", "Two corridor lights are out near the back gate and the area is very dark after 8pm.", "Back gate, Block C", "High", "Resolved", "Anonymous", 8, 5),
    ("academics", "The DBMS lab batch list still shows students who dropped the course last semester.", "Computer lab 2", "Medium", "Resolved", "Neha Patel", 8, 52),
    ("sanitation", "Waste bins behind the canteen have not been emptied since the weekend.", "Canteen rear", "Medium", "Rejected", "Anonymous", 7, 0),
    ("transport", "The 8:00am bus has skipped the main gate stop twice this week.", "Main gate", "Low", "Resolved", "Anonymous", 7, 26),
    ("hostel", "Ceiling fan in Room 118 makes a loud rattling noise at night.", "Hostel A, Room 118", "Medium", "Resolved", "Anonymous", 6, 20),
    ("academics", "Internal assessment marks for the analog electronics course are not visible on the portal.", "Academic portal", "Medium", "In Progress", "Anonymous", 6, 0),
    ("safety", "A group of seniors is repeatedly blocking the stairwell and intimidating first-year students.", "Hostel D stairwell", "High", "In Progress", "Anonymous", 5, 0),
    ("hostel", "There has been no hot water in the west wing for four days.", "Hostel C, west wing", "High", "Reopened", "Anonymous", 5, 0),
    ("food", "The RO drinking water dispenser in the mess is leaking and the floor stays wet.", "Mess entrance", "Medium", "Acknowledged", "Anonymous", 4, 0),
    ("it", "The student portal logs me out every time I open the attendance page.", "IT helpdesk", "Medium", "Resolved", "Ananya Joshi", 4, 18),
    ("sanitation", "Washroom on the first floor has not been cleaned properly for two days.", "Academic Block A", "Medium", "Resolved", "Anonymous", 4, 22),
    ("transport", "Evening bus from the city campus is consistently 20 minutes late.", "City campus stop", "Low", "Acknowledged", "Anonymous", 3, 0),
    ("academics", "A faculty member has not held the advertised tutorial sessions for three weeks.", "Academic Block B", "High", "Rejected", "Anonymous", 3, 0),
    ("hostel", "The mess bill shows an extra charge that was not on the original plan.", "Hostel office", "Medium", "Resolved", "Anonymous", 2, 30),
    ("safety", "Broken glass near the sports ground needs to be cleared before evening practice.", "Sports ground", "High", "Resolved", "Anonymous", 2, 3),
    ("it", "The printer in the computer lab has been offline since Monday morning.", "Computer lab 1", "Medium", "Acknowledged", "Anonymous", 2, 0),
    ("sanitation", "Stray dogs are getting into the waste collection area near the hostel gate.", "Hostel gate", "Medium", "In Progress", "Anonymous", 1, 0),
    ("food", "The evening snack counter ran out of food before 6pm two days in a row.", "Mess counter", "Low", "Pending", "Anonymous", 1, 0),
    ("hostel", "The corridor light outside Room 305 flickers continuously and is very distracting.", "Hostel B, third floor", "Low", "Pending", "Anonymous", 1, 0),
    ("academics", "The timetable clash between Physics and Maths labs has not been resolved.", "Academic Block A", "High", "Reopened", "Anonymous", 0, 0),
    ("transport", "Requesting an additional evening shuttle for students staying back for project work.", "Main gate", "Low", "Pending", "Anonymous", 0, 0),
]

DEMO_FEEDBACK = [
    ("link", 5, "The plumber came the next morning and fixed the leak. Really appreciate the quick response.", "Asha Verma"),
    ("link", 4, "Food quality has improved since the feedback. Thank you for listening.", "Rahul Singh"),
    ("link", 5, "The new lights near the back gate make a real difference. Feels much safer now.", "Anonymous"),
    (None, 4, "The tracking timeline is clear and it was easy to see which department was handling my issue.", "Priya Nair"),
    (None, 3, "Response was fine, but the resolution took longer than the SLA said.", "Anonymous"),
    ("link", 4, "The fan was repaired quickly and the technician was polite.", "Anonymous"),
    (None, 5, "Genuinely useful initiative. Please keep the status updates coming.", "Anonymous"),
]

STATUS_FLOW = {
    "Pending": [("Pending", 0.0)],
    "Acknowledged": [("Pending", 0.0), ("Acknowledged", 0.18)],
    "In Progress": [("Pending", 0.0), ("Acknowledged", 0.14), ("In Progress", 0.4)],
    "Resolved": [("Pending", 0.0), ("Acknowledged", 0.12), ("In Progress", 0.35), ("Resolved", 0.75)],
    "Rejected": [("Pending", 0.0), ("Acknowledged", 0.2), ("Rejected", 0.55)],
    "Reopened": [("Pending", 0.0), ("Acknowledged", 0.1), ("Resolved", 0.5), ("Reopened", 0.8)],
}

HISTORY_NOTES = {
    "Acknowledged": "Assigned to the responsible department.",
    "In Progress": "The team is working on this issue.",
    "Resolved": "Issue resolved and verified with the student.",
    "Rejected": "Closed after review; the request falls outside this team's scope.",
    "Reopened": "Reopened after the student reported the issue is still present.",
}


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed a demo database for RJIT Sentinel.")
    parser.add_argument("--database", default=str(BACKEND_DIR / "demo.db"), help="SQLite file to seed")
    parser.add_argument("--reset", action="store_true", help="Delete existing rows before seeding")
    args = parser.parse_args()

    database_path = Path(args.database).resolve()
    application = create_app(
        {
            "DATABASE_PATH": str(database_path),
            "MONTHLY_COMPLAINT_LIMIT": 999,
            "ADMIN_TOKEN": "admin@123",
        }
    )
    # Release the app's connection before opening the file directly.
    with application.app_context():
        from database import get_db  # local import to avoid a circular import at module load

        existing = get_db().execute("SELECT COUNT(*) AS n FROM complaints").fetchone()["n"]
        if existing and not args.reset:
            raise SystemExit(
                f"{database_path} already contains {existing} complaint(s). "
                "Pass --reset to replace them."
            )

    random.seed(7)
    now = datetime.now(timezone.utc)
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    if args.reset:
        connection.executescript(
            """
            DELETE FROM status_history;
            DELETE FROM feedback;
            DELETE FROM complaints;
            DELETE FROM ip_limits;
            """
        )

    created: list[tuple[int, str]] = []
    for index, row in enumerate(DEMO_COMPLAINTS):
        (
            category_slug,
            description,
            location,
            priority,
            status,
            name,
            days_ago,
            resolution_hours,
        ) = row
        category = get_category(category_slug)
        assert category is not None
        tracking_id = f"RJIT-2026-{random.getrandbits(32):08X}"
        anonymous = name == "Anonymous"
        created_at = now - timedelta(days=days_ago, hours=random.randint(1, 9), minutes=random.randint(0, 59))
        if created_at > now:
            created_at = now - timedelta(hours=random.randint(1, 4))

        if status == "Resolved" and resolution_hours:
            resolved_at = min(now - timedelta(minutes=20), created_at + timedelta(hours=resolution_hours))
        else:
            resolved_at = None

        flow = STATUS_FLOW[status]
        final_time = now - timedelta(minutes=15) if status != "Pending" else created_at
        span = max((final_time - created_at).total_seconds(), 1800)

        connection.execute(
            """
            INSERT INTO complaints
                (tracking_id, name, category, department, complaint, location, status,
                 priority, is_anonymous, ip_hash, date, created_at, updated_at, resolved_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tracking_id,
                "Anonymous" if anonymous else name,
                category_slug,
                category["department"],
                description,
                location,
                status,
                priority,
                int(anonymous),
                hashlib.sha256(f"demo-{index}".encode()).hexdigest()[:32],
                created_at.strftime("%d-%m-%Y %H:%M"),
                iso(created_at),
                iso(resolved_at or final_time),
                iso(resolved_at) if resolved_at else None,
            ),
        )
        complaint_id = connection.execute("SELECT last_insert_rowid()").fetchone()[0]
        created.append((complaint_id, tracking_id))

        previous = None
        for step_status, fraction in flow:
            changed_at = created_at + timedelta(seconds=span * fraction)
            note = "Complaint submitted" if step_status == "Pending" else HISTORY_NOTES[step_status]
            changed_by = "student" if step_status == "Pending" else "admin"
            connection.execute(
                """
                INSERT INTO status_history
                    (complaint_id, old_status, new_status, note, changed_by, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (complaint_id, previous, step_status, note, changed_by, iso(min(changed_at, now))),
            )
            previous = step_status

    tracking_lookup = {tracking_id: complaint_id for complaint_id, tracking_id in created}
    resolved_tracking = [
        tracking_id
        for (_, tracking_id), row in zip(created, DEMO_COMPLAINTS)
        if row[4] == "Resolved"
    ]
    linked_index = 0
    for index, (linked, rating, message, name) in enumerate(DEMO_FEEDBACK):
        if linked == "link" and linked_index < len(resolved_tracking):
            tracking_id = resolved_tracking[linked_index]
            linked_index += 1
        else:
            tracking_id = None
        complaint_id = tracking_lookup.get(tracking_id) if tracking_id else None
        feedback_at = now - timedelta(days=random.randint(0, 8), hours=random.randint(0, 8), minutes=random.randint(0, 59))
        connection.execute(
            """
            INSERT INTO feedback (complaint_id, tracking_id, name, rating, message, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (complaint_id, tracking_id, name, rating, message, iso(feedback_at)),
        )

    connection.commit()
    counts = {
        "complaints": connection.execute("SELECT COUNT(*) FROM complaints").fetchone()[0],
        "feedback": connection.execute("SELECT COUNT(*) FROM feedback").fetchone()[0],
    }
    connection.close()

    print(f"Seeded {database_path}")
    print(f"  complaints: {counts['complaints']}")
    print(f"  feedback:   {counts['feedback']}")
    print("Run with:")
    print(f"  $env:DATABASE_PATH='{database_path}'; python app.py")


if __name__ == "__main__":
    main()

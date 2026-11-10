"""Static catalog of complaint categories, statuses, and priorities.

Keeping this in one place means the API and UI can share the same vocabulary
without duplicating magic strings.
"""

from __future__ import annotations

CATEGORIES: dict[str, dict] = {
    "hostel": {
        "slug": "hostel",
        "label": "Hostel & Infrastructure",
        "short_label": "Hostel",
        "department": "Estate & Maintenance",
        "sla_hours": 48,
        "default_priority": "Medium",
        "min_priority": "Low",
        "icon": "building",
        "description": "Rooms, water, electricity, repairs, and campus facilities.",
    },
    "academics": {
        "slug": "academics",
        "label": "Academics",
        "short_label": "Academics",
        "department": "Academic Office",
        "sla_hours": 72,
        "default_priority": "Medium",
        "min_priority": "Low",
        "icon": "book",
        "description": "Classes, exams, faculty, timetable, and course concerns.",
    },
    "safety": {
        "slug": "safety",
        "label": "Safety & Ragging",
        "short_label": "Safety",
        "department": "Discipline & Safety Cell",
        "sla_hours": 4,
        "default_priority": "High",
        "min_priority": "High",
        "icon": "shield",
        "description": "Harassment, ragging, unsafe areas, or urgent security issues.",
    },
    "sanitation": {
        "slug": "sanitation",
        "label": "Sanitation & Hygiene",
        "short_label": "Sanitation",
        "department": "Housekeeping",
        "sla_hours": 24,
        "default_priority": "Medium",
        "min_priority": "Low",
        "icon": "sparkles",
        "description": "Cleanliness, washrooms, waste management, and pest control.",
    },
    "food": {
        "slug": "food",
        "label": "Mess & Food Quality",
        "short_label": "Food",
        "department": "Mess Committee",
        "sla_hours": 12,
        "default_priority": "Medium",
        "min_priority": "Low",
        "icon": "utensils",
        "description": "Meal quality, hygiene, pricing, and mess service.",
    },
    "transport": {
        "slug": "transport",
        "label": "Transport",
        "short_label": "Transport",
        "department": "Transport Office",
        "sla_hours": 48,
        "default_priority": "Low",
        "min_priority": "Low",
        "icon": "bus",
        "description": "Buses, routes, timings, and campus commuting.",
    },
    "it": {
        "slug": "it",
        "label": "IT & Digital Services",
        "short_label": "IT Support",
        "department": "IT Helpdesk",
        "sla_hours": 24,
        "default_priority": "Medium",
        "min_priority": "Low",
        "icon": "laptop",
        "description": "Wi-Fi, portals, labs, accounts, and software access.",
    },
    "other": {
        "slug": "other",
        "label": "Other",
        "short_label": "Other",
        "department": "Student Welfare Office",
        "sla_hours": 72,
        "default_priority": "Low",
        "min_priority": "Low",
        "icon": "help",
        "description": "Anything that does not fit the categories above.",
    },
}

CATEGORY_ORDER = list(CATEGORIES)

_ALIASES = {
    "hostel infrastructure": "hostel",
    "hostel & infrastructure": "hostel",
    "academic issue": "academics",
    "academic": "academics",
    "ragging": "safety",
    "safety & ragging": "safety",
    "safety": "safety",
    "sanitation": "sanitation",
    "sanitation & hygiene": "sanitation",
    "food": "food",
    "mess & food quality": "food",
    "mess": "food",
    "transport": "transport",
    "it": "it",
    "it & digital services": "it",
    "it support": "it",
    "other": "other",
}


def get_category(value: str | None) -> dict | None:
    """Resolve a slug, label, or legacy label to a category record."""
    if value is None:
        return None
    key = str(value).strip().lower()
    if not key:
        return None
    if key in CATEGORIES:
        return CATEGORIES[key]
    if key in _ALIASES:
        return CATEGORIES[_ALIASES[key]]
    for category in CATEGORIES.values():
        if key in {category["label"].lower(), category["short_label"].lower()}:
            return category
    return None


STATUSES = ["Pending", "Acknowledged", "In Progress", "Resolved", "Rejected", "Reopened"]

STATUS_META = {
    "Pending": {"tone": "warning", "description": "Waiting for the response team."},
    "Acknowledged": {"tone": "info", "description": "Received and assigned to a department."},
    "In Progress": {"tone": "brand", "description": "The team is actively working on it."},
    "Resolved": {"tone": "success", "description": "The issue has been resolved."},
    "Rejected": {"tone": "danger", "description": "Closed after review; see the admin note."},
    "Reopened": {"tone": "warning", "description": "Reopened for another review."},
}

OPEN_STATUSES = {"Pending", "Acknowledged", "In Progress", "Reopened"}

ALLOWED_TRANSITIONS = {
    "Pending": ["Acknowledged", "In Progress", "Resolved", "Rejected"],
    "Acknowledged": ["In Progress", "Resolved", "Rejected"],
    "In Progress": ["Resolved", "Rejected"],
    "Resolved": ["Reopened"],
    "Rejected": ["Reopened"],
    "Reopened": ["Acknowledged", "In Progress", "Resolved", "Rejected"],
}

PRIORITIES = ["Low", "Medium", "High"]
_PRIORITY_WEIGHT = {"Low": 1, "Medium": 2, "High": 3}


def max_priority(*values: str | None) -> str:
    best = "Low"
    for value in values:
        if value in _PRIORITY_WEIGHT and _PRIORITY_WEIGHT[value] > _PRIORITY_WEIGHT[best]:
            best = value
    return best


def next_statuses(status: str) -> list[str]:
    return list(ALLOWED_TRANSITIONS.get(status, []))

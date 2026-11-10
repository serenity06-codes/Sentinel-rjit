"""Small shared helpers for API responses and input validation."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from flask import jsonify


class ApiError(Exception):
    """An expected client-facing error."""

    def __init__(
        self,
        message: str,
        status: int = 400,
        code: str = "bad_request",
        details: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.details = details


def utc_now() -> str:
    """Current UTC timestamp in an ISO-8601 format JavaScript understands."""
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def response(
    data: Any | None = None,
    message: str | None = None,
    status: int = 200,
    meta: dict | None = None,
):
    payload: dict[str, Any] = {"success": status < 400}
    if message:
        payload["message"] = message
    if data is not None:
        payload["data"] = data
    if meta is not None:
        payload["meta"] = meta
    return jsonify(payload), status


def clean_text(
    value: Any,
    field: str,
    *,
    required: bool = False,
    min_length: int = 0,
    max_length: int = 5000,
    multiline: bool = False,
) -> str | None:
    if value is None:
        value = ""
    raw = str(value).replace("\r\n", "\n").replace("\r", "\n").strip()
    if multiline:
        text = "\n".join(line.rstrip() for line in raw.split("\n")).strip()
        while "\n\n\n" in text:
            text = text.replace("\n\n\n", "\n\n")
    else:
        text = " ".join(raw.split())
    if not text:
        if required:
            raise ApiError(f"{field} is required.", 422, "validation_error", {"field": field})
        return None
    if len(text) < min_length:
        raise ApiError(
            f"{field} must be at least {min_length} characters.",
            422,
            "validation_error",
            {"field": field, "min_length": min_length},
        )
    if len(text) > max_length:
        raise ApiError(
            f"{field} must be {max_length} characters or fewer.",
            422,
            "validation_error",
            {"field": field, "max_length": max_length},
        )
    return text


def parse_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def parse_int(value: Any, field: str, *, default: int | None = None, minimum: int = 1, maximum: int = 100) -> int:
    if value is None or value == "":
        if default is not None:
            return default
        raise ApiError(f"{field} is required.", 422, "validation_error", {"field": field})
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ApiError(f"{field} must be a number.", 422, "validation_error", {"field": field})
    if number < minimum or number > maximum:
        raise ApiError(
            f"{field} must be between {minimum} and {maximum}.",
            422,
            "validation_error",
            {"field": field, "min": minimum, "max": maximum},
        )
    return number


def pagination(page_raw: Any, per_page_raw: Any, default_per_page: int = 10) -> tuple[int, int]:
    page = parse_int(page_raw, "page", default=1, minimum=1, maximum=100000)
    per_page = parse_int(per_page_raw, "per_page", default=default_per_page, minimum=1, maximum=100)
    return page, per_page


def pagination_meta(page: int, per_page: int, total: int) -> dict:
    pages = max(1, (total + per_page - 1) // per_page) if total else 0
    return {
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": pages,
        "has_next": total > page * per_page,
        "has_prev": page > 1,
    }

"""Authentication and privacy helpers."""

from __future__ import annotations

import hashlib
import hmac
from functools import wraps

from flask import current_app, request

from utils import ApiError


def hash_ip(ip: str) -> str:
    """Store a salted digest instead of a student's raw IP address."""
    salt = current_app.config.get("IP_HASH_SALT", "")
    return hashlib.sha256(f"{salt}:{ip}".encode("utf-8")).hexdigest()[:32]


def client_ip() -> str:
    # Only trust proxy headers when the deployment explicitly opts in. Otherwise
    # any client could spoof X-Forwarded-For and bypass the monthly rate limit.
    if current_app.config.get("TRUST_PROXY"):
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


def _extract_token() -> str | None:
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        token = header[7:].strip()
        if token:
            return token
    return request.headers.get("X-Admin-Token")


def require_admin(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        expected = current_app.config.get("ADMIN_TOKEN", "")
        supplied = _extract_token()
        if not expected or not supplied or not hmac.compare_digest(supplied, expected):
            raise ApiError(
                "Admin authentication required. Send a valid bearer token.",
                401,
                "unauthorized",
            )
        return view(*args, **kwargs)

    return wrapped

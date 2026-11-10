"""Application configuration.

Values are read from environment variables (optionally via a local .env file)
so the same code can run locally, in a container, or on a PaaS.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"

try:  # python-dotenv is optional for local development
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except ImportError:  # pragma: no cover - optional dependency
    pass


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "rjit-local-dev-secret-change-me")

    # Storage
    DATABASE_PATH = os.getenv("DATABASE_PATH", str(BASE_DIR / "database.db"))
    FRONTEND_DIR = os.getenv("FRONTEND_DIR", str(FRONTEND_DIR))
    SERVE_FRONTEND = env_bool("SERVE_FRONTEND", True)

    # Admin auth. This default is intentionally visible for local demos only.
    ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "admin@123")

    # Abuse protection
    MONTHLY_COMPLAINT_LIMIT = env_int("MONTHLY_COMPLAINT_LIMIT", 3)
    IP_HASH_SALT = os.getenv("IP_HASH_SALT", "rjit-local-salt-change-me")
    # Set to true only when the app runs behind a trusted reverse proxy.
    TRUST_PROXY = env_bool("TRUST_PROXY", False)

    # Transport
    ALLOWED_ORIGINS = [
        origin.strip()
        for origin in os.getenv("ALLOWED_ORIGINS", "*").split(",")
        if origin.strip()
    ]
    MAX_CONTENT_LENGTH = env_int("MAX_CONTENT_LENGTH", 1_000_000)  # 1 MB
    JSON_SORT_KEYS = False

    # Server
    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = env_int("PORT", 5000)
    DEBUG = env_bool("FLASK_DEBUG", False)

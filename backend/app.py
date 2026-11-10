"""RJIT Sentinel - Smart Complaint Box API.

Run locally:
    python app.py

The app serves the static frontend from ../frontend as well as the versioned API.
"""

from __future__ import annotations

from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from api import register_blueprints
from config import Config
from database import init_app as init_database
from utils import ApiError, utc_now


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config.from_object(Config)
    if overrides:
        app.config.update(overrides)

    app.json.sort_keys = False
    app.config.setdefault("MAX_CONTENT_LENGTH", 1_000_000)

    CORS(
        app,
        resources={r"/*": {"origins": app.config.get("ALLOWED_ORIGINS", "*")}},
        allow_headers=["Content-Type", "Authorization", "X-Admin-Token"],
        methods=["GET", "POST", "PATCH", "OPTIONS"],
    )

    init_database(app)
    register_blueprints(app)

    frontend_dir = Path(app.config["FRONTEND_DIR"])
    serve_frontend = bool(app.config.get("SERVE_FRONTEND")) and frontend_dir.exists()

    @app.get("/api")
    def api_links():
        return jsonify(
            {
                "success": True,
                "data": {
                    "name": "RJIT Sentinel API",
                    "version": "v1",
                    "base_url": "/api/v1",
                    "health": "/api/v1/health",
                    "time": utc_now(),
                },
            }
        )

    if serve_frontend:

        @app.get("/")
        def index():
            return send_from_directory(frontend_dir, "index.html")

        @app.get("/admin")
        @app.get("/admin/")
        def admin_page():
            return send_from_directory(frontend_dir, "admin.html")

        @app.get("/<path:filename>")
        def frontend_file(filename: str):
            reserved = filename.startswith(("api/", "track/", "update-status/")) or filename in {
                "submit",
                "complaints",
                "feedback",
                "feedbacks",
            }
            target = frontend_dir / filename
            if reserved or not target.is_file():
                abort(404)
            return send_from_directory(frontend_dir, filename)

    else:

        @app.get("/")
        def api_root():
            return jsonify(
                {
                    "success": True,
                    "message": "RJIT Sentinel API is running.",
                    "data": {"api": "/api/v1", "frontend": "not installed"},
                }
            )

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        if response.mimetype == "text/html":
            response.headers.setdefault("Cache-Control", "no-cache")
        return response

    @app.errorhandler(ApiError)
    def handle_api_error(error: ApiError):
        payload = {
            "success": False,
            "error": {"code": error.code, "message": error.message},
        }
        if error.details is not None:
            payload["error"]["details"] = error.details
        return jsonify(payload), error.status

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        return (
            jsonify(
                {
                    "success": False,
                    "error": {
                        "code": error.name.lower().replace(" ", "_"),
                        "message": error.description,
                    },
                }
            ),
            error.code or 500,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):  # pragma: no cover - safety net
        app.logger.exception("Unhandled error on %s", request.path)
        if app.config.get("TESTING"):
            raise error
        return (
            jsonify(
                {
                    "success": False,
                    "error": {
                        "code": "server_error",
                        "message": "An unexpected error occurred. Please try again.",
                    },
                }
            ),
            500,
        )

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(
        host=application.config["HOST"],
        port=application.config["PORT"],
        debug=application.config["DEBUG"],
    )

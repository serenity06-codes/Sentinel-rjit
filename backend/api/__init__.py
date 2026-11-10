"""Versioned REST API blueprints."""

from .admin import bp as admin_bp
from .legacy import bp as legacy_bp
from .public import bp as public_bp


def register_blueprints(app) -> None:
    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(legacy_bp)

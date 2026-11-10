"""WSGI entry point for gunicorn/waitress deployments."""

from app import create_app

app = create_app()

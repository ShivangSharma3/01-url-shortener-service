"""ASGI entry point for Uvicorn."""

from url_shortener.api import create_app

app = create_app()

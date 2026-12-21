"""ASGI entry point for Uvicorn."""

from pathlib import Path

from fastapi.staticfiles import StaticFiles

from url_shortener.api import create_app

app = create_app()

app.mount("/ui", StaticFiles(directory=Path(__file__).parent / "frontend", html=True), name="ui")

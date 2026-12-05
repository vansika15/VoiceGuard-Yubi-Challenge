"""Shared pytest fixtures for VoiceGuard."""

from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend.main import create_app


@pytest.fixture()
def client(tmp_path: Path):
    """Provide an isolated FastAPI TestClient backed by a temporary SQLite DB."""
    db_file = tmp_path / "test_voiceguard.db"
    app = create_app(
        database_url_override=f"sqlite:///{db_file.as_posix()}",
        auto_seed=False,
    )
    with TestClient(app) as test_client:
        yield test_client

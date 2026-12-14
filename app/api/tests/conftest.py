"""Tests use SQLite by default so they run anywhere (your laptop, Jenkins).

To run the same tests against a real Postgres:
    TEST_DATABASE_URL=postgresql+psycopg://user:pass@host:5432/db pytest
"""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from hisaab.config import Settings
from hisaab.db import Base
from hisaab.main import create_app


@pytest.fixture()
def client(tmp_path):
    url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"
    settings = Settings(
        database_url=url,
        admin_token="test-admin",
        app_version="1.2.3",
        git_sha="abc1234",
        log_level="WARNING",
        chaos_enabled=True,
        frontend_dir="",
        db_auto_create=True,
    )
    app = create_app(settings)
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
    engine = app.state.engine
    if not url.startswith("sqlite"):
        with engine.begin() as conn:
            for table in reversed(Base.metadata.sorted_tables):
                conn.execute(text(f'DELETE FROM "{table.name}"'))
    engine.dispose()

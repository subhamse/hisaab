"""All configuration comes from environment variables (12-factor style).

Nothing here is a secret by default. In Kubernetes, DATABASE_URL and
ADMIN_TOKEN must come from a Secret, never from a ConfigMap or the image.
"""

import os
from dataclasses import dataclass


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    # postgresql+psycopg://user:password@host:5432/dbname in real environments.
    # SQLite is only for running the app on your laptop without a database.
    database_url: str
    # Token for /api/admin/* endpoints. Empty means admin endpoints are off.
    admin_token: str
    # Injected at build time by CI so every running pod can tell you what it is.
    app_version: str
    git_sha: str
    log_level: str
    # Turns on /api/chaos/* endpoints for alert drills. Never on by accident.
    chaos_enabled: bool
    # Dev convenience: serve the frontend from the API process.
    frontend_dir: str
    # Create tables on startup (tests and quick local runs only).
    db_auto_create: bool


def load_settings() -> Settings:
    return Settings(
        database_url=os.getenv("DATABASE_URL", "sqlite:///./hisaab-dev.db"),
        admin_token=os.getenv("ADMIN_TOKEN", ""),
        app_version=os.getenv("APP_VERSION", "dev"),
        git_sha=os.getenv("GIT_SHA", "unknown"),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        chaos_enabled=_bool("CHAOS_ENABLED"),
        frontend_dir=os.getenv("FRONTEND_DIR", ""),
        db_auto_create=_bool("DB_AUTO_CREATE"),
    )

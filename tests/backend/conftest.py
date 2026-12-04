import os
import sqlite3
import sys
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.engine import Engine

# Make the backend package (backend/app) importable as `app` from the repository root.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

# The background job (#42) talks to the real database; tests run it explicitly when needed.
os.environ.setdefault("BACKGROUND_JOBS_ENABLED", "false")
# No test reaches the AI service, even with a key in .env: an empty value means "no key" and the
# environment wins over .env. Tests that need a key set one with monkeypatch.setenv.
os.environ["GEMINI_API_KEY"] = ""

# No test sends real email, even with a key in .env: an empty value means "no key" and the
# environment wins over .env. Tests that need a key set one with monkeypatch.setenv.
os.environ["BREVO_API_KEY"] = ""


@event.listens_for(Engine, "connect")
def _enforce_sqlite_foreign_keys(dbapi_connection, _record):
    """SQLite checks foreign keys only when asked to. PostgreSQL always does, so the
    in-memory test databases should too; otherwise ordering bugs pass the tests."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

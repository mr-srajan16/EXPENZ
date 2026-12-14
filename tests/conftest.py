"""Pytest fixtures for EXPENZ."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from database.connection import ensure_schema_initialized, set_active_backend


@pytest.fixture(autouse=True)
def isolated_test_db(tmp_path: Path):
    """Provide a fresh isolated SQLite dev adapter database for each test."""
    db_file = tmp_path / "test_expenz.db"
    set_active_backend("sqlite", sqlite_path=db_file)
    ensure_schema_initialized()
    yield db_file
    set_active_backend(None)

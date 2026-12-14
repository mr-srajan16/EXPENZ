"""Database connectivity layer for EXPENZ supporting Oracle SQL and SQLite dev adapter."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, Generator, Iterable

import config

try:
    import oracledb
except ImportError:  # pragma: no cover
    oracledb = None


# Runtime backend override (only set when user/test explicitly activates SQLite dev adapter)
_RUNTIME_BACKEND_OVERRIDE: str | None = None
_RUNTIME_SQLITE_PATH: Path | None = None


def get_configured_backend() -> str:
    """Return the configured primary backend from environment/config."""
    return os.getenv("EXPENZ_DB_BACKEND", config.DB_BACKEND).strip().lower()


def get_active_backend() -> str:
    """Return the currently active backend ('oracle' or 'sqlite')."""
    if _RUNTIME_BACKEND_OVERRIDE:
        return _RUNTIME_BACKEND_OVERRIDE
    return get_configured_backend()


def set_active_backend(backend: str | None, sqlite_path: Path | str | None = None) -> None:
    """Explicitly set runtime backend override ('oracle', 'sqlite', or None to reset)."""
    global _RUNTIME_BACKEND_OVERRIDE, _RUNTIME_SQLITE_PATH
    if backend is None:
        _RUNTIME_BACKEND_OVERRIDE = None
    else:
        normalized = backend.strip().lower()
        if normalized not in {"oracle", "sqlite"}:
            raise ValueError(f"Unsupported database backend: {backend}")
        _RUNTIME_BACKEND_OVERRIDE = normalized
    _RUNTIME_SQLITE_PATH = Path(sqlite_path) if sqlite_path else None


def get_sqlite_path() -> Path:
    """Return the active SQLite database file path."""
    if _RUNTIME_SQLITE_PATH is not None:
        return _RUNTIME_SQLITE_PATH
    env_path = os.getenv("SQLITE_DB_PATH")
    if env_path:
        return Path(env_path)
    return config.SQLITE_DB_PATH


def is_oracle() -> bool:
    """Return True if the active backend is Oracle SQL."""
    return get_active_backend() == "oracle"


def format_date_param(value: date | datetime | str | None) -> date | str | None:
    """Normalize a date parameter for the active DB driver."""
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value.date()
    elif isinstance(value, date):
        dt = value
    else:
        dt = date.fromisoformat(str(value)[:10])
    return dt if is_oracle() else dt.isoformat()


def _normalize_row(columns: list[str], row: Iterable[Any]) -> dict[str, Any]:
    """Convert DB row values into a lowercase-keyed dictionary with normalized dates."""
    result: dict[str, Any] = {}
    for col, val in zip(columns, row):
        key = col.lower()
        if isinstance(val, datetime):
            # Keep ISO date/datetime string or date consistently
            if key.endswith("_date") and val.hour == 0 and val.minute == 0 and val.second == 0:
                result[key] = val.date().isoformat()
            else:
                result[key] = val.isoformat(sep=" ", timespec="seconds")
        elif isinstance(val, date):
            result[key] = val.isoformat()
        else:
            result[key] = val
    return result


def _get_oracle_connection():
    """Create an Oracle SQL connection using python-oracledb thin mode."""
    if oracledb is None:
        raise RuntimeError(
            "python-oracledb package is not installed. Run: pip install oracledb"
        )
    dsn = os.getenv("ORACLE_DSN", config.ORACLE_DSN)
    user = os.getenv("ORACLE_USER", config.ORACLE_USER)
    password = os.getenv("ORACLE_PASSWORD", config.ORACLE_PASSWORD)
    if not password:
        raise RuntimeError(
            "ORACLE_PASSWORD is not configured. Set Oracle credentials in .env or environment variables."
        )
    return oracledb.connect(user=user, password=password, dsn=dsn)


def _get_sqlite_connection() -> sqlite3.Connection:
    """Create a SQLite connection for the local development adapter."""
    db_path = get_sqlite_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), detect_types=sqlite3.PARSE_DECLTYPES)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_sqlite_schema(conn: sqlite3.Connection | None = None) -> None:
    """Initialize SQLite development adapter schema if tables do not exist."""
    schema_file = config.DATABASE_DIR / "sqlite_schema.sql"
    sql_script = schema_file.read_text(encoding="utf-8")
    if conn is not None:
        conn.executescript(sql_script)
        conn.commit()
        return
    with _get_sqlite_connection() as local_conn:
        local_conn.executescript(sql_script)
        local_conn.commit()


def init_oracle_schema() -> None:
    """Initialize Oracle SQL schema from database/schema.sql (skips existing objects)."""
    schema_file = config.DATABASE_DIR / "schema.sql"
    raw_sql = schema_file.read_text(encoding="utf-8")
    # Split statements on semicolon outside comments
    lines = [
        line for line in raw_sql.splitlines() if not line.strip().startswith("--")
    ]
    statements = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
    with _get_oracle_connection() as conn:
        cur = conn.cursor()
        for stmt in statements:
            try:
                cur.execute(stmt)
            except Exception as exc:
                # ORA-00955: name is already used by an existing object
                if "ORA-00955" in str(exc):
                    continue
                raise
        conn.commit()


def ensure_schema_initialized() -> None:
    """Ensure the active database schema is ready."""
    if is_oracle():
        with _get_oracle_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT COUNT(*) FROM USER_TABLES WHERE TABLE_NAME = 'USERS'"
            )
            exists = cur.fetchone()[0] > 0
        if not exists:
            init_oracle_schema()
    else:
        with _get_sqlite_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='USERS'"
            )
            exists = cur.fetchone()[0] > 0
            if not exists:
                init_sqlite_schema(conn)


def test_connection(backend: str | None = None) -> tuple[bool, str]:
    """Test connectivity to the specified or active database backend."""
    target = (backend or get_active_backend()).strip().lower()
    try:
        if target == "oracle":
            with _get_oracle_connection() as conn:
                cur = conn.cursor()
                cur.execute("SELECT 1 FROM DUAL")
                cur.fetchone()
            return True, f"Connected to Oracle SQL ({os.getenv('ORACLE_DSN', config.ORACLE_DSN)})"
        with _get_sqlite_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.fetchone()
        return True, f"Connected to SQLite Development Adapter ({get_sqlite_path().name})"
    except Exception as exc:
        return False, str(exc)


@contextmanager
def get_connection() -> Generator[Any, None, None]:
    """Context manager yielding an active database connection."""
    if is_oracle():
        conn = _get_oracle_connection()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        conn = _get_sqlite_connection()
        try:
            # Auto-init schema on first sqlite connection if empty
            cur = conn.cursor()
            cur.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='USERS'"
            )
            if cur.fetchone()[0] == 0:
                init_sqlite_schema(conn)
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def fetch_all(sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Execute a SELECT query with named parameters and return list of dicts."""
    params = params or {}
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        if not cur.description:
            return []
        columns = [desc[0] for desc in cur.description]
        rows = cur.fetchall()
        return [_normalize_row(columns, r) for r in rows]


def fetch_one(sql: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Execute a SELECT query with named parameters and return one dict or None."""
    params = params or {}
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        if not cur.description:
            return None
        columns = [desc[0] for desc in cur.description]
        row = cur.fetchone()
        return _normalize_row(columns, row) if row is not None else None


def execute_query(sql: str, params: dict[str, Any] | None = None) -> int:
    """Execute an INSERT, UPDATE, or DELETE statement and return affected row count."""
    params = params or {}
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        return cur.rowcount


def execute_insert(
    sql: str,
    params: dict[str, Any] | None = None,
    id_column: str | None = None,
) -> int:
    """Execute an INSERT statement and return the generated primary key."""
    params = dict(params or {})
    with get_connection() as conn:
        cur = conn.cursor()
        if is_oracle() and id_column:
            out_var = cur.var(int)
            params["_out_id"] = out_var
            oracle_sql = f"{sql} RETURNING {id_column} INTO :_out_id"
            cur.execute(oracle_sql, params)
            val = out_var.getvalue()
            return int(val[0] if isinstance(val, list) else val)
        cur.execute(sql, params)
        return int(cur.lastrowid or 0)

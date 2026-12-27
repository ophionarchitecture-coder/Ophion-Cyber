from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from .config import settings


class _Row:
    """Small sqlite3.Row-like wrapper for libsql tuples."""
    __slots__ = ("_keys", "_values", "_map")

    def __init__(self, keys: list[str], values: tuple[Any, ...]):
        self._keys = keys
        self._values = values
        self._map = {k: i for i, k in enumerate(keys)}

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._values[key]
        return self._values[self._map[key]]

    def keys(self):
        return list(self._keys)

    def __iter__(self):
        return iter(self._values)

    def __len__(self):
        return len(self._values)

    def __repr__(self):
        return repr(dict(zip(self._keys, self._values)))


class _Cursor:
    def __init__(self, cur):
        self._cur = cur
        self.description = cur.description
        self.lastrowid = getattr(cur, "lastrowid", None)
        self.rowcount = getattr(cur, "rowcount", -1)

    @property
    def _keys(self):
        desc = self.description or []
        return [d[0] for d in desc]

    def fetchone(self):
        row = self._cur.fetchone()
        if row is None:
            return None
        if isinstance(row, (tuple, list)):
            return _Row(self._keys, tuple(row))
        return row

    def fetchall(self):
        rows = self._cur.fetchall()
        keys = self._keys
        out = []
        for row in rows:
            if isinstance(row, (tuple, list)):
                out.append(_Row(keys, tuple(row)))
            else:
                out.append(row)
        return out

    def __iter__(self):
        return iter(self.fetchall())


class _LibsqlConn:
    def __init__(self, conn, sync_on_commit: bool = False):
        self._conn = conn
        self._sync_on_commit = sync_on_commit

    def execute(self, sql, params=()):
        cur = self._conn.execute(sql, params)
        return _Cursor(cur)

    def executescript(self, sql: str):
        # libsql python supports executescript on local connections
        if hasattr(self._conn, "executescript"):
            return self._conn.executescript(sql)
        # fallback: execute statements individually
        for stmt in sql.split(";"):
            stmt = stmt.strip()
            if stmt:
                self._conn.execute(stmt)
        return None

    def commit(self):
        self._conn.commit()
        if self._sync_on_commit:
            try:
                self._conn.sync()
            except Exception:
                # sync failure should not silently lose local commit; surface it
                raise

    def rollback(self):
        return self._conn.rollback()

    def close(self):
        if self._sync_on_commit:
            try:
                self._conn.sync()
            except Exception:
                pass
        return self._conn.close()

    def sync(self):
        if hasattr(self._conn, "sync"):
            return self._conn.sync()
        return None

    @property
    def row_factory(self):
        return None

    @row_factory.setter
    def row_factory(self, _v):
        # sqlite3 compatibility no-op; wrapper handles row mapping
        return None


def _is_remote_libsql(url: str) -> bool:
    u = (url or "").strip().lower()
    return u.startswith("libsql://") or u.startswith("https://") or u.startswith("http://")


def database_backend() -> dict[str, Any]:
    url = settings.database_url
    if url and _is_remote_libsql(url):
        return {"backend": "turso-libsql", "durable": True, "remote": True, "local_fallback": False}
    if url:
        return {"backend": "libsql-local", "durable": False, "remote": False, "local_fallback": False}
    return {"backend": "sqlite-local", "durable": False, "remote": False, "local_fallback": True}


def describe_database() -> dict[str, Any]:
    info = database_backend()
    conn = connect()
    try:
        conn.execute("SELECT 1").fetchone()
        migrations = conn.execute("SELECT COUNT(*) AS c FROM schema_migrations").fetchone()
        migrations_applied = int(migrations["c"]) if migrations else 0
        info["connected"] = True
        info["migrations_applied"] = migrations_applied
    finally:
        conn.close()
    return info


def validate_database_config() -> None:
    if settings.environment != "production":
        return
    if not settings.database_url:
        raise RuntimeError(
            "OPHION_DATABASE_URL is required in production. Local SQLite fallback is disabled."
        )
    if not _is_remote_libsql(settings.database_url):
        raise RuntimeError(
            "OPHION_DATABASE_URL must be a remote Turso/libSQL URL in production (libsql:// or https://)."
        )
    if not settings.database_auth_token:
        raise RuntimeError(
            "OPHION_DATABASE_AUTH_TOKEN is required in production when using Turso/libSQL."
        )


def connect(db_path: Path | None = None):
    """Return a DB connection.

    - If OPHION_DATABASE_URL is set (Turso/libSQL), uses libsql embedded replica (durable).
    - Otherwise uses local sqlite3 file (development/default).
    """
    validate_database_config()
    url = settings.database_url
    if url:
        import libsql  # lazy import; required only when Turso/libSQL is configured

        if _is_remote_libsql(url):
            # Use local embedded replica file synced to Turso remote for sqlite3-compatible behavior.
            replica = Path(db_path or settings.database_path)
            replica.parent.mkdir(parents=True, exist_ok=True)
            conn = libsql.connect(str(replica), sync_url=url, auth_token=settings.database_auth_token)
            wrapped = _LibsqlConn(conn, sync_on_commit=True)
            # Initial sync is required so we don't operate on a stale/empty replica.
            wrapped.sync()
            wrapped.execute("PRAGMA foreign_keys = ON")
            return wrapped
        else:
            # Local libsql/sqlite file path
            path = Path(url)
            path.parent.mkdir(parents=True, exist_ok=True)
            conn = libsql.connect(str(path), auth_token=settings.database_auth_token)
            wrapped = _LibsqlConn(conn, sync_on_commit=False)
            wrapped.execute("PRAGMA foreign_keys = ON")
            return wrapped

    path = Path(db_path or settings.database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    if str(path) != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
    return conn


def get_db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

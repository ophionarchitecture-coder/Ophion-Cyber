from __future__ import annotations

import sqlite3
from pathlib import Path

from .utils import now_iso

MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"


def _ensure_migration_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
          version TEXT PRIMARY KEY,
          applied_at TEXT NOT NULL
        )
        """
    )
    conn.commit()


def applied_migrations(conn: sqlite3.Connection) -> list[str]:
    _ensure_migration_table(conn)
    rows = conn.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall()
    return [row["version"] for row in rows]


def apply_migrations(conn: sqlite3.Connection, migrations_dir: Path | None = None) -> list[str]:
    directory = migrations_dir or MIGRATIONS_DIR
    _ensure_migration_table(conn)
    applied = set(applied_migrations(conn))
    newly_applied: list[str] = []
    for path in sorted(directory.glob("*.sql")):
        if path.name.endswith(".down.sql"):
            continue
        version = path.stem
        if version in applied:
            continue
        script = path.read_text(encoding="utf-8")
        conn.executescript(script)
        conn.execute(
            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
            (version, now_iso()),
        )
        conn.commit()
        newly_applied.append(version)
    return newly_applied


def rollback_last(conn: sqlite3.Connection, migrations_dir: Path | None = None) -> str | None:
    directory = migrations_dir or MIGRATIONS_DIR
    versions = applied_migrations(conn)
    if not versions:
        return None
    version = versions[-1]
    down_path = directory / f"{version}.down.sql"
    if not down_path.exists():
        raise FileNotFoundError(f"Missing down migration for {version}")
    conn.executescript(down_path.read_text(encoding="utf-8"))
    conn.execute("DELETE FROM schema_migrations WHERE version = ?", (version,))
    conn.commit()
    return version

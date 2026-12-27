from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Ensure api package importable when run from apps/api
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ophion_api.cli import bootstrap_from_env
from ophion_api.config import settings
from ophion_api.db import connect, database_backend, validate_database_config
from ophion_api.main import app, initialize_database
from ophion_api.security import hash_password, normalize_email
from ophion_api.utils import now_iso


def _set(name, value):
    object.__setattr__(settings, name, value)


@pytest.fixture()
def temp_db_settings(tmp_path, monkeypatch):
    old = {k: getattr(settings, k) for k in [
        "environment","database_path","database_url","database_auth_token",
        "seed_demo_catalog","bootstrap_admin_email","bootstrap_admin_password","bootstrap_admin_name"
    ]}
    db = tmp_path / "test.db"
    monkeypatch.setenv("OPHION_ENV", "test")
    _set("environment", "test")
    _set("database_path", db)
    _set("database_url", "")
    _set("database_auth_token", "")
    _set("seed_demo_catalog", False)
    _set("bootstrap_admin_email", "")
    _set("bootstrap_admin_password", "")
    _set("bootstrap_admin_name", "OPHION Admin")
    initialize_database()
    try:
        yield db
    finally:
        for k, v in old.items():
            _set(k, v)


def test_production_requires_database_url(tmp_path):
    old = {k: getattr(settings, k) for k in ["environment","database_url","database_auth_token","database_path"]}
    try:
        _set("environment", "production")
        _set("database_path", tmp_path / "prod.db")
        _set("database_url", "")
        _set("database_auth_token", "")
        with pytest.raises(RuntimeError, match="OPHION_DATABASE_URL is required in production"):
            validate_database_config()
        with pytest.raises(RuntimeError, match="OPHION_DATABASE_URL is required in production"):
            connect()
    finally:
        for k,v in old.items(): _set(k,v)


def test_production_requires_database_auth_token(tmp_path):
    old = {k: getattr(settings, k) for k in ["environment","database_url","database_auth_token","database_path"]}
    try:
        _set("environment", "production")
        _set("database_path", tmp_path / "prod.db")
        _set("database_url", "libsql://example.turso.io")
        _set("database_auth_token", "")
        with pytest.raises(RuntimeError, match="OPHION_DATABASE_AUTH_TOKEN is required in production"):
            validate_database_config()
    finally:
        for k,v in old.items(): _set(k,v)


def test_production_rejects_non_remote_db_url(tmp_path):
    old = {k: getattr(settings, k) for k in ["environment","database_url","database_auth_token","database_path"]}
    try:
        _set("environment", "production")
        _set("database_path", tmp_path / "prod.db")
        _set("database_url", "file:///tmp/local.db")
        _set("database_auth_token", "token")
        with pytest.raises(RuntimeError, match="remote Turso/libSQL URL"):
            validate_database_config()
    finally:
        for k,v in old.items(): _set(k,v)


def test_bootstrap_missing_credentials_is_noop(temp_db_settings):
    _set("bootstrap_admin_email", "")
    _set("bootstrap_admin_password", "")
    result = bootstrap_from_env()
    assert result is None
    conn = connect()
    count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    conn.close()
    assert count == 0


def test_bootstrap_invalid_password_rejected(temp_db_settings):
    _set("bootstrap_admin_email", "admin@example.test")
    _set("bootstrap_admin_password", "short")
    result = bootstrap_from_env()
    assert result["status"] == "skipped"
    assert result["reason"] == "weak_password"
    conn = connect()
    count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    conn.close()
    assert count == 0


def test_bootstrap_success_creates_admin(temp_db_settings):
    _set("bootstrap_admin_email", "admin@example.test")
    _set("bootstrap_admin_password", "StrongPass123!")
    _set("bootstrap_admin_name", "Admin User")
    result = bootstrap_from_env()
    assert result["status"] == "created"
    assert result["email"] == "admin@example.test"
    conn = connect()
    row = conn.execute("SELECT email, platform_role, status, full_name FROM users WHERE email=?", ("admin@example.test",)).fetchone()
    membership = conn.execute("SELECT team_role FROM team_members WHERE user_id=?", (result["user_id"],)).fetchone()
    conn.close()
    assert row["platform_role"] == "security_admin"
    assert row["status"] == "active"
    assert row["full_name"] == "Admin User"
    assert membership["team_role"] == "owner"


def test_bootstrap_repeated_is_idempotent(temp_db_settings):
    _set("bootstrap_admin_email", "admin@example.test")
    _set("bootstrap_admin_password", "StrongPass123!")
    first = bootstrap_from_env()
    second = bootstrap_from_env()
    assert first["status"] == "created"
    assert second["status"] == "exists"
    conn = connect()
    count = conn.execute("SELECT COUNT(*) AS c FROM users WHERE email=?", ("admin@example.test",)).fetchone()["c"]
    conn.close()
    assert count == 1


def test_database_persistence_across_restart_local_sqlite(temp_db_settings):
    # create data
    conn = connect()
    now = now_iso()
    conn.execute("INSERT INTO teams (id,name,slug,description,created_at) VALUES (?,?,?,?,?)", ("t1","Core","core","",now))
    conn.execute(
        """INSERT INTO users (id,email,password_hash,full_name,headline,bio,location,profile_visibility,platform_role,status,created_at,updated_at)
        VALUES (?,?,?,?,?,'','','team','security_admin','active',?,?)""",
        ("u1", normalize_email("admin@example.test"), hash_password("StrongPass123!"), "Admin", "", now, now),
    )
    conn.commit()
    conn.close()

    # simulate restart: re-initialize and read from same DB path
    initialize_database()
    conn = connect()
    row = conn.execute("SELECT email FROM users WHERE id='u1'").fetchone()
    conn.close()
    assert row["email"] == "admin@example.test"


def test_health_endpoint_reports_local_sqlite_backend(temp_db_settings):
    client = TestClient(app)
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["database"]["backend"] == "sqlite-local"
    assert body["database"]["durable"] is False
    assert body["database"]["remote"] is False
    assert body["database"]["connected"] is True

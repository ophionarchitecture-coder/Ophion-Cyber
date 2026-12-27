from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ophion_api.config import settings
from ophion_api.db import connect
from ophion_api.main import app, initialize_database
from ophion_api.security import hash_password, normalize_email
from ophion_api.utils import now_iso


def _set_setting(name, value):
    object.__setattr__(settings, name, value)


@pytest.fixture()
def cross_origin_client(tmp_path, monkeypatch):
    origin = "https://ophion-web.onrender.com"
    db = tmp_path / "ophion.db"
    # env (for code paths that read env indirectly) and settings object
    monkeypatch.setenv("OPHION_DATABASE_PATH", str(db))
    monkeypatch.setenv("OPHION_ALLOWED_ORIGINS", origin)
    monkeypatch.setenv("OPHION_WEB_ORIGIN", origin)
    monkeypatch.setenv("OPHION_CROSS_ORIGIN_COOKIES", "true")
    monkeypatch.setenv("OPHION_COOKIE_SECURE", "true")
    monkeypatch.setenv("OPHION_SEED_CATALOG", "false")
    monkeypatch.setenv("OPHION_EVIDENCE_STORAGE_ENABLED", "false")

    old = {k: getattr(settings, k) for k in [
        "database_path","allowed_origins","web_origin","cross_origin_cookies","cookie_secure",
        "cookie_samesite","seed_demo_catalog","database_url","database_auth_token","evidence_storage_enabled"
    ]}
    _set_setting("database_path", db)
    _set_setting("allowed_origins", (origin,))
    _set_setting("web_origin", origin)
    _set_setting("cross_origin_cookies", True)
    _set_setting("cookie_secure", True)
    _set_setting("cookie_samesite", "")
    _set_setting("seed_demo_catalog", False)
    _set_setting("database_url", "")
    _set_setting("database_auth_token", "")
    _set_setting("evidence_storage_enabled", False)
    initialize_database()
    client = TestClient(app, base_url="https://ophion-api.onrender.com")
    try:
        yield client, origin, db
    finally:
        for k,v in old.items():
            _set_setting(k, v)


def _bootstrap_user(email, password, role="learner", user_id="u_learner"):
    conn = connect()
    now = now_iso()
    team_id = "t1"
    conn.execute("INSERT OR IGNORE INTO teams (id,name,slug,description,created_at) VALUES (?,?,?,?,?)", (team_id, "Core", "core", "", now))
    conn.execute(
        """INSERT OR REPLACE INTO users (id,email,password_hash,full_name,headline,bio,location,profile_visibility,platform_role,status,created_at,updated_at)
        VALUES (?,?,?,?,?,'','','team',?,'active',?,?)""",
        (user_id, normalize_email(email), hash_password(password), "User", "", role, now, now),
    )
    conn.execute("INSERT OR IGNORE INTO team_members (team_id,user_id,team_role,joined_at) VALUES (?,?,?,?)", (team_id, user_id, "member", now))
    conn.commit()
    conn.close()


def _login(client, origin, email, password):
    r = client.get("/api/v1/auth/csrf", headers={"Origin": origin})
    assert r.status_code == 200
    csrf = r.json()["csrf_token"]
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password}, headers={"Origin": origin, "X-CSRF-Token": csrf})
    return r


def test_cross_origin_login_session_persistence_and_restart(cross_origin_client):
    client, origin, db = cross_origin_client
    _bootstrap_user("learner@example.test", "StrongPass123!", role="learner", user_id="u_learner")
    r = _login(client, origin, "learner@example.test", "StrongPass123!")
    assert r.status_code == 200
    body = r.json()
    assert body["email"] == "learner@example.test"
    assert body["csrf_token"]
    assert client.cookies.get("ophion_session")
    assert client.cookies.get("ophion_csrf")
    # Cookie attributes (cross-origin HTTPS)
    set_cookie_headers = [v.lower() for v in r.headers.get_list("set-cookie")]
    session_cookies = [v for v in set_cookie_headers if "ophion_session=" in v]
    csrf_cookies = [v for v in set_cookie_headers if "ophion_csrf=" in v]
    assert session_cookies and csrf_cookies
    assert any("httponly" in v for v in session_cookies)
    assert any("secure" in v for v in session_cookies)
    assert any("samesite=none" in v for v in session_cookies)
    assert any("secure" in v for v in csrf_cookies)
    assert any("samesite=none" in v for v in csrf_cookies)

    # same client session works
    r = client.get("/api/v1/auth/me", headers={"Origin": origin})
    assert r.status_code == 200
    assert r.json()["email"] == "learner@example.test"

    # simulate restart/new process: new TestClient, same DB, same cookies
    client2 = TestClient(app, base_url="https://ophion-api.onrender.com")
    client2.cookies.set("ophion_session", client.cookies.get("ophion_session"))
    client2.cookies.set("ophion_csrf", client.cookies.get("ophion_csrf"))
    r = client2.get("/api/v1/auth/me", headers={"Origin": origin})
    assert r.status_code == 200
    assert r.json()["email"] == "learner@example.test"


def test_cross_origin_csrf_blocks_wrong_origin(cross_origin_client):
    client, origin, _db = cross_origin_client
    _bootstrap_user("learner@example.test", "StrongPass123!")
    r = client.get("/api/v1/auth/csrf", headers={"Origin": origin})
    csrf = r.json()["csrf_token"]
    r = client.post("/api/v1/auth/login", json={"email":"learner@example.test","password":"StrongPass123!"}, headers={"Origin":"https://evil.example.com","X-CSRF-Token":csrf})
    assert r.status_code == 403


def test_cross_origin_csrf_requires_token(cross_origin_client):
    client, origin, _db = cross_origin_client
    _bootstrap_user("learner@example.test", "StrongPass123!")
    client.get("/api/v1/auth/csrf", headers={"Origin": origin})
    r = client.post("/api/v1/auth/login", json={"email":"learner@example.test","password":"StrongPass123!"}, headers={"Origin":origin})
    assert r.status_code == 403


def test_authorization_denied_for_learner_on_admin_route(cross_origin_client):
    client, origin, _db = cross_origin_client
    _bootstrap_user("learner@example.test", "StrongPass123!", role="learner")
    r = _login(client, origin, "learner@example.test", "StrongPass123!")
    assert r.status_code == 200
    r = client.get("/api/v1/admin/users", headers={"Origin": origin})
    assert r.status_code == 403


def test_database_persists_across_restart(cross_origin_client):
    client, origin, db = cross_origin_client
    _bootstrap_user("admin@example.test", "StrongPass123!", role="security_admin", user_id="u_admin")
    # "restart" re-init with same path
    _set_setting("database_path", db)
    initialize_database()
    conn = connect()
    row = conn.execute("SELECT email, platform_role FROM users WHERE email=?", ("admin@example.test",)).fetchone()
    conn.close()
    assert row["email"] == "admin@example.test"
    assert row["platform_role"] == "security_admin"


def test_evidence_upload_disabled(cross_origin_client):
    client, origin, _db = cross_origin_client
    _bootstrap_user("learner@example.test", "StrongPass123!", role="learner")
    r = _login(client, origin, "learner@example.test", "StrongPass123!")
    assert r.status_code == 200
    csrf = client.cookies.get("ophion_csrf") or r.json().get("csrf_token")
    r = client.post("/api/v1/evidence", json={"title":"Test evidence","summary":"This is a valid evidence summary for the deployment test."}, headers={"Origin":origin,"X-CSRF-Token":csrf})
    assert r.status_code == 201
    eid = r.json()["id"]
    r = client.post(f"/api/v1/evidence/{eid}/files", files={"file": ("note.txt", b"hello", "text/plain")}, headers={"Origin":origin,"X-CSRF-Token":csrf})
    assert r.status_code == 503
    assert r.json()["code"] == "evidence_storage_unavailable"

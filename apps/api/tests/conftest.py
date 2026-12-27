from __future__ import annotations

import os
import shutil
import tempfile
import uuid
from pathlib import Path

import pytest

# Configure the app before importing it: isolated persistent test DB + evidence dir.
_TMP = Path(tempfile.mkdtemp(prefix="ophion-api-tests-"))
os.environ["OPHION_ENV"] = "test"
os.environ["OPHION_DATABASE_PATH"] = str(_TMP / "test.db")
os.environ["OPHION_EVIDENCE_DIR"] = str(_TMP / "evidence")
os.environ["OPHION_SEED_CATALOG"] = "true"
os.environ["OPHION_AI_PROVIDER"] = "disabled"
os.environ["OPHION_ALLOWED_ORIGINS"] = "http://localhost:3000"
os.environ["OPHION_WEB_ORIGIN"] = "http://localhost:3000"
os.environ["OPHION_SESSION_IDLE_MINUTES"] = "480"
os.environ["OPHION_SESSION_ABSOLUTE_HOURS"] = "24"
os.environ["OPHION_INVITE_TTL_HOURS"] = "72"
os.environ["OPHION_MAX_UPLOAD_BYTES"] = str(10 * 1024 * 1024)

from fastapi.testclient import TestClient  # noqa: E402

from ophion_api import cli  # noqa: E402
from ophion_api.db import connect  # noqa: E402
from ophion_api.main import app, initialize_database  # noqa: E402
from ophion_api.security import hash_password  # noqa: E402
from ophion_api.utils import now_iso  # noqa: E402

ORIGIN = "http://localhost:3000"
ADMIN_EMAIL = "admin@ophion.test"
ADMIN_PASSWORD = "OphionAdmin#2026"
ADMIN_NAME = "Ada Admin"
DEFAULT_PASSWORD = "OphionLearner#2026"


class ApiClient:
    """Thin test client that supplies Origin + double-submit CSRF on mutations."""

    def __init__(self) -> None:
        self.client = TestClient(app)
        self.user: dict | None = None

    def _csrf(self) -> str:
        token = self.client.cookies.get("ophion_csrf")
        if not token:
            response = self.client.get("/api/v1/auth/csrf")
            assert response.status_code == 200
            token = response.json()["csrf_token"]
        return token

    def _headers(self, extra: dict | None = None) -> dict:
        headers = {"Origin": ORIGIN, "X-CSRF-Token": self._csrf()}
        if extra:
            headers.update(extra)
        return headers

    def get(self, url: str, **kwargs):
        return self.client.get(url, **kwargs)

    def post(self, url: str, headers: dict | None = None, **kwargs):
        return self.client.post(url, headers=self._headers(headers), **kwargs)

    def patch(self, url: str, headers: dict | None = None, **kwargs):
        return self.client.patch(url, headers=self._headers(headers), **kwargs)

    def put(self, url: str, headers: dict | None = None, **kwargs):
        return self.client.put(url, headers=self._headers(headers), **kwargs)

    def delete(self, url: str, headers: dict | None = None, **kwargs):
        return self.client.delete(url, headers=self._headers(headers), **kwargs)

    def login(self, email: str, password: str) -> dict:
        response = self.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200, response.text
        self.user = response.json()
        return response.json()

    @property
    def csrf_cookie(self) -> str | None:
        return self.client.cookies.get("ophion_csrf")

    @property
    def session_cookie(self) -> str | None:
        return self.client.cookies.get("ophion_session")


def new_client() -> ApiClient:
    return ApiClient()


def db_rows(sql: str, params: tuple = ()) -> list[dict]:
    conn = connect()
    try:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def db_one(sql: str, params: tuple = ()) -> dict | None:
    rows = db_rows(sql, params)
    return rows[0] if rows else None


def db_scalar(sql: str, params: tuple = ()):
    row = db_one(sql, params)
    return next(iter(row.values())) if row else None


def db_execute(sql: str, params: tuple = ()) -> None:
    conn = connect()
    try:
        conn.execute(sql, params)
        conn.commit()
    finally:
        conn.close()


def _team_id() -> str:
    return db_scalar("SELECT id FROM teams ORDER BY created_at ASC LIMIT 1")


def bootstrap_admin() -> dict:
    rc = cli.main(["bootstrap", "--email", ADMIN_EMAIL, "--password", ADMIN_PASSWORD, "--name", ADMIN_NAME, "--team", "OPHION Core"])
    assert rc == 0
    user = db_one("SELECT * FROM users WHERE email = ?", (ADMIN_EMAIL,))
    assert user is not None
    return {"user_id": user["id"], "team_id": _team_id(), "email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}


def admin_session() -> tuple[ApiClient, dict]:
    info = bootstrap_admin()
    client = new_client()
    client.login(ADMIN_EMAIL, ADMIN_PASSWORD)
    return client, info


def create_team(name: str = "Alpha Team") -> str:
    conn = connect()
    try:
        team_id = "team-" + uuid.uuid4().hex[:10]
        slug = f"team-{uuid.uuid4().hex[:8]}"
        conn.execute(
            "INSERT INTO teams (id, name, slug, description, created_at) VALUES (?, ?, ?, '', ?)",
            (team_id, name, slug, now_iso()),
        )
        conn.commit()
        return team_id
    finally:
        conn.close()


def create_user(
    email: str,
    platform_role: str = "learner",
    team_id: str | None = None,
    full_name: str = "Test User",
    password: str = DEFAULT_PASSWORD,
    specialization_id: str | None = None,
    status: str = "active",
) -> str:
    conn = connect()
    try:
        user_id = "user-" + uuid.uuid4().hex[:10]
        now = now_iso()
        conn.execute(
            """
            INSERT INTO users (id, email, password_hash, full_name, headline, specialization_id, profile_visibility,
              platform_role, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, '', ?, 'team', ?, ?, ?, ?)
            """,
            (user_id, email.lower(), hash_password(password), full_name, specialization_id, platform_role, status, now, now),
        )
        conn.execute(
            "INSERT INTO team_members (team_id, user_id, team_role, joined_at) VALUES (?, ?, 'member', ?)",
            (team_id or _team_id(), user_id, now),
        )
        conn.commit()
        return user_id
    finally:
        conn.close()


def user_session(email: str, password: str = DEFAULT_PASSWORD) -> ApiClient:
    client = new_client()
    client.login(email, password)
    return client


def invite_and_accept(
    admin: ApiClient,
    email: str,
    platform_role: str,
    team_id: str,
    full_name: str,
    password: str = DEFAULT_PASSWORD,
    headline: str | None = None,
) -> tuple[ApiClient, dict, dict]:
    response = admin.post(
        "/api/v1/admin/invitations",
        json={"email": email, "platform_role": platform_role, "team_id": team_id},
    )
    assert response.status_code == 201, response.text
    invite = response.json()
    invite_path = invite["invite_path"]
    if "token=" in invite_path:
        token = invite_path.split("token=", 1)[1].split("&", 1)[0]
    else:
        token = invite_path.rsplit("/", 1)[-1]
    invitee = new_client()
    preview = invitee.get(f"/api/v1/auth/invitation/{token}")
    assert preview.status_code == 200, preview.text
    body = {"token": token, "full_name": full_name, "password": password}
    if headline:
        body["headline"] = headline
    accepted = invitee.post("/api/v1/auth/accept-invitation", json=body)
    assert accepted.status_code == 200, accepted.text
    invitee.user = accepted.json()
    return invitee, accepted.json(), invite


def audit_events(event_type: str | None = None) -> list[dict]:
    if event_type:
        return db_rows("SELECT * FROM audit_events WHERE event_type = ? ORDER BY id ASC", (event_type,))
    return db_rows("SELECT * FROM audit_events ORDER BY id ASC")


def reset_database() -> None:
    db_path = Path(os.environ["OPHION_DATABASE_PATH"])
    for suffix in ("", "-wal", "-shm", "-journal"):
        Path(str(db_path) + suffix).unlink(missing_ok=True)
    shutil.rmtree(os.environ["OPHION_EVIDENCE_DIR"], ignore_errors=True)
    initialize_database()


@pytest.fixture(autouse=True)
def _fresh_database():
    reset_database()
    yield


@pytest.fixture
def anon() -> ApiClient:
    return new_client()


@pytest.fixture
def admin() -> ApiClient:
    client, _ = admin_session()
    return client


def pytest_sessionfinish(session, exitstatus):  # noqa: ARG001
    shutil.rmtree(_TMP, ignore_errors=True)

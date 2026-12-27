from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from conftest import (
    ADMIN_EMAIL,
    ADMIN_PASSWORD,
    ORIGIN,
    audit_events,
    bootstrap_admin,
    create_user,
    db_execute,
    db_one,
    db_rows,
    db_scalar,
    invite_and_accept,
    new_client,
    admin_session,
    user_session,
)
from ophion_api.main import app
from ophion_api.security import hash_password


def test_public_overview_is_database_backed_and_honest(anon):
    response = anon.get("/api/v1/public/overview")
    assert response.status_code == 200
    data = response.json()
    assert data["product"]["name"] == "OPHION"
    assert data["counts"]["specializations"] == 8
    assert data["counts"]["career_paths"] == 8
    assert data["counts"]["published_challenges"] == 8
    assert data["counts"]["published_assessments"] == 8
    assert data["counts"]["launchable_labs"] == 0
    assert len(data["specializations"]) == 8
    slugs = {s["slug"] for s in data["specializations"]}
    assert slugs == {
        "penetration-testing",
        "blue-team-soc",
        "industrial-ot-security",
        "cloud-security",
        "digital-forensics-ir",
        "application-security",
        "malware-analysis",
        "grc-security-auditing",
    }
    caps = data["capabilities"]
    assert caps["cyber_range"]["status"] == "not_connected"
    assert caps["ai"]["status"] == "disabled"
    assert caps["evaluation_engine"]["status"] == "not_connected"
    assert caps["evidence_scanning"]["status"] == "not_available"


def test_unauthenticated_requests_get_problem_json(anon):
    for path in ("/api/v1/auth/me", "/api/v1/me/overview", "/api/v1/admin/users", "/api/v1/assessments", "/api/v1/labs"):
        response = anon.get(path)
        assert response.status_code == 401, path
        assert response.headers["content-type"].startswith("application/problem+json")
        body = response.json()
        assert body["status"] == 401
        assert body["code"] == "unauthenticated"
        assert body["title"] == "Authentication required"
        assert body["request_id"]
        assert response.headers["x-request-id"] == body["request_id"]
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert "x-frame-options" in response.headers


def test_unknown_routes_return_problem_json_and_request_id(anon):
    response = anon.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "not_found"
    assert body["request_id"] == response.headers["x-request-id"]


def test_csrf_is_required_on_mutations(anon):
    # No Origin header at all.
    response = anon.client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert response.status_code == 403
    assert response.json()["code"] == "csrf_failed"

    # Origin present, but no CSRF cookie/header.
    response = anon.client.post(
        "/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, headers={"Origin": ORIGIN}
    )
    assert response.status_code == 403

    # Wrong origin is rejected even with a valid double-submit token.
    csrf = anon.client.get("/api/v1/auth/csrf").json()["csrf_token"]
    response = anon.client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        headers={"Origin": "https://evil.example", "X-CSRF-Token": csrf},
    )
    assert response.status_code == 403
    assert response.json()["code"] == "csrf_failed"

    # Mismatched header and cookie are rejected.
    response = anon.client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        headers={"Origin": ORIGIN, "X-CSRF-Token": "not-the-cookie"},
    )
    assert response.status_code == 403
    reasons = [json.loads(e["metadata_json"])["reason"] for e in audit_events("csrf.rejected")]
    assert "origin_not_allowed" in reasons
    assert "csrf_token_mismatch" in reasons


def test_login_cookie_flags_and_session_bound_csrf(anon):
    bootstrap_admin()
    response = anon.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert response.status_code == 200
    assert response.json()["platform_role"] == "security_admin"
    set_cookies = response.headers.get_list("set-cookie")
    session_cookie = next(c for c in set_cookies if c.startswith("ophion_session="))
    csrf_cookie = next(c for c in set_cookies if c.startswith("ophion_csrf="))
    assert "HttpOnly" in session_cookie
    assert "SameSite=lax" in session_cookie
    assert "Path=/" in session_cookie
    assert "HttpOnly" not in csrf_cookie

    # Session and CSRF hashes (never raw tokens) are stored in the database.
    stored = db_one("SELECT * FROM sessions ORDER BY created_at DESC LIMIT 1")
    assert stored["token_hash"] != anon.session_cookie
    assert len(stored["token_hash"]) == 64
    assert stored["csrf_token_hash"] != anon.csrf_cookie

    me = anon.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["permissions"]["admin_write"] is True
    assert me.json()["teams"][0]["team_role"] == "owner"

    # A valid cookie+header pair that is NOT bound to the session is rejected.
    other = new_client()
    other_token = other.client.get("/api/v1/auth/csrf").json()["csrf_token"]
    raw = TestClient(app)
    response = raw.post(
        "/api/v1/auth/logout",
        headers={
            "Origin": ORIGIN,
            "X-CSRF-Token": other_token,
            "Cookie": f"ophion_session={anon.session_cookie}; ophion_csrf={other_token}",
        },
    )
    assert response.status_code == 403
    assert response.json()["code"] == "csrf_failed"
    reasons = [json.loads(e["metadata_json"])["reason"] for e in audit_events("csrf.rejected")]
    assert "csrf_session_mismatch" in reasons

    # CSRF endpoint rotates a missing/foreign CSRF cookie to match the live session.
    rotated = TestClient(app).get("/api/v1/auth/csrf", headers={"Cookie": f"ophion_session={anon.session_cookie}"})
    assert rotated.status_code == 200
    rotated_token = rotated.json()["csrf_token"]
    assert rotated.headers.get_list("set-cookie")
    session_hash = db_one("SELECT csrf_token_hash FROM sessions ORDER BY created_at DESC LIMIT 1")["csrf_token_hash"]
    from ophion_api.security import hash_token

    assert hash_token(rotated_token) == session_hash
    # The original client's old CSRF token is now stale until it refreshes.
    stale = anon.post("/api/v1/auth/logout")
    assert stale.status_code == 403
    refreshed = anon.client.get("/api/v1/auth/csrf")
    assert refreshed.status_code == 200
    assert refreshed.json()["csrf_token"] == anon.csrf_cookie
    assert anon.post("/api/v1/auth/logout").status_code == 200


def test_failed_logins_are_rate_limited_and_audited(anon):
    bootstrap_admin()
    anon.client.get("/api/v1/auth/csrf")
    for i in range(10):
        response = anon.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": "WrongPassword#1"})
        assert response.status_code == 401, i
        assert response.json()["code"] == "invalid_credentials"
    blocked = anon.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "rate_limited"
    assert "retry-after" in blocked.headers
    failed = audit_events("auth.login_failed")
    assert len(failed) == 10
    dump = json.dumps(audit_events())
    assert "WrongPassword#1" not in dump
    assert ADMIN_PASSWORD not in dump


def test_unknown_email_and_wrong_password_look_identical(anon):
    response = anon.post("/api/v1/auth/login", json={"email": "nobody@ophion.test", "password": "Whatever#123"})
    assert response.status_code == 401
    assert response.json()["title"] == "Sign-in failed"
    assert response.json()["detail"] == "Invalid email or password."


def test_logout_revokes_session_and_old_cookie_is_rejected(anon):
    bootstrap_admin()
    anon.login(ADMIN_EMAIL, ADMIN_PASSWORD)
    old_session = anon.session_cookie
    assert old_session
    logout = anon.post("/api/v1/auth/logout")
    assert logout.status_code == 200
    assert anon.get("/api/v1/auth/me").status_code == 401
    reused = TestClient(app).get("/api/v1/auth/me", headers={"Cookie": f"ophion_session={old_session}"})
    assert reused.status_code == 401
    assert audit_events("auth.logout")
    assert audit_events("auth.session_rejected")


def test_suspension_revokes_access_and_blocks_login(anon, admin):
    user_id = create_user("sam@ophion.test", "learner", full_name="Sam Learner")
    learner = user_session("sam@ophion.test")
    assert learner.get("/api/v1/auth/me").status_code == 200

    suspend = admin.patch(f"/api/v1/admin/users/{user_id}", json={"status": "suspended"})
    assert suspend.status_code == 200, suspend.text
    assert suspend.json()["sessions_revoked"] == 1
    assert learner.get("/api/v1/auth/me").status_code == 401

    blocked = new_client()
    response = blocked.post("/api/v1/auth/login", json={"email": "sam@ophion.test", "password": "OphionLearner#2026"})
    assert response.status_code == 403
    assert response.json()["code"] == "account_suspended"

    reactivate = admin.patch(f"/api/v1/admin/users/{user_id}", json={"status": "active"})
    assert reactivate.status_code == 200
    blocked.login("sam@ophion.test", "OphionLearner#2026")
    assert blocked.get("/api/v1/auth/me").status_code == 200


def test_invitation_only_registration_flow(admin):
    team_id = db_scalar("SELECT id FROM teams LIMIT 1")
    # No open self-registration endpoint exists.
    assert new_client().post("/api/v1/auth/register", json={"email": "x@ophion.test"}).status_code in (404, 405)

    invite = admin.post(
        "/api/v1/admin/invitations",
        json={"email": "New.Analyst@ophion.test", "platform_role": "content_author", "team_id": team_id},
    )
    assert invite.status_code == 201, invite.text
    payload = invite.json()
    invite_path = payload["invite_path"]
    token = invite_path.split("token=", 1)[1].split("&", 1)[0] if "token=" in invite_path else invite_path.rsplit("/", 1)[-1]
    assert payload["invite_url"] == "http://localhost:3000" + payload["invite_path"]
    stored = db_one("SELECT * FROM invitations WHERE id = ?", (payload["invitation"]["id"],))
    assert stored["email"] == "new.analyst@ophion.test"
    assert stored["token_hash"] != token
    assert len(stored["token_hash"]) == 64
    assert token not in json.dumps(audit_events())

    invitee = new_client()
    preview = invitee.get(f"/api/v1/auth/invitation/{token}")
    assert preview.status_code == 200
    assert preview.json()["email"] == "new.analyst@ophion.test"
    assert preview.json()["platform_role"] == "content_author"
    assert preview.json()["team_name"] == "OPHION Core"

    # Password policy is enforced server-side.
    weak = invitee.post("/api/v1/auth/accept-invitation", json={"token": token, "full_name": "Nova Analyst", "password": "short1"})
    assert weak.status_code == 422
    weak_fields = {e["field"] for e in weak.json()["errors"]}
    assert "password" in weak_fields
    contains_email = invitee.post(
        "/api/v1/auth/accept-invitation",
        json={"token": token, "full_name": "Nova Analyst", "password": "New.Analyst#2026"},
    )
    assert contains_email.status_code == 422

    accepted = invitee.post(
        "/api/v1/auth/accept-invitation",
        json={"token": token, "full_name": "Nova Analyst", "password": "AnalystStrong#2026", "headline": "AppSec author"},
    )
    assert accepted.status_code == 200, accepted.text
    profile = accepted.json()
    assert profile["email"] == "new.analyst@ophion.test"
    assert profile["full_name"] == "Nova Analyst"
    assert profile["platform_role"] == "content_author"
    assert profile["permissions"]["content_write"] is True
    assert profile["permissions"]["admin_write"] is False
    assert profile["teams"][0]["team_name"] == "OPHION Core"
    assert invitee.get("/api/v1/auth/me").status_code == 200

    # Single use.
    again = new_client().post(
        "/api/v1/auth/accept-invitation",
        json={"token": token, "full_name": "Nova Analyst", "password": "AnalystStrong#2026"},
    )
    assert again.status_code == 404
    assert again.json()["code"] == "invitation_invalid"

    # Accepted invitation cannot be revoked; inviting an existing email is rejected.
    revoke = admin.post(f"/api/v1/admin/invitations/{payload['invitation']['id']}/revoke")
    assert revoke.status_code == 409
    duplicate = admin.post(
        "/api/v1/admin/invitations",
        json={"email": "new.analyst@ophion.test", "platform_role": "learner", "team_id": team_id},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "user_exists"

    notifications = invitee.get("/api/v1/notifications").json()
    assert notifications["unread_count"] == 1
    assert notifications["items"][0]["title"] == "Welcome to OPHION"
    assert audit_events("auth.invitation_accepted")
    assert audit_events("auth.registered")


def test_revoked_invitation_cannot_be_used_or_accepted(admin):
    team_id = db_scalar("SELECT id FROM teams LIMIT 1")
    created = admin.post("/api/v1/admin/invitations", json={"email": "temp@ophion.test", "platform_role": "learner", "team_id": team_id})
    token = (lambda p: p.split("token=", 1)[1].split("&", 1)[0] if "token=" in p else p.rsplit("/", 1)[-1])(created.json()["invite_path"])
    inv_id = created.json()["invitation"]["id"]
    revoked = admin.post(f"/api/v1/admin/invitations/{inv_id}/revoke")
    assert revoked.status_code == 200
    assert new_client().get(f"/api/v1/auth/invitation/{token}").status_code == 404
    response = new_client().post(
        "/api/v1/auth/accept-invitation",
        json={"token": token, "full_name": "Temp User", "password": "StrongPass#2026x"},
    )
    assert response.status_code == 404
    assert admin.post(f"/api/v1/admin/invitations/{inv_id}/revoke").status_code == 409


def test_accept_invitation_requires_csrf(admin):
    team_id = db_scalar("SELECT id FROM teams LIMIT 1")
    invite_path = admin.post(
        "/api/v1/admin/invitations", json={"email": "nocsrf@ophion.test", "platform_role": "learner", "team_id": team_id}
    ).json()["invite_path"]
    token = invite_path.split("token=", 1)[1].split("&", 1)[0] if "token=" in invite_path else invite_path.rsplit("/", 1)[-1]
    raw = TestClient(app)
    response = raw.post(
        "/api/v1/auth/accept-invitation",
        json={"token": token, "full_name": "No CSRF", "password": "StrongPass#2026x"},
        headers={"Origin": ORIGIN},
    )
    assert response.status_code == 403
    assert db_one("SELECT id FROM users WHERE email = 'nocsrf@ophion.test'") is None


def test_profile_update_rejects_privilege_fields_and_validates(admin):
    team_id = db_scalar("SELECT id FROM teams LIMIT 1")
    learner, profile, _ = invite_and_accept(admin, "pat@ophion.test", "learner", team_id, "Pat Learner")

    escalated = learner.patch("/api/v1/me/profile", json={"platform_role": "security_admin"})
    assert escalated.status_code == 422
    assert escalated.json()["code"] == "validation_error"

    bad_spec = learner.patch("/api/v1/me/profile", json={"specialization_id": "spec-does-not-exist"})
    assert bad_spec.status_code == 422
    assert bad_spec.json()["errors"][0]["field"] == "specialization_id"

    updated = learner.patch(
        "/api/v1/me/profile",
        json={"full_name": "Pat Practicioner", "headline": "Blue team builder", "bio": "Learning detection.", "location": "Remote", "specialization_id": "spec-blue-team", "profile_visibility": "private"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["full_name"] == "Pat Practicioner"
    assert updated.json()["platform_role"] == "learner"
    assert updated.json()["specialization_id"] == "spec-blue-team"
    row = db_one("SELECT * FROM users WHERE email = 'pat@ophion.test'")
    assert row["platform_role"] == "learner"
    events = audit_events("profile.updated")
    assert len(events) == 1
    assert json.loads(events[0]["metadata_json"])["fields"] == ["bio", "full_name", "headline", "location", "profile_visibility", "specialization_id"]


def test_bootstrap_cli_is_idempotent_against_duplicate_email(capsys):
    bootstrap_admin()
    rc = __import__("ophion_api.cli", fromlist=["main"]).main(
        ["bootstrap", "--email", ADMIN_EMAIL, "--password", ADMIN_PASSWORD, "--name", "Duplicate Admin"]
    )
    assert rc == 1
    assert "already exists" in capsys.readouterr().err
    assert db_scalar("SELECT COUNT(*) FROM users") == 1

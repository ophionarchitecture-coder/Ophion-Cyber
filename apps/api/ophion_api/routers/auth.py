from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, Request, Response

from ..audit import write_audit
from ..config import settings
from ..db import get_db
from ..deps import CurrentUser, get_current_user
from ..errors import ProblemError, field_error
from ..schemas import AcceptInvitationIn, CsrfOut, LoginIn
from ..security import (
    DUMMY_PASSWORD_HASH,
    audit_denied,
    clear_auth_cookies,
    client_ip,
    constant_time_equal,
    create_session,
    find_session,
    hash_password,
    hash_token,
    login_is_rate_limited,
    new_token,
    normalize_email,
    record_login_attempt,
    revoke_session_by_token,
    set_auth_cookies,
    set_csrf_cookie,
    validate_invitation,
    validate_password,
    verify_password,
)
from ..services.notifications import create_notification
from ..services.users import user_payload
from ..utils import now_iso, utcnow

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.get("/csrf", response_model=CsrfOut)
def get_csrf(request: Request, response: Response, conn=Depends(get_db)) -> dict:
    """Return the double-submit CSRF token, establishing or rotating it if needed."""
    cookie = request.cookies.get(settings.csrf_cookie)
    session_token = request.cookies.get(settings.session_cookie)
    session = find_session(conn, session_token) if session_token else None
    if session and (not cookie or not constant_time_equal(hash_token(cookie), session["csrf_token_hash"])):
        token = new_token()
        conn.execute(
            "UPDATE sessions SET csrf_token_hash = ? WHERE id = ? AND revoked_at IS NULL",
            (hash_token(token), session["id"]),
        )
        set_csrf_cookie(response, token)
        return {"csrf_token": token}
    if not cookie:
        token = new_token()
        set_csrf_cookie(response, token)
        return {"csrf_token": token}
    return {"csrf_token": cookie}


@router.post("/login")
def login(payload: LoginIn, request: Request, response: Response, conn=Depends(get_db)) -> dict:
    email = normalize_email(payload.email)
    ip = client_ip(request)
    if not email or len(email) > 254:
        raise ProblemError(401, "Sign-in failed", "Invalid email or password.", code="invalid_credentials")
    if login_is_rate_limited(conn, email, ip):
        raise ProblemError(
            429,
            "Too many sign-in attempts",
            "Too many failed sign-in attempts. Wait a few minutes and try again.",
            code="rate_limited",
            headers={"Retry-After": "300"},
        )
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    password_ok = verify_password(row["password_hash"] if row else DUMMY_PASSWORD_HASH, payload.password)
    if not row or not password_ok:
        record_login_attempt(conn, email, ip, False)
        conn.commit()
        audit_denied("auth.login_failed", request, actor_email=email, target_type="user", metadata={"reason": "invalid_credentials"})
        raise ProblemError(401, "Sign-in failed", "Invalid email or password.", code="invalid_credentials")
    if row["status"] != "active":
        record_login_attempt(conn, email, ip, False)
        conn.commit()
        audit_denied(
            "auth.login_blocked",
            request,
            actor_id=row["id"],
            actor_email=email,
            target_type="user",
            target_id=row["id"],
            metadata={"reason": "suspended"},
        )
        raise ProblemError(403, "Account unavailable", "This account is suspended. Contact a team administrator.", code="account_suspended")

    record_login_attempt(conn, email, ip, True)
    session_token, csrf_token, _ = create_session(conn, request, row["id"])
    conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now_iso(), row["id"]))
    write_audit(
        conn,
        "auth.login",
        actor_id=row["id"],
        actor_email=row["email"],
        target_type="session",
        request_id=request.state.request_id,
        ip=ip,
    )
    result = user_payload(conn, row["id"]) or {}
    result["csrf_token"] = csrf_token
    conn.commit()
    set_auth_cookies(response, session_token, csrf_token)
    return result


@router.post("/logout")
def logout(request: Request, response: Response, conn=Depends(get_db)) -> dict:
    token = request.cookies.get(settings.session_cookie)
    if token:
        session = find_session(conn, token)
        if session:
            revoke_session_by_token(conn, token, session["user_id"])
            write_audit(
                conn,
                "auth.logout",
                actor_id=session["user_id"],
                actor_email=session["email"],
                target_type="session",
                target_id=session["id"],
                request_id=request.state.request_id,
                ip=client_ip(request),
            )
            conn.commit()
    clear_auth_cookies(response)
    return {"ok": True}


@router.get("/me")
def me(user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    payload = user_payload(conn, user.id)
    if not payload:
        raise ProblemError(401, "Authentication required", "Sign in to continue.", code="unauthenticated")
    return payload


@router.get("/invitation/{token}")
def invitation_preview(token: str, conn=Depends(get_db)) -> dict:
    if len(token) < 16 or len(token) > 256:
        raise ProblemError(404, "Invitation unavailable", "This invitation is invalid, expired, revoked, or already used.", code="invitation_invalid")
    invitation = validate_invitation(conn, token)
    if not invitation:
        raise ProblemError(404, "Invitation unavailable", "This invitation is invalid, expired, revoked, or already used.", code="invitation_invalid")
    team = conn.execute("SELECT name FROM teams WHERE id = ?", (invitation["team_id"],)).fetchone()
    return {
        "email": invitation["email"],
        "platform_role": invitation["platform_role"],
        "team_name": team["name"] if team else "OPHION Team",
        "expires_at": invitation["expires_at"],
    }


@router.post("/accept-invitation")
def accept_invitation(payload: AcceptInvitationIn, request: Request, response: Response, conn=Depends(get_db)) -> dict:
    ip = client_ip(request)
    invitation = validate_invitation(conn, payload.token)
    if not invitation:
        raise ProblemError(404, "Invitation unavailable", "This invitation is invalid, expired, revoked, or already used.", code="invitation_invalid")

    errors: list[dict[str, str]] = []
    for message in validate_password(payload.password):
        errors.append(field_error("password", message, "password_policy"))
    local_part = invitation["email"].split("@")[0]
    if len(local_part) >= 3 and local_part.lower() in payload.password.lower():
        errors.append(field_error("password", "Password must not contain your email address.", "password_policy"))
    if errors:
        raise ProblemError(422, "Validation failed", "Password does not meet the requirements.", code="validation_error", errors=errors)

    existing = conn.execute("SELECT id FROM users WHERE email = ?", (invitation["email"],)).fetchone()
    if existing:
        raise ProblemError(409, "Account already exists", "An account with this email already exists. Sign in instead.", code="account_exists")

    now = now_iso()
    user_id = secrets.token_hex(12)
    conn.execute(
        """
        INSERT INTO users (id, email, password_hash, full_name, headline, specialization_id, profile_visibility,
          platform_role, status, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, NULL, 'team', ?, 'active', ?, ?)
        """,
        (user_id, invitation["email"], hash_password(payload.password), payload.full_name, (payload.headline or "").strip(), invitation["platform_role"], now, now),
    )
    conn.execute(
        "INSERT INTO team_members (team_id, user_id, team_role, joined_at) VALUES (?, ?, 'member', ?)",
        (invitation["team_id"], user_id, now),
    )
    cur = conn.execute(
        "UPDATE invitations SET accepted_at = ? WHERE id = ? AND accepted_at IS NULL AND revoked_at IS NULL",
        (now, invitation["id"]),
    )
    if cur.rowcount != 1:
        conn.rollback()
        raise ProblemError(409, "Invitation unavailable", "This invitation has already been used or revoked.", code="invitation_invalid")

    session_token, csrf_token, _ = create_session(conn, request, user_id)
    conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now, user_id))
    write_audit(
        conn,
        "auth.invitation_accepted",
        actor_id=user_id,
        actor_email=invitation["email"],
        target_type="invitation",
        target_id=invitation["id"],
        request_id=request.state.request_id,
        ip=ip,
        metadata={"platform_role": invitation["platform_role"], "team_id": invitation["team_id"]},
    )
    write_audit(
        conn,
        "auth.registered",
        actor_id=user_id,
        actor_email=invitation["email"],
        target_type="user",
        target_id=user_id,
        request_id=request.state.request_id,
        ip=ip,
        metadata={"via": "invitation", "platform_role": invitation["platform_role"]},
    )
    create_notification(
        conn,
        user_id,
        "Welcome to OPHION",
        "Your team account is active. Start with your dashboard to choose a career path, browse challenges, or take an assessment.",
        kind="success",
        link="/app",
    )
    result = user_payload(conn, user_id) or {}
    result["csrf_token"] = csrf_token
    conn.commit()
    set_auth_cookies(response, session_token, csrf_token)
    return result

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import timedelta
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Request, Response

from .config import settings
from .db import connect
from .utils import now_iso, parse_iso, utcnow

# Argon2id with a tuned local-alpha memory cost; OWASP-aligned minimum lengths.
_ph = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2, hash_len=32, salt_len=16)

PLATFORM_ROLES = (
    "learner",
    "content_author",
    "content_approver",
    "lab_operator",
    "assessor",
    "security_admin",
    "auditor",
)
ADMIN_ROLES = ("security_admin", "auditor")
CONTENT_ROLES = ("content_author", "content_approver", "security_admin")
LAB_ROLES = ("lab_operator", "security_admin")
SESSION_COOKIE_MAX_AGE = 60 * 60 * 24
# Used to equalize timing when an email is not registered.
DUMMY_PASSWORD_HASH = _ph.hash("ophion-timing-equalization-placeholder")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_email(email: str) -> bool:
    if not email or len(email) > 254:
        return False
    return bool(re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", email))


def validate_password(password: str) -> list[str]:
    errors: list[str] = []
    if len(password) < 12:
        errors.append("Password must be at least 12 characters.")
    if len(password) > 128:
        errors.append("Password must be at most 128 characters.")
    if not re.search(r"[A-Za-z]", password):
        errors.append("Password must include at least one letter.")
    if not re.search(r"\d", password):
        errors.append("Password must include at least one number.")
    return errors


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, ValueError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def constant_time_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def create_session(conn, request: Request, user_id: str) -> tuple[str, str, str]:
    session_token = new_token()
    csrf_token = new_token()
    now = utcnow()
    expires = now + timedelta(hours=settings.session_absolute_hours)
    conn.execute(
        """
        INSERT INTO sessions (id, user_id, token_hash, csrf_token_hash, created_at, last_seen_at, expires_at, ip, user_agent)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            secrets.token_hex(16),
            user_id,
            hash_token(session_token),
            hash_token(csrf_token),
            now.isoformat(),
            now.isoformat(),
            expires.isoformat(),
            request.client.host if request.client else "",
            (request.headers.get("user-agent") or "")[:300],
        ),
    )
    return session_token, csrf_token, expires.isoformat()


def set_csrf_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.csrf_cookie,
        value=token,
        httponly=False,
        secure=settings.effective_cookie_secure,
        samesite=settings.cookie_samesite_value,
        max_age=SESSION_COOKIE_MAX_AGE,
        path="/",
    )


def client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def set_auth_cookies(response: Response, session_token: str, csrf_token: str) -> None:
    response.set_cookie(
        key=settings.session_cookie,
        value=session_token,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.cookie_samesite_value,
        max_age=SESSION_COOKIE_MAX_AGE,
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie,
        value=csrf_token,
        httponly=False,
        secure=settings.effective_cookie_secure,
        samesite=settings.cookie_samesite_value,
        max_age=SESSION_COOKIE_MAX_AGE,
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(settings.session_cookie, path="/", secure=settings.effective_cookie_secure, samesite=settings.cookie_samesite_value)
    response.delete_cookie(settings.csrf_cookie, path="/", secure=settings.effective_cookie_secure, samesite=settings.cookie_samesite_value)


def find_session(conn, session_token: str) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT s.*, u.email, u.full_name, u.platform_role, u.status AS user_status
        FROM sessions s JOIN users u ON u.id = s.user_id
        WHERE s.token_hash = ?
        """,
        (hash_token(session_token),),
    ).fetchone()
    if not row:
        return None
    now = utcnow()
    if row["revoked_at"] or row["user_status"] != "active":
        return None
    try:
        expires_at = parse_iso(row["expires_at"])
        last_seen = parse_iso(row["last_seen_at"])
    except ValueError:
        return None
    if now >= expires_at:
        return None
    if now - last_seen > timedelta(minutes=settings.session_idle_minutes):
        return None
    return {key: row[key] for key in row.keys()}


def revoke_session_by_token(conn, session_token: str, user_id: str) -> bool:
    cur = conn.execute(
        "UPDATE sessions SET revoked_at = ? WHERE token_hash = ? AND user_id = ? AND revoked_at IS NULL",
        (now_iso(), hash_token(session_token), user_id),
    )
    return cur.rowcount > 0


def revoke_all_user_sessions(conn, user_id: str, *, except_session_id: str | None = None) -> int:
    if except_session_id:
        cur = conn.execute(
            "UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL AND id != ?",
            (now_iso(), user_id, except_session_id),
        )
    else:
        cur = conn.execute(
            "UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL",
            (now_iso(), user_id),
        )
    return cur.rowcount


def issue_invitation(conn, email: str, role: str, team_id: str, invited_by: str) -> tuple[str, dict[str, Any]]:
    token = secrets.token_urlsafe(32)
    invitation_id = secrets.token_hex(16)
    now = utcnow()
    expires = now + timedelta(hours=settings.invitation_ttl_hours)
    conn.execute(
        """
        INSERT INTO invitations (id, email, platform_role, team_id, token_hash, invited_by, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (invitation_id, normalize_email(email), role, team_id, hash_token(token), invited_by, expires.isoformat(), now.isoformat()),
    )
    row = conn.execute("SELECT * FROM invitations WHERE id = ?", (invitation_id,)).fetchone()
    return token, dict(row)


def validate_invitation(conn, raw_token: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM invitations WHERE token_hash = ?", (hash_token(raw_token),)).fetchone()
    if not row:
        return None
    if row["accepted_at"] or row["revoked_at"]:
        return None
    try:
        if utcnow() >= parse_iso(row["expires_at"]):
            return None
    except ValueError:
        return None
    return {key: row[key] for key in row.keys()}


def login_is_rate_limited(conn, email: str, ip: str) -> bool:
    since = (utcnow() - timedelta(minutes=10)).isoformat()
    row = conn.execute(
        "SELECT COUNT(*) AS count FROM login_attempts WHERE email = ? AND ip = ? AND success = 0 AND attempted_at >= ?",
        (normalize_email(email), ip, since),
    ).fetchone()
    return bool(row and row["count"] >= 10)


def record_login_attempt(conn, email: str, ip: str, success: bool) -> None:
    conn.execute(
        "INSERT INTO login_attempts (email, ip, success, attempted_at) VALUES (?, ?, ?, ?)",
        (normalize_email(email), ip, 1 if success else 0, now_iso()),
    )
    # Housekeeping: retain only the last 24 hours of attempts.
    conn.execute("DELETE FROM login_attempts WHERE attempted_at < ?", ((utcnow() - timedelta(days=1)).isoformat(),))


def write_csrf_cookie_if_missing(request: Request, response: Response) -> str | None:

    existing = request.cookies.get(settings.csrf_cookie)
    if existing:
        return existing
    token = new_token()
    response.set_cookie(
        key=settings.csrf_cookie,
        value=token,
        httponly=False,
        secure=settings.effective_cookie_secure,
        samesite=settings.cookie_samesite_value,
        max_age=SESSION_COOKIE_MAX_AGE,
        path="/",
    )
    return token


def validate_origin(request: Request) -> bool:
    origin = request.headers.get("origin")
    if not origin:
        referer = request.headers.get("referer")
        if referer:
            from urllib.parse import urlparse

            parsed = urlparse(referer)
            origin = f"{parsed.scheme}://{parsed.netloc}"
    return bool(origin and origin.rstrip("/") in {o.rstrip("/") for o in settings.allowed_origins})


def check_csrf(conn, request: Request) -> tuple[bool, str]:
    """Validate origin + double-submit CSRF token + session-bound CSRF hash."""
    if not validate_origin(request):
        return False, "Request origin is not allowed."
    cookie_token = request.cookies.get(settings.csrf_cookie)
    header_token = request.headers.get("x-csrf-token")
    if not cookie_token or not header_token or not constant_time_equal(cookie_token, header_token):
        return False, "CSRF token is missing or invalid."
    session_cookie = request.cookies.get(settings.session_cookie)
    if session_cookie:
        session = find_session(conn, session_cookie)
        if session and not constant_time_equal(hash_token(header_token), session["csrf_token_hash"]):
            return False, "CSRF token does not match this session."
    return True, ""


def rotate_csrf_for_session(conn, session_token: str, csrf_token: str) -> None:
    conn.execute(
        "UPDATE sessions SET csrf_token_hash = ? WHERE token_hash = ? AND revoked_at IS NULL",
        (hash_token(csrf_token), hash_token(session_token)),
    )


def audit_denied(event_type: str, request: Request, *, actor_id: str | None = None, actor_email: str = "", target_type: str = "", target_id: str = "", metadata: dict[str, Any] | None = None, detail: str = "") -> None:
    """Persist a denied/failed audit event in its own transaction before raising."""
    conn = connect()
    try:
        from .audit import write_audit

        write_audit(
            conn,
            event_type,
            outcome="denied",
            actor_id=actor_id,
            actor_email=actor_email,
            target_type=target_type,
            target_id=target_id,
            request_id=getattr(request.state, "request_id", ""),
            ip=request.client.host if request.client else "",
            metadata=metadata or {},
        )
        conn.commit()
    finally:
        conn.close()

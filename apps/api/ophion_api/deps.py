from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from fastapi import Depends, Request

from .db import get_db
from .errors import ProblemError
from .security import (
    PLATFORM_ROLES,
    audit_denied,
    find_session,
)
from .config import settings
from .utils import now_iso


@dataclass
class CurrentUser:
    id: str
    email: str
    full_name: str
    platform_role: str
    session_id: str
    session_csrf_hash: str

    @property
    def has_admin_access(self) -> bool:
        return self.platform_role in ("security_admin", "auditor")


def _user_from_session(conn, session: dict) -> CurrentUser:
    return CurrentUser(
        id=session["user_id"],
        email=session["email"],
        full_name=session["full_name"],
        platform_role=session["platform_role"],
        session_id=session["id"],
        session_csrf_hash=session["csrf_token_hash"],
    )


def get_current_user_optional(request: Request, conn=Depends(get_db)) -> CurrentUser | None:
    token = request.cookies.get(settings.session_cookie)
    if not token:
        return None
    session = find_session(conn, token)
    if not session:
        return None
    return _user_from_session(conn, session)


def get_current_user(request: Request, conn=Depends(get_db)) -> CurrentUser:
    token = request.cookies.get(settings.session_cookie)
    user = get_current_user_optional(request, conn)
    if not user:
        # Record invalid/expired session attempts without leaking detail.
        if token:
            audit_denied("auth.session_rejected", request, target_type="session", target_id="unknown", detail="Session expired or invalid")
        raise ProblemError(401, "Authentication required", "Sign in to continue.", code="unauthenticated")
    return user


def require_roles(*roles: str) -> Callable:
    allowed = set(roles)

    def dependency(request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> CurrentUser:
        if user.platform_role not in allowed:
            audit_denied(
                "authz.denied",
                request,
                actor_id=user.id,
                actor_email=user.email,
                target_type="route",
                target_id=request.url.path,
                metadata={"role": user.platform_role, "required_roles": sorted(allowed)},
            )
            raise ProblemError(403, "Forbidden", "You do not have permission to perform this action.", code="forbidden")
        return user

    return dependency


def deny(request: Request, user: CurrentUser, event_type: str, detail: str, *, target_type: str = "", target_id: str = "", metadata: dict | None = None) -> None:
    audit_denied(
        event_type,
        request,
        actor_id=user.id,
        actor_email=user.email,
        target_type=target_type,
        target_id=target_id,
        metadata=metadata or {},
    )
    raise ProblemError(403, "Forbidden", detail, code="forbidden")

from __future__ import annotations

import json
import re
import secrets
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import ValidationError

from ..audit import verify_audit_chain, write_audit
from ..config import settings
from ..db import get_db
from ..deps import CurrentUser, deny, require_roles
from ..errors import ProblemError, field_error
from ..schemas import (
    AssessmentCreateIn,
    AssessmentUpdateIn,
    ChallengeCreateIn,
    ChallengeUpdateIn,
    InvitationCreateIn,
    LabCreateIn,
    LabUpdateIn,
    QuestionCreateIn,
    TeamCreateIn,
    UserUpdateIn,
)
from ..security import (
    client_ip,
    issue_invitation,
    normalize_email,
    revoke_all_user_sessions,
)
from ..services.notifications import create_notification
from ..utils import now_iso, parse_iso, utcnow

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])

READ_CONTENT = ("security_admin", "auditor", "content_author", "content_approver")
WRITE_CONTENT = ("security_admin", "content_author", "content_approver")
PUBLISH_CONTENT = ("security_admin", "content_approver")
READ_ADMIN = ("security_admin", "auditor")
WRITE_ADMIN = ("security_admin",)
READ_LABS = ("security_admin", "lab_operator", "auditor")
WRITE_LABS = ("security_admin",)


def _json_list(value: str | None) -> list:
    if not value:
        return []
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, list) else []
    except (ValueError, TypeError):
        return []


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (slug[:60].strip("-")) or "item"


def _unique_slug(conn, table: str, base: str) -> str:
    candidate = base[:70]
    counter = 2
    while conn.execute(f"SELECT 1 FROM {table} WHERE slug = ?", (candidate,)).fetchone():
        suffix = f"-{counter}"
        candidate = base[: 70 - len(suffix)] + suffix
        counter += 1
    return candidate


def _resolve_slug(conn, table: str, explicit: str | None, title: str) -> str:
    if explicit:
        if conn.execute(f"SELECT 1 FROM {table} WHERE slug = ?", (explicit,)).fetchone():
            raise ProblemError(
                409,
                "Slug already in use",
                "That slug is already taken. Choose another slug.",
                code="slug_conflict",
                errors=[field_error("slug", "Slug is already in use.", "conflict")],
            )
        return explicit
    return _unique_slug(conn, table, _slugify(title))


def _validate_specialization(conn, specialization_id: str | None, *, required: bool = True) -> None:
    if specialization_id is None or specialization_id == "":
        if required:
            raise ProblemError(422, "Validation failed", "A specialization is required.", code="validation_error", errors=[field_error("specialization_id", "Choose a specialization.", "required")])
        return
    if not conn.execute("SELECT 1 FROM specializations WHERE id = ?", (specialization_id,)).fetchone():
        raise ProblemError(422, "Validation failed", "Unknown specialization.", code="validation_error", errors=[field_error("specialization_id", "Choose a valid specialization.", "invalid_choice")])


def _validate_skills(conn, skill_ids: list[str], specialization_id: str) -> None:
    errors = []
    seen = set()
    for skill_id in skill_ids:
        if skill_id in seen:
            errors.append(field_error("skills", f"Duplicate skill: {skill_id}", "duplicate"))
            continue
        seen.add(skill_id)
        row = conn.execute("SELECT specialization_id FROM skills WHERE id = ?", (skill_id,)).fetchone()
        if not row:
            errors.append(field_error("skills", f"Unknown skill: {skill_id}", "invalid_choice"))
        elif row["specialization_id"] != specialization_id:
            errors.append(field_error("skills", f"Skill {skill_id} belongs to another specialization.", "mismatch"))
    if errors:
        raise ProblemError(422, "Validation failed", "Some skills are invalid for the chosen specialization.", code="validation_error", errors=errors)


def _user_brief(conn, user_id: str | None) -> dict | None:
    if not user_id:
        return None
    row = conn.execute("SELECT id, full_name, email FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------


@router.get("/overview")
def admin_overview(_: CurrentUser = Depends(require_roles(*READ_ADMIN)), conn=Depends(get_db)) -> dict:
    def count(sql: str, params: tuple = ()) -> int:
        return conn.execute(sql, params).fetchone()["c"]

    now = now_iso()
    chain = verify_audit_chain(conn)
    recent = conn.execute(
        "SELECT id, event_type, actor_email, outcome, target_type, created_at FROM audit_events ORDER BY id DESC LIMIT 8"
    ).fetchall()
    return {
        "users": {
            "total": count("SELECT COUNT(*) AS c FROM users"),
            "active": count("SELECT COUNT(*) AS c FROM users WHERE status = 'active'"),
            "suspended": count("SELECT COUNT(*) AS c FROM users WHERE status = 'suspended'"),
        },
        "teams": count("SELECT COUNT(*) AS c FROM teams"),
        "invitations_pending": count(
            "SELECT COUNT(*) AS c FROM invitations WHERE accepted_at IS NULL AND revoked_at IS NULL AND expires_at > ?", (now,)
        ),
        "challenges": {
            "draft": count("SELECT COUNT(*) AS c FROM challenges WHERE status = 'draft'"),
            "published": count("SELECT COUNT(*) AS c FROM challenges WHERE status = 'published'"),
            "archived": count("SELECT COUNT(*) AS c FROM challenges WHERE status = 'archived'"),
        },
        "assessments": {
            "draft": count("SELECT COUNT(*) AS c FROM assessments WHERE status = 'draft'"),
            "published": count("SELECT COUNT(*) AS c FROM assessments WHERE status = 'published'"),
            "archived": count("SELECT COUNT(*) AS c FROM assessments WHERE status = 'archived'"),
        },
        "labs": {
            "draft": count("SELECT COUNT(*) AS c FROM lab_environments WHERE status = 'draft'"),
            "planned": count("SELECT COUNT(*) AS c FROM lab_environments WHERE status = 'planned'"),
            "unavailable": count("SELECT COUNT(*) AS c FROM lab_environments WHERE status = 'unavailable'"),
            "retired": count("SELECT COUNT(*) AS c FROM lab_environments WHERE status = 'retired'"),
            "launchable": 0,
        },
        "audit": {
            "events": chain["events"],
            "chain_valid": chain["valid"],
            "first_broken_id": chain["first_broken_id"],
            "head_hash": chain["head_hash"],
        },
        "recent_activity": [dict(r) for r in recent],
        "system": {
            "cyber_range": "not_connected",
            "evaluation_engine": "not_connected",
            "evidence_scanning": "not_available",
        },
    }


# ---------------------------------------------------------------------------
# Users, roles, sessions
# ---------------------------------------------------------------------------


def _admin_user(conn, row) -> dict:
    teams = conn.execute(
        """
        SELECT tm.team_id, t.name AS team_name, tm.team_role FROM team_members tm
        JOIN teams t ON t.id = tm.team_id WHERE tm.user_id = ? ORDER BY t.name
        """,
        (row["id"],),
    ).fetchall()
    return {
        "id": row["id"],
        "email": row["email"],
        "full_name": row["full_name"],
        "headline": row["headline"],
        "platform_role": row["platform_role"],
        "status": row["status"],
        "specialization_id": row["specialization_id"],
        "created_at": row["created_at"],
        "last_login_at": row["last_login_at"],
        "teams": [dict(t) for t in teams],
        "stats": {
            "assessments_submitted": conn.execute(
                "SELECT COUNT(*) AS c FROM assessment_attempts WHERE user_id = ? AND status = 'submitted'", (row["id"],)
            ).fetchone()["c"],
            "evidence_submitted": conn.execute(
                "SELECT COUNT(*) AS c FROM evidence_submissions WHERE user_id = ? AND status = 'submitted'", (row["id"],)
            ).fetchone()["c"],
            "paths_followed": conn.execute(
                "SELECT COUNT(*) AS c FROM career_path_enrollments WHERE user_id = ?", (row["id"],)
            ).fetchone()["c"],
        },
    }


@router.get("/users")
def list_users(
    q: str | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    _: CurrentUser = Depends(require_roles(*READ_ADMIN)),
    conn=Depends(get_db),
) -> dict:
    if q:
        needle = f"%{q.strip()[:100]}%"
        rows = conn.execute(
            "SELECT * FROM users WHERE email LIKE ? OR full_name LIKE ? ORDER BY created_at DESC LIMIT ?",
            (needle, needle, limit),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM users ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    items = [_admin_user(conn, r) for r in rows]
    return {"items": items, "total": len(items)}


@router.patch("/users/{user_id}")
def update_user(
    user_id: str,
    payload: UserUpdateIn,
    request: Request,
    actor: CurrentUser = Depends(require_roles(*WRITE_ADMIN)),
    conn=Depends(get_db),
) -> dict:
    target = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not target:
        raise ProblemError(404, "User not found", "No user matches that id.", code="not_found")
    if target["id"] == actor.id:
        deny(request, actor, "authz.self_modification_denied", "You cannot change your own role, status, or team. Ask another security administrator.", target_type="user", target_id=user_id)
    data = payload.model_dump(exclude_unset=True)
    if not data or all(value is None for value in data.values()):
        raise ProblemError(422, "Validation failed", "No changes were supplied.", code="validation_error", errors=[field_error("body", "Provide at least one field to change.", "required")])

    metadata: dict[str, Any] = {}
    changed: list[str] = []

    if "team_id" in data and data["team_id"] is not None:
        team_id = data["team_id"]
        team = conn.execute("SELECT id, name FROM teams WHERE id = ?", (team_id,)).fetchone()
        if not team:
            raise ProblemError(422, "Validation failed", "Unknown team.", code="validation_error", errors=[field_error("team_id", "Choose a valid team.", "invalid_choice")])
        current = [r["team_id"] for r in conn.execute("SELECT team_id FROM team_members WHERE user_id = ?", (user_id,)).fetchall()]
        if current != [team_id]:
            conn.execute("DELETE FROM team_members WHERE user_id = ?", (user_id,))
            conn.execute("INSERT INTO team_members (team_id, user_id, team_role, joined_at) VALUES (?, ?, 'member', ?)", (team_id, user_id, now_iso()))
            write_audit(
                conn, "admin.user_team_changed", actor_id=actor.id, actor_email=actor.email, target_type="user", target_id=user_id,
                request_id=request.state.request_id, ip=client_ip(request), metadata={"team_id": team_id, "team_name": team["name"]},
            )
            changed.append("team")

    revoke_sessions = False
    if "platform_role" in data and data["platform_role"] is not None and data["platform_role"] != target["platform_role"]:
        new_role = data["platform_role"]
        conn.execute("UPDATE users SET platform_role = ?, updated_at = ? WHERE id = ?", (new_role, now_iso(), user_id))
        write_audit(
            conn, "admin.user_role_changed", actor_id=actor.id, actor_email=actor.email, target_type="user", target_id=user_id,
            request_id=request.state.request_id, ip=client_ip(request),
            metadata={"old_role": target["platform_role"], "new_role": new_role, "email": target["email"]},
        )
        create_notification(
            conn, user_id, "Your platform role changed",
            f"A security administrator changed your role from {target['platform_role']} to {new_role}. Existing sessions were revoked; sign in again.",
            kind="security", link="/app/profile",
        )
        revoke_sessions = True
        changed.append("platform_role")
        metadata["new_role"] = new_role

    if "status" in data and data["status"] is not None and data["status"] != target["status"]:
        new_status = data["status"]
        conn.execute("UPDATE users SET status = ?, updated_at = ? WHERE id = ?", (new_status, now_iso(), user_id))
        write_audit(
            conn, "admin.user_status_changed", actor_id=actor.id, actor_email=actor.email, target_type="user", target_id=user_id,
            request_id=request.state.request_id, ip=client_ip(request),
            metadata={"old_status": target["status"], "new_status": new_status, "email": target["email"]},
        )
        if new_status == "suspended":
            revoke_sessions = True
        else:
            create_notification(conn, user_id, "Your account was reactivated", "Your OPHION account is active again. You can sign in with your existing password.", kind="success", link="/app")
        changed.append("status")
        metadata["new_status"] = new_status

    if revoke_sessions:
        revoked = revoke_all_user_sessions(conn, user_id)
        metadata["sessions_revoked"] = revoked

    updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return {"user": _admin_user(conn, updated), "changed": changed, "sessions_revoked": metadata.get("sessions_revoked", 0)}


@router.post("/users/{user_id}/revoke-sessions")
def revoke_user_sessions(user_id: str, request: Request, actor: CurrentUser = Depends(require_roles(*WRITE_ADMIN)), conn=Depends(get_db)) -> dict:
    target = conn.execute("SELECT id, email FROM users WHERE id = ?", (user_id,)).fetchone()
    if not target:
        raise ProblemError(404, "User not found", "No user matches that id.", code="not_found")
    if target["id"] == actor.id:
        deny(request, actor, "authz.self_modification_denied", "Use sign out to end your own session.", target_type="user", target_id=user_id)
    revoked = revoke_all_user_sessions(conn, user_id)
    write_audit(
        conn, "admin.sessions_revoked", actor_id=actor.id, actor_email=actor.email, target_type="user", target_id=user_id,
        request_id=request.state.request_id, ip=client_ip(request), metadata={"revoked": revoked, "email": target["email"]},
    )
    return {"ok": True, "user_id": user_id, "revoked": revoked}


# ---------------------------------------------------------------------------
# Invitations and teams
# ---------------------------------------------------------------------------


def _invitation_row(conn, row, now) -> dict:
    if row["accepted_at"]:
        status = "accepted"
    elif row["revoked_at"]:
        status = "revoked"
    elif parse_iso(row["expires_at"]) <= now:
        status = "expired"
    else:
        status = "pending"
    inviter = conn.execute("SELECT full_name, email FROM users WHERE id = ?", (row["invited_by"],)).fetchone()
    return {
        "id": row["id"],
        "email": row["email"],
        "platform_role": row["platform_role"],
        "team_id": row["team_id"],
        "team_name": row["team_name"],
        "invited_by_name": inviter["full_name"] if inviter else None,
        "status": status,
        "expires_at": row["expires_at"],
        "accepted_at": row["accepted_at"],
        "revoked_at": row["revoked_at"],
        "created_at": row["created_at"],
    }


@router.get("/invitations")
def list_invitations(_: CurrentUser = Depends(require_roles(*READ_ADMIN)), conn=Depends(get_db)) -> dict:
    rows = conn.execute(
        """
        SELECT i.*, t.name AS team_name FROM invitations i
        JOIN teams t ON t.id = i.team_id ORDER BY i.created_at DESC LIMIT 200
        """
    ).fetchall()
    now = utcnow()
    items = [_invitation_row(conn, row, now) for row in rows]
    return {"items": items, "total": len(items)}


@router.post("/invitations", status_code=201)
def create_invitation(payload: InvitationCreateIn, request: Request, actor: CurrentUser = Depends(require_roles(*WRITE_ADMIN)), conn=Depends(get_db)) -> dict:
    email = normalize_email(payload.email)
    team = conn.execute("SELECT id, name FROM teams WHERE id = ?", (payload.team_id,)).fetchone()
    if not team:
        raise ProblemError(422, "Validation failed", "Unknown team.", code="validation_error", errors=[field_error("team_id", "Choose a valid team.", "invalid_choice")])
    if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        raise ProblemError(409, "User already exists", "An account with this email already exists. Manage the existing user instead.", code="user_exists")
    now = utcnow()
    pending = conn.execute(
        "SELECT id FROM invitations WHERE email = ? AND accepted_at IS NULL AND revoked_at IS NULL AND expires_at > ?",
        (email, now.isoformat()),
    ).fetchall()
    for old in pending:
        conn.execute("UPDATE invitations SET revoked_at = ? WHERE id = ?", (now.isoformat(), old["id"]))
    token, invitation = issue_invitation(conn, email, payload.platform_role, payload.team_id, actor.id)
    invite_path = f"/invite?token={token}"
    expire_iso = invitation["expires_at"]
    write_audit(
        conn, "admin.invitation_created", actor_id=actor.id, actor_email=actor.email, target_type="invitation", target_id=invitation["id"],
        request_id=request.state.request_id, ip=client_ip(request),
        metadata={"email": email, "platform_role": payload.platform_role, "team_id": payload.team_id, "replaced_pending": len(pending)},
    )
    row = conn.execute(
        "SELECT i.*, t.name AS team_name FROM invitations i JOIN teams t ON t.id = i.team_id WHERE i.id = ?", (invitation["id"],)
    ).fetchone()
    return {
        "invitation": _invitation_row(conn, row, now),
        "invite_path": invite_path,
        "invite_url": settings.web_origin.rstrip("/") + invite_path,
        "expires_at": expire_iso,
        "notice": "The invite link is shown once. Share it only with the intended recipient.",
    }


@router.post("/invitations/{invitation_id}/revoke")
def revoke_invitation(invitation_id: str, request: Request, actor: CurrentUser = Depends(require_roles(*WRITE_ADMIN)), conn=Depends(get_db)) -> dict:
    row = conn.execute("SELECT * FROM invitations WHERE id = ?", (invitation_id,)).fetchone()
    if not row:
        raise ProblemError(404, "Invitation not found", "No invitation matches that id.", code="not_found")
    if row["accepted_at"]:
        raise ProblemError(409, "Invitation already accepted", "Accepted invitations cannot be revoked; suspend the user account instead.", code="invitation_accepted")
    if row["revoked_at"]:
        raise ProblemError(409, "Invitation already revoked", "This invitation was already revoked.", code="already_revoked")
    cur = conn.execute(
        "UPDATE invitations SET revoked_at = ? WHERE id = ? AND accepted_at IS NULL AND revoked_at IS NULL", (now_iso(), invitation_id)
    )
    if cur.rowcount != 1:
        raise ProblemError(409, "Invitation already accepted", "Accepted invitations cannot be revoked.", code="invitation_accepted")
    write_audit(
        conn, "admin.invitation_revoked", actor_id=actor.id, actor_email=actor.email, target_type="invitation", target_id=invitation_id,
        request_id=request.state.request_id, ip=client_ip(request), metadata={"email": row["email"]},
    )
    return {"ok": True, "invitation_id": invitation_id}


@router.get("/teams")
def admin_list_teams(_: CurrentUser = Depends(require_roles(*READ_ADMIN)), conn=Depends(get_db)) -> dict:
    teams = conn.execute("SELECT * FROM teams ORDER BY name").fetchall()
    items = []
    for team in teams:
        members = conn.execute(
            """
            SELECT u.id, u.full_name, u.email, u.platform_role, u.status, tm.team_role, tm.joined_at
            FROM team_members tm JOIN users u ON u.id = tm.user_id WHERE tm.team_id = ? ORDER BY u.full_name
            """,
            (team["id"],),
        ).fetchall()
        items.append({**{k: team[k] for k in team.keys()}, "members": [dict(m) for m in members]})
    return {"items": items, "total": len(items)}


@router.post("/teams", status_code=201)
def create_team(payload: TeamCreateIn, request: Request, actor: CurrentUser = Depends(require_roles(*WRITE_ADMIN)), conn=Depends(get_db)) -> dict:
    team_id = secrets.token_hex(10)
    slug = _unique_slug(conn, "teams", _slugify(payload.name))
    now = now_iso()
    conn.execute(
        "INSERT INTO teams (id, name, slug, description, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (team_id, payload.name.strip(), slug, payload.description.strip(), actor.id, now),
    )
    write_audit(
        conn, "admin.team_created", actor_id=actor.id, actor_email=actor.email, target_type="team", target_id=team_id,
        request_id=request.state.request_id, ip=client_ip(request), metadata={"name": payload.name.strip(), "slug": slug},
    )
    return {"id": team_id, "name": payload.name.strip(), "slug": slug, "description": payload.description.strip(), "created_at": now, "members": []}


# ---------------------------------------------------------------------------
# Audit and activity
# ---------------------------------------------------------------------------


@router.get("/audit")
def list_audit(
    event_type: str | None = None,
    outcome: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _: CurrentUser = Depends(require_roles(*READ_ADMIN)),
    conn=Depends(get_db),
) -> dict:
    clauses = ["1 = 1"]
    params: list[Any] = []
    if event_type:
        if not re.fullmatch(r"[a-z0-9_.]{1,64}", event_type):
            raise ProblemError(422, "Validation failed", "Invalid event type filter.", code="validation_error", errors=[field_error("event_type", "Use lowercase letters, digits, dots, or underscores.", "invalid")])
        clauses.append("e.event_type LIKE ?")
        params.append(event_type + "%")
    if outcome:
        if outcome not in {"success", "denied", "failure"}:
            raise ProblemError(422, "Validation failed", "Outcome must be success, denied, or failure.", code="validation_error", errors=[field_error("outcome", "Use success, denied, or failure.", "invalid")])
        clauses.append("e.outcome = ?")
        params.append(outcome)
    where = " AND ".join(clauses)
    total = conn.execute(f"SELECT COUNT(*) AS c FROM audit_events e WHERE {where}", params).fetchone()["c"]
    rows = conn.execute(
        f"""
        SELECT e.*, u.full_name AS actor_name FROM audit_events e
        LEFT JOIN users u ON u.id = e.actor_id
        WHERE {where} ORDER BY e.id DESC LIMIT ? OFFSET ?
        """,
        (*params, limit, offset),
    ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        try:
            item["metadata"] = json.loads(item.pop("metadata_json") or "{}")
        except ValueError:
            item["metadata"] = {}
        items.append(item)
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/audit/verify")
def audit_verify(_: CurrentUser = Depends(require_roles(*READ_ADMIN)), conn=Depends(get_db)) -> dict:
    return verify_audit_chain(conn)


@router.get("/activity")
def team_activity(
    limit: int = Query(default=30, ge=1, le=100),
    _: CurrentUser = Depends(require_roles(*READ_ADMIN)),
    conn=Depends(get_db),
) -> dict:
    rows = conn.execute(
        """
        SELECT e.id, e.event_type, e.actor_id, e.actor_email, u.full_name AS actor_name, e.target_type, e.target_id,
               e.outcome, e.metadata_json, e.created_at
        FROM audit_events e LEFT JOIN users u ON u.id = e.actor_id
        WHERE e.event_type NOT LIKE 'auth.session_rejected%'
        ORDER BY e.id DESC LIMIT ?
        """,
        (limit,),
    ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        raw = item.pop("metadata_json") or "{}"
        try:
            item["metadata"] = json.loads(raw)
        except ValueError:
            item["metadata"] = {}
        items.append(item)
    return {"items": items, "total": len(items)}


# ---------------------------------------------------------------------------
# Challenges
# ---------------------------------------------------------------------------


def _admin_challenge(conn, row) -> dict:
    spec = conn.execute("SELECT id, name, slug, accent FROM specializations WHERE id = ?", (row["specialization_id"],)).fetchone()
    skill_ids = _json_list(row["skills_json"])
    skill_rows = []
    if skill_ids:
        placeholders = ",".join("?" for _ in skill_ids)
        skill_rows = [
            {"id": s["id"], "name": s["name"]}
            for s in conn.execute(f"SELECT id, name FROM skills WHERE id IN ({placeholders})", skill_ids).fetchall()
        ]
    return {
        "id": row["id"],
        "slug": row["slug"],
        "title": row["title"],
        "summary": row["summary"],
        "description": row["description"],
        "specialization_id": row["specialization_id"],
        "specialization": dict(spec) if spec else None,
        "difficulty": row["difficulty"],
        "estimated_minutes": row["estimated_minutes"],
        "lab_requirement": row["lab_requirement"],
        "objectives": _json_list(row["objectives_json"]),
        "evidence_requirements": _json_list(row["evidence_requirements_json"]),
        "skills": _json_list(row["skills_json"]),
        "skills_detail": skill_rows,
        "status": row["status"],
        "created_by": row["created_by"],
        "created_by_user": _user_brief(conn, row["created_by"]),
        "published_by": row["published_by"],
        "published_by_user": _user_brief(conn, row["published_by"]),
        "published_at": row["published_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "can_edit": row["status"] == "draft",
        "can_publish_as_actor": False,
    }


def _load_challenge(conn, challenge_id: str):
    row = conn.execute("SELECT * FROM challenges WHERE id = ?", (challenge_id,)).fetchone()
    if not row:
        raise ProblemError(404, "Challenge not found", "No challenge matches that id.", code="not_found")
    return row


@router.get("/challenges")
def admin_list_challenges(_: CurrentUser = Depends(require_roles(*READ_CONTENT)), conn=Depends(get_db)) -> dict:
    rows = conn.execute(
        """
        SELECT c.*, sp.name AS specialization_name, sp.accent AS specialization_accent
        FROM challenges c JOIN specializations sp ON sp.id = c.specialization_id
        ORDER BY CASE c.status WHEN 'draft' THEN 0 WHEN 'published' THEN 1 ELSE 2 END, c.updated_at DESC
        """
    ).fetchall()
    items = []
    for row in rows:
        item = _admin_challenge(conn, row)
        item["specialization_name"] = row["specialization_name"]
        item["specialization_accent"] = row["specialization_accent"]
        items.append(item)
    return {"items": items, "total": len(items)}


@router.post("/challenges", status_code=201)
def create_challenge(payload: ChallengeCreateIn, request: Request, actor: CurrentUser = Depends(require_roles(*WRITE_CONTENT)), conn=Depends(get_db)) -> dict:
    _validate_specialization(conn, payload.specialization_id)
    _validate_skills(conn, payload.skills, payload.specialization_id)
    slug = _resolve_slug(conn, "challenges", payload.slug, payload.title)
    challenge_id = secrets.token_hex(12)
    now = now_iso()
    conn.execute(
        """
        INSERT INTO challenges (id, slug, title, summary, description, specialization_id, difficulty, estimated_minutes,
          lab_requirement, objectives_json, evidence_requirements_json, skills_json, status, created_by, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?, ?)
        """,
        (
            challenge_id, slug, payload.title.strip(), payload.summary.strip(), payload.description.strip(), payload.specialization_id,
            payload.difficulty, payload.estimated_minutes, payload.lab_requirement.strip(), json.dumps(payload.objectives),
            json.dumps(payload.evidence_requirements), json.dumps(payload.skills), actor.id, now, now,
        ),
    )
    write_audit(
        conn, "challenge.created", actor_id=actor.id, actor_email=actor.email, target_type="challenge", target_id=challenge_id,
        request_id=request.state.request_id, ip=client_ip(request), metadata={"slug": slug, "specialization_id": payload.specialization_id},
    )
    return _admin_challenge(conn, _load_challenge(conn, challenge_id))


@router.get("/challenges/{challenge_id}")
def admin_get_challenge(challenge_id: str, _: CurrentUser = Depends(require_roles(*READ_CONTENT)), conn=Depends(get_db)) -> dict:
    return _admin_challenge(conn, _load_challenge(conn, challenge_id))


@router.patch("/challenges/{challenge_id}")
def update_challenge(challenge_id: str, payload: ChallengeUpdateIn, request: Request, actor: CurrentUser = Depends(require_roles(*WRITE_CONTENT)), conn=Depends(get_db)) -> dict:
    row = _load_challenge(conn, challenge_id)
    if row["status"] != "draft":
        raise ProblemError(409, "Challenge is immutable", "Only draft challenges can be edited. Published and archived challenges are immutable; create a new challenge instead.", code="content_locked")
    data = payload.model_dump(exclude_unset=True)
    updates: dict[str, Any] = {}
    spec_id = data.get("specialization_id") or row["specialization_id"]
    if "specialization_id" in data and data["specialization_id"]:
        _validate_specialization(conn, data["specialization_id"])
    if "skills" in data and data["skills"] is not None:
        _validate_skills(conn, data["skills"], spec_id)
        updates["skills_json"] = json.dumps(data["skills"])
    if "objectives" in data and data["objectives"] is not None:
        updates["objectives_json"] = json.dumps([o.strip() for o in data["objectives"] if o.strip()])
    if "evidence_requirements" in data and data["evidence_requirements"] is not None:
        updates["evidence_requirements_json"] = json.dumps([e.strip() for e in data["evidence_requirements"] if e.strip()])
    for field in ("title", "summary", "description", "specialization_id", "difficulty", "estimated_minutes", "lab_requirement"):
        if field in data and data[field] is not None:
            updates[field] = data[field].strip() if isinstance(data[field], str) else data[field]
    if updates:
        set_sql = ", ".join(f"{field} = ?" for field in updates)
        conn.execute(f"UPDATE challenges SET {set_sql}, updated_at = ? WHERE id = ?", (*updates.values(), now_iso(), challenge_id))
        write_audit(
            conn, "challenge.updated", actor_id=actor.id, actor_email=actor.email, target_type="challenge", target_id=challenge_id,
            request_id=request.state.request_id, ip=client_ip(request), metadata={"fields": sorted(updates.keys())},
        )
    return _admin_challenge(conn, _load_challenge(conn, challenge_id))


def _require_self_approval_guard(request: Request, actor: CurrentUser, creator_id: str, target_type: str, target_id: str, label: str) -> None:
    if creator_id == actor.id:
        deny(
            request,
            actor,
            "content.self_publish_denied",
            f"Self-approval is not allowed. A different {label} approver or security administrator must review and publish this content.",
            target_type=target_type,
            target_id=target_id,
            metadata={"reason": "creator_cannot_publish_own_content"},
        )


@router.post("/challenges/{challenge_id}/publish")
def publish_challenge(challenge_id: str, request: Request, actor: CurrentUser = Depends(require_roles(*PUBLISH_CONTENT)), conn=Depends(get_db)) -> dict:
    row = _load_challenge(conn, challenge_id)
    _require_self_approval_guard(request, actor, row["created_by"], "challenge", challenge_id, "challenge")
    if row["status"] == "published":
        raise ProblemError(409, "Already published", "This challenge is already published.", code="invalid_transition")
    if row["status"] == "archived":
        raise ProblemError(409, "Challenge archived", "Archived challenges cannot be re-published in this alpha.", code="invalid_transition")
    errors = []
    if len(row["summary"] or "") < 10:
        errors.append(field_error("summary", "Summary is too short to publish.", "too_short"))
    if len(row["description"] or "") < 20:
        errors.append(field_error("description", "Description is too short to publish.", "too_short"))
    if not _json_list(row["objectives_json"]):
        errors.append(field_error("objectives", "At least one objective is required.", "required"))
    if not _json_list(row["evidence_requirements_json"]):
        errors.append(field_error("evidence_requirements", "At least one evidence requirement is required.", "required"))
    if len(row["lab_requirement"] or "") < 3:
        errors.append(field_error("lab_requirement", "Describe the lab requirement or 'No lab required'.", "required"))
    if errors:
        raise ProblemError(422, "Publication gates failed", "This challenge does not meet publication requirements yet.", code="publication_gate_failed", errors=errors)
    now = now_iso()
    conn.execute(
        "UPDATE challenges SET status = 'published', published_by = ?, published_at = ?, updated_at = ? WHERE id = ? AND status = 'draft'",
        (actor.id, now, now, challenge_id),
    )
    write_audit(
        conn, "challenge.published", actor_id=actor.id, actor_email=actor.email, target_type="challenge", target_id=challenge_id,
        request_id=request.state.request_id, ip=client_ip(request), metadata={"slug": row["slug"]},
    )
    create_notification(
        conn, row["created_by"], f"Challenge published: {row['title']}", f"{actor.full_name} reviewed and published your challenge. It is now visible in the catalogue.", kind="success", link="/app/challenges",
    )
    return _admin_challenge(conn, _load_challenge(conn, challenge_id))


@router.post("/challenges/{challenge_id}/archive")
def archive_challenge(challenge_id: str, request: Request, actor: CurrentUser = Depends(require_roles(*PUBLISH_CONTENT)), conn=Depends(get_db)) -> dict:
    row = _load_challenge(conn, challenge_id)
    if row["status"] != "published":
        raise ProblemError(409, "Invalid transition", "Only published challenges can be archived.", code="invalid_transition")
    conn.execute("UPDATE challenges SET status = 'archived', updated_at = ? WHERE id = ? AND status = 'published'", (now_iso(), challenge_id))
    write_audit(
        conn, "challenge.archived", actor_id=actor.id, actor_email=actor.email, target_type="challenge", target_id=challenge_id,
        request_id=request.state.request_id, ip=client_ip(request), metadata={"slug": row["slug"]},
    )
    return _admin_challenge(conn, _load_challenge(conn, challenge_id))


# ---------------------------------------------------------------------------
# Assessments
# ---------------------------------------------------------------------------


def _admin_assessment(conn, row, *, include_questions: bool = False) -> dict:
    spec = conn.execute("SELECT id, name, slug, accent FROM specializations WHERE id = ?", (row["specialization_id"],)).fetchone()
    stats = conn.execute(
        "SELECT COUNT(*) AS c, COALESCE(SUM(points), 0) AS max_score FROM assessment_questions WHERE assessment_id = ?", (row["id"],)
    ).fetchone()
    item = {
        "id": row["id"],
        "slug": row["slug"],
        "title": row["title"],
        "summary": row["summary"],
        "description": row["description"],
        "specialization_id": row["specialization_id"],
        "specialization": dict(spec) if spec else None,
        "difficulty": row["difficulty"],
        "duration_minutes": row["duration_minutes"],
        "passing_score": row["passing_score"],
        "question_count": stats["c"],
        "max_score": stats["max_score"],
        "status": row["status"],
        "created_by": row["created_by"],
        "created_by_user": _user_brief(conn, row["created_by"]),
        "published_by": row["published_by"],
        "published_by_user": _user_brief(conn, row["published_by"]),
        "published_at": row["published_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "can_edit": row["status"] == "draft",
    }
    if include_questions:
        questions = conn.execute(
            "SELECT q.*, s.name AS skill_name FROM assessment_questions q LEFT JOIN skills s ON s.id = q.skill_id WHERE q.assessment_id = ? ORDER BY q.order_index ASC, q.id ASC",
            (row["id"],),
        ).fetchall()
        item["questions"] = [
            {
                "id": q["id"],
                "order_index": q["order_index"],
                "prompt": q["prompt"],
                "options": _json_list(q["options_json"]),
                "correct_index": q["correct_index"],
                "explanation": q["explanation"],
                "points": q["points"],
                "skill_id": q["skill_id"],
                "skill_name": q["skill_name"],
            }
            for q in questions
        ]
    return item


def _load_assessment_admin(conn, assessment_id: str):
    row = conn.execute("SELECT * FROM assessments WHERE id = ?", (assessment_id,)).fetchone()
    if not row:
        raise ProblemError(404, "Assessment not found", "No assessment matches that id.", code="not_found")
    return row


@router.get("/assessments")
def admin_list_assessments(_: CurrentUser = Depends(require_roles(*READ_CONTENT)), conn=Depends(get_db)) -> dict:
    rows = conn.execute(
        """
        SELECT a.*, sp.name AS specialization_name, sp.accent AS specialization_accent FROM assessments a
        JOIN specializations sp ON sp.id = a.specialization_id
        ORDER BY CASE a.status WHEN 'draft' THEN 0 WHEN 'published' THEN 1 ELSE 2 END, a.updated_at DESC
        """
    ).fetchall()
    items = []
    for row in rows:
        item = _admin_assessment(conn, row)
        item["specialization_name"] = row["specialization_name"]
        item["specialization_accent"] = row["specialization_accent"]
        items.append(item)
    return {"items": items, "total": len(items)}


@router.post("/assessments", status_code=201)
def create_assessment(payload: AssessmentCreateIn, request: Request, actor: CurrentUser = Depends(require_roles(*WRITE_CONTENT)), conn=Depends(get_db)) -> dict:
    _validate_specialization(conn, payload.specialization_id)
    slug = _resolve_slug(conn, "assessments", payload.slug, payload.title)
    assessment_id = secrets.token_hex(12)
    now = now_iso()
    conn.execute(
        """
        INSERT INTO assessments (id, slug, title, summary, description, specialization_id, difficulty, duration_minutes, passing_score,
          status, created_by, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?, ?)
        """,
        (assessment_id, slug, payload.title.strip(), payload.summary.strip(), payload.description.strip(), payload.specialization_id, payload.difficulty, payload.duration_minutes, payload.passing_score, actor.id, now, now),
    )
    write_audit(
        conn, "assessment.created", actor_id=actor.id, actor_email=actor.email, target_type="assessment", target_id=assessment_id,
        request_id=request.state.request_id, ip=client_ip(request), metadata={"slug": slug, "specialization_id": payload.specialization_id},
    )
    return _admin_assessment(conn, _load_assessment_admin(conn, assessment_id), include_questions=True)


@router.get("/assessments/{assessment_id}")
def admin_get_assessment(assessment_id: str, _: CurrentUser = Depends(require_roles(*READ_CONTENT)), conn=Depends(get_db)) -> dict:
    return _admin_assessment(conn, _load_assessment_admin(conn, assessment_id), include_questions=True)


@router.patch("/assessments/{assessment_id}")
def update_assessment(assessment_id: str, payload: AssessmentUpdateIn, request: Request, actor: CurrentUser = Depends(require_roles(*WRITE_CONTENT)), conn=Depends(get_db)) -> dict:
    row = _load_assessment_admin(conn, assessment_id)
    if row["status"] != "draft":
        raise ProblemError(409, "Assessment is immutable", "Only draft assessments can be edited. Published and archived assessments are immutable.", code="content_locked")
    data = payload.model_dump(exclude_unset=True)
    updates: dict[str, Any] = {}
    if "specialization_id" in data and data["specialization_id"]:
        _validate_specialization(conn, data["specialization_id"])
    for field in ("title", "summary", "description", "specialization_id", "difficulty", "duration_minutes", "passing_score"):
        if field in data and data[field] is not None:
            updates[field] = data[field].strip() if isinstance(data[field], str) else data[field]
    if updates:
        set_sql = ", ".join(f"{field} = ?" for field in updates)
        conn.execute(f"UPDATE assessments SET {set_sql}, updated_at = ? WHERE id = ?", (*updates.values(), now_iso(), assessment_id))
        write_audit(
            conn, "assessment.updated", actor_id=actor.id, actor_email=actor.email, target_type="assessment", target_id=assessment_id,
            request_id=request.state.request_id, ip=client_ip(request), metadata={"fields": sorted(updates.keys())},
        )
    return _admin_assessment(conn, _load_assessment_admin(conn, assessment_id), include_questions=True)


@router.post("/assessments/{assessment_id}/questions", status_code=201)
def add_question(assessment_id: str, payload: QuestionCreateIn, request: Request, actor: CurrentUser = Depends(require_roles(*WRITE_CONTENT)), conn=Depends(get_db)) -> dict:
    row = _load_assessment_admin(conn, assessment_id)
    if row["status"] != "draft":
        raise ProblemError(409, "Assessment is immutable", "Questions can only be added while the assessment is a draft.", code="content_locked")
    errors = []
    if payload.correct_index >= len(payload.options):
        errors.append(field_error("correct_index", "Correct answer index must point at one of the options.", "out_of_range"))
    if payload.skill_id is not None and payload.skill_id != "":
        skill = conn.execute("SELECT specialization_id FROM skills WHERE id = ?", (payload.skill_id,)).fetchone()
        if not skill:
            errors.append(field_error("skill_id", "Unknown skill.", "invalid_choice"))
        elif skill["specialization_id"] != row["specialization_id"]:
            errors.append(field_error("skill_id", "Skill must belong to the assessment's specialization.", "mismatch"))
    else:
        payload = payload.model_copy(update={"skill_id": None})
    if errors:
        raise ProblemError(422, "Validation failed", "The question is not valid.", code="validation_error", errors=errors)
    next_order = conn.execute(
        "SELECT COALESCE(MAX(order_index), 0) + 1 AS n FROM assessment_questions WHERE assessment_id = ?", (assessment_id,)
    ).fetchone()["n"]
    question_id = f"{assessment_id}-q{secrets.token_hex(4)}"
    conn.execute(
        """
        INSERT INTO assessment_questions (id, assessment_id, order_index, prompt, options_json, correct_index, skill_id, points, explanation)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (question_id, assessment_id, next_order, payload.prompt.strip(), json.dumps(payload.options), payload.correct_index, payload.skill_id, payload.points, payload.explanation.strip()),
    )
    conn.execute("UPDATE assessments SET updated_at = ? WHERE id = ?", (now_iso(), assessment_id))
    write_audit(
        conn, "assessment.question_added", actor_id=actor.id, actor_email=actor.email, target_type="assessment", target_id=assessment_id,
        request_id=request.state.request_id, ip=client_ip(request), metadata={"question_id": question_id, "order_index": next_order},
    )
    return _admin_assessment(conn, _load_assessment_admin(conn, assessment_id), include_questions=True)


@router.delete("/assessments/{assessment_id}/questions/{question_id}")
def remove_question(assessment_id: str, question_id: str, request: Request, actor: CurrentUser = Depends(require_roles(*WRITE_CONTENT)), conn=Depends(get_db)) -> dict:
    row = _load_assessment_admin(conn, assessment_id)
    if row["status"] != "draft":
        raise ProblemError(409, "Assessment is immutable", "Questions can only be removed while the assessment is a draft.", code="content_locked")
    existing = conn.execute("SELECT id FROM assessment_questions WHERE id = ? AND assessment_id = ?", (question_id, assessment_id)).fetchone()
    if not existing:
        raise ProblemError(404, "Question not found", "No question matches that id for this assessment.", code="not_found")
    conn.execute("DELETE FROM assessment_questions WHERE id = ?", (question_id,))
    conn.execute("UPDATE assessments SET updated_at = ? WHERE id = ?", (now_iso(), assessment_id))
    write_audit(
        conn, "assessment.question_removed", actor_id=actor.id, actor_email=actor.email, target_type="assessment", target_id=assessment_id,
        request_id=request.state.request_id, ip=client_ip(request), metadata={"question_id": question_id},
    )
    return _admin_assessment(conn, _load_assessment_admin(conn, assessment_id), include_questions=True)


@router.post("/assessments/{assessment_id}/publish")
def publish_assessment(assessment_id: str, request: Request, actor: CurrentUser = Depends(require_roles(*PUBLISH_CONTENT)), conn=Depends(get_db)) -> dict:
    row = _load_assessment_admin(conn, assessment_id)
    _require_self_approval_guard(request, actor, row["created_by"], "assessment", assessment_id, "assessment")
    if row["status"] == "published":
        raise ProblemError(409, "Already published", "This assessment is already published.", code="invalid_transition")
    if row["status"] == "archived":
        raise ProblemError(409, "Assessment archived", "Archived assessments cannot be re-published in this alpha.", code="invalid_transition")
    question_count = conn.execute("SELECT COUNT(*) AS c FROM assessment_questions WHERE assessment_id = ?", (assessment_id,)).fetchone()["c"]
    if question_count < 1:
        raise ProblemError(422, "Publication gates failed", "Add at least one question before publishing.", code="publication_gate_failed", errors=[field_error("questions", "At least one question is required.", "required")])
    now = now_iso()
    conn.execute(
        "UPDATE assessments SET status = 'published', published_by = ?, published_at = ?, updated_at = ? WHERE id = ? AND status = 'draft'",
        (actor.id, now, now, assessment_id),
    )
    write_audit(
        conn, "assessment.published", actor_id=actor.id, actor_email=actor.email, target_type="assessment", target_id=assessment_id,
        request_id=request.state.request_id, ip=client_ip(request), metadata={"slug": row["slug"], "question_count": question_count},
    )
    create_notification(
        conn, row["created_by"], f"Assessment published: {row['title']}", f"{actor.full_name} reviewed and published your assessment. It is now available to learners.", kind="success", link="/app/assessments",
    )
    return _admin_assessment(conn, _load_assessment_admin(conn, assessment_id), include_questions=True)


@router.post("/assessments/{assessment_id}/archive")
def archive_assessment(assessment_id: str, request: Request, actor: CurrentUser = Depends(require_roles(*PUBLISH_CONTENT)), conn=Depends(get_db)) -> dict:
    row = _load_assessment_admin(conn, assessment_id)
    if row["status"] != "published":
        raise ProblemError(409, "Invalid transition", "Only published assessments can be archived.", code="invalid_transition")
    conn.execute("UPDATE assessments SET status = 'archived', updated_at = ? WHERE id = ? AND status = 'published'", (now_iso(), assessment_id))
    write_audit(
        conn, "assessment.archived", actor_id=actor.id, actor_email=actor.email, target_type="assessment", target_id=assessment_id,
        request_id=request.state.request_id, ip=client_ip(request), metadata={"slug": row["slug"]},
    )
    return _admin_assessment(conn, _load_assessment_admin(conn, assessment_id), include_questions=True)


# ---------------------------------------------------------------------------
# Lab registry (blueprints only — nothing can be launched from this alpha)
# ---------------------------------------------------------------------------


def _admin_lab(conn, row) -> dict:
    spec = None
    if row["specialization_id"]:
        spec = conn.execute("SELECT id, name, slug, accent FROM specializations WHERE id = ?", (row["specialization_id"],)).fetchone()
    return {
        "id": row["id"],
        "slug": row["slug"],
        "name": row["name"],
        "description": row["description"],
        "target_class": row["target_class"],
        "specialization_id": row["specialization_id"],
        "specialization": dict(spec) if spec else None,
        "status": row["status"],
        "availability_note": row["availability_note"],
        "estimated_cpu": row["estimated_cpu"],
        "estimated_ram_mb": row["estimated_ram_mb"],
        "estimated_storage_gb": row["estimated_storage_gb"],
        "isolation_summary": row["isolation_summary"],
        "launch_available": False,
        "range_connected": False,
        "created_by_user": _user_brief(conn, row["created_by"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _load_lab(conn, lab_id: str):
    row = conn.execute("SELECT * FROM lab_environments WHERE id = ?", (lab_id,)).fetchone()
    if not row:
        raise ProblemError(404, "Lab blueprint not found", "No lab blueprint matches that id.", code="not_found")
    return row


@router.get("/labs")
def admin_list_labs(_: CurrentUser = Depends(require_roles(*READ_LABS)), conn=Depends(get_db)) -> dict:
    rows = conn.execute("SELECT * FROM lab_environments ORDER BY name").fetchall()
    return {"items": [_admin_lab(conn, r) for r in rows], "total": len(rows), "range_connected": False}


@router.post("/labs", status_code=201)
def create_lab(payload: LabCreateIn, request: Request, actor: CurrentUser = Depends(require_roles(*WRITE_LABS)), conn=Depends(get_db)) -> dict:
    if conn.execute("SELECT 1 FROM lab_environments WHERE slug = ?", (payload.slug,)).fetchone():
        raise ProblemError(409, "Slug already in use", "A lab blueprint with that slug already exists.", code="slug_conflict", errors=[field_error("slug", "Slug is already in use.", "conflict")])
    _validate_specialization(conn, payload.specialization_id, required=False)
    spec_id = payload.specialization_id or None
    lab_id = secrets.token_hex(12)
    now = now_iso()
    conn.execute(
        """
        INSERT INTO lab_environments (id, slug, name, description, target_class, specialization_id, status, availability_note,
          estimated_cpu, estimated_ram_mb, estimated_storage_gb, isolation_summary, created_by, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (lab_id, payload.slug, payload.name.strip(), payload.description.strip(), payload.target_class.strip(), spec_id, payload.status, payload.availability_note.strip(), payload.estimated_cpu, payload.estimated_ram_mb, payload.estimated_storage_gb, payload.isolation_summary.strip(), actor.id, now, now),
    )
    write_audit(
        conn, "lab.created", actor_id=actor.id, actor_email=actor.email, target_type="lab_environment", target_id=lab_id,
        request_id=request.state.request_id, ip=client_ip(request), metadata={"slug": payload.slug, "status": payload.status},
    )
    return _admin_lab(conn, _load_lab(conn, lab_id))


@router.patch("/labs/{lab_id}")
def update_lab(lab_id: str, payload: LabUpdateIn, request: Request, actor: CurrentUser = Depends(require_roles(*WRITE_LABS)), conn=Depends(get_db)) -> dict:
    row = _load_lab(conn, lab_id)
    data = payload.model_dump(exclude_unset=True)
    updates: dict[str, Any] = {}
    if "specialization_id" in data:
        _validate_specialization(conn, data["specialization_id"], required=False)
        updates["specialization_id"] = data["specialization_id"] or None
    for field in ("name", "description", "target_class", "status", "availability_note", "estimated_cpu", "estimated_ram_mb", "estimated_storage_gb", "isolation_summary"):
        if field in data and data[field] is not None:
            updates[field] = data[field].strip() if isinstance(data[field], str) else data[field]
    if updates:
        set_sql = ", ".join(f"{field} = ?" for field in updates)
        conn.execute(f"UPDATE lab_environments SET {set_sql}, updated_at = ? WHERE id = ?", (*updates.values(), now_iso(), lab_id))
        write_audit(
            conn, "lab.updated", actor_id=actor.id, actor_email=actor.email, target_type="lab_environment", target_id=lab_id,
            request_id=request.state.request_id, ip=client_ip(request),
            metadata={"fields": sorted(updates.keys()), "old_status": row["status"], "new_status": updates.get("status", row["status"])},
        )
    return _admin_lab(conn, _load_lab(conn, lab_id))

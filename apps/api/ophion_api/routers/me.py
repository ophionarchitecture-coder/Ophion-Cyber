from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..audit import write_audit
from ..db import get_db
from ..deps import CurrentUser, get_current_user
from ..errors import ProblemError, field_error
from ..schemas import ProfileUpdateIn
from ..security import client_ip
from ..services.ai import ai_status
from ..services.skills import compute_skills, latest_attempt_score
from ..services.users import user_payload
from ..utils import now_iso

router = APIRouter(prefix="/api/v1/me", tags=["me"])

RANGE_NOTE = "Cyber-range infrastructure, Session Gateway, and Kali workspaces are not connected in this internal alpha."


@router.patch("/profile")
def update_profile(payload: ProfileUpdateIn, request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    current = conn.execute("SELECT * FROM users WHERE id = ?", (user.id,)).fetchone()
    if not current:
        raise ProblemError(401, "Authentication required", "Sign in to continue.", code="unauthenticated")
    updates: dict[str, str | None] = {}
    data = payload.model_dump(exclude_unset=True)
    if "specialization_id" in data and data["specialization_id"] is not None:
        spec = conn.execute("SELECT id FROM specializations WHERE id = ?", (data["specialization_id"],)).fetchone()
        if not spec:
            raise ProblemError(
                422,
                "Validation failed",
                "Choose a valid specialization.",
                code="validation_error",
                errors=[field_error("specialization_id", "Unknown specialization.", "invalid_choice")],
            )
    for field in ("full_name", "headline", "bio", "location", "specialization_id", "profile_visibility"):
        if field in data:
            value = data[field]
            if field in {"headline", "bio", "location"} and value is not None:
                value = value.strip()
            updates[field] = value
    if updates:
        set_sql = ", ".join(f"{field} = ?" for field in updates)
        conn.execute(
            f"UPDATE users SET {set_sql}, updated_at = ? WHERE id = ?",
            (*updates.values(), now_iso(), user.id),
        )
        write_audit(
            conn,
            "profile.updated",
            actor_id=user.id,
            actor_email=user.email,
            target_type="user",
            target_id=user.id,
            request_id=request.state.request_id,
            ip=client_ip(request),
            metadata={"fields": sorted(updates.keys())},
        )
    result = user_payload(conn, user.id)
    if not result:
        raise ProblemError(404, "Profile not found", "Your profile could not be loaded.", code="not_found")
    return result


@router.get("/skills")
def my_skills(user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    return compute_skills(conn, user.id)


@router.get("/results")
def my_results(user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    rows = conn.execute(
        """
        SELECT at.*, a.slug AS assessment_slug, a.title AS assessment_title, a.passing_score,
               a.duration_minutes, a.difficulty, sp.name AS specialization_name, sp.accent AS specialization_accent
        FROM assessment_attempts at
        JOIN assessments a ON a.id = at.assessment_id
        JOIN specializations sp ON sp.id = a.specialization_id
        WHERE at.user_id = ?
        ORDER BY at.started_at DESC
        """,
        (user.id,),
    ).fetchall()
    items = []
    submitted = 0
    passed = 0
    for row in rows:
        percent = round((row["score"] / row["max_score"]) * 100) if row["status"] == "submitted" and row["max_score"] else None
        if row["status"] == "submitted":
            submitted += 1
            if row["passed"]:
                passed += 1
        items.append(
            {
                "id": row["id"],
                "assessment_id": row["assessment_id"],
                "assessment_slug": row["assessment_slug"],
                "assessment_title": row["assessment_title"],
                "specialization_name": row["specialization_name"],
                "specialization_accent": row["specialization_accent"],
                "difficulty": row["difficulty"],
                "status": row["status"],
                "score": row["score"],
                "max_score": row["max_score"],
                "percent": percent,
                "passed": None if row["passed"] is None else bool(row["passed"]),
                "started_at": row["started_at"],
                "submitted_at": row["submitted_at"],
            }
        )
    return {
        "items": items,
        "total": len(items),
        "summary": {"submitted": submitted, "passed": passed, "in_progress": len(items) - submitted},
    }


@router.get("/overview")
def overview(user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    full = conn.execute("SELECT * FROM users WHERE id = ?", (user.id,)).fetchone()
    spec = None
    if full and full["specialization_id"]:
        spec = conn.execute("SELECT * FROM specializations WHERE id = ?", (full["specialization_id"],)).fetchone()

    enrollments = conn.execute(
        """
        SELECT cp.*, sp.slug AS specialization_slug, sp.name AS specialization_name, sp.accent AS specialization_accent
        FROM career_path_enrollments e
        JOIN career_paths cp ON cp.id = e.career_path_id
        JOIN specializations sp ON sp.id = cp.specialization_id
        WHERE e.user_id = ? ORDER BY e.created_at DESC
        """,
        (user.id,),
    ).fetchall()

    from .catalog import _career_path_detail

    enrolled_paths = []
    for path in enrollments:
        detail = _career_path_detail(conn, path, user.id)
        enrolled_paths.append(
            {
                "slug": path["slug"],
                "title": path["title"],
                "summary": path["summary"],
                "specialization_name": path["specialization_name"],
                "specialization_accent": path["specialization_accent"],
                "progress": detail["progress"],
            }
        )

    attempt_rows = conn.execute(
        """
        SELECT at.*, a.slug AS assessment_slug, a.title AS assessment_title, sp.name AS specialization_name, sp.accent AS specialization_accent
        FROM assessment_attempts at
        JOIN assessments a ON a.id = at.assessment_id
        JOIN specializations sp ON sp.id = a.specialization_id
        WHERE at.user_id = ? ORDER BY at.started_at DESC LIMIT 20
        """,
        (user.id,),
    ).fetchall()
    in_progress = []
    recent_results = []
    passed_total = 0
    submitted_total = 0
    for row in attempt_rows:
        base = {
            "id": row["id"],
            "assessment_slug": row["assessment_slug"],
            "assessment_title": row["assessment_title"],
            "specialization_name": row["specialization_name"],
            "specialization_accent": row["specialization_accent"],
            "status": row["status"],
            "started_at": row["started_at"],
        }
        if row["status"] == "in_progress":
            in_progress.append(base)
        else:
            submitted_total += 1
            if row["passed"]:
                passed_total += 1
            base.update(
                {
                    "score": row["score"],
                    "max_score": row["max_score"],
                    "percent": round((row["score"] / row["max_score"]) * 100) if row["max_score"] else 0,
                    "passed": bool(row["passed"]),
                    "submitted_at": row["submitted_at"],
                }
            )
            recent_results.append(base)

    evidence_counts = conn.execute(
        "SELECT status, COUNT(*) AS c FROM evidence_submissions WHERE user_id = ? GROUP BY status", (user.id,)
    ).fetchall()
    evidence_by_status = {row["status"]: row["c"] for row in evidence_counts}
    recent_evidence = [
        dict(row)
        for row in conn.execute(
            """
            SELECT e.id, e.title, e.status, e.updated_at, e.submitted_at, c.title AS challenge_title, c.slug AS challenge_slug
            FROM evidence_submissions e LEFT JOIN challenges c ON c.id = e.challenge_id
            WHERE e.user_id = ? ORDER BY e.updated_at DESC LIMIT 4
            """,
            (user.id,),
        ).fetchall()
    ]
    notifications = [
        dict(row)
        for row in conn.execute(
            "SELECT id, title, body, kind, link, read_at, created_at FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 5",
            (user.id,),
        ).fetchall()
    ]
    unread = conn.execute(
        "SELECT COUNT(*) AS c FROM notifications WHERE user_id = ? AND read_at IS NULL", (user.id,)
    ).fetchone()["c"]
    skills_data = compute_skills(conn, user.id)
    ai = ai_status()

    # Real, actionable next steps derived from published catalog and own history.
    next_actions: list[dict] = []
    if not full or not full["specialization_id"]:
        next_actions.append(
            {
                "kind": "profile",
                "title": "Choose your specialization",
                "detail": "Set a focus area so the dashboard can surface relevant challenges and assessments.",
                "href": "/app/profile",
                "cta": "Complete profile",
            }
        )
    elif spec:
        pending_assessments = conn.execute(
            """
            SELECT a.slug, a.title, a.summary, a.difficulty, a.duration_minutes FROM assessments a
            WHERE a.specialization_id = ? AND a.status = 'published'
              AND NOT EXISTS (
                SELECT 1 FROM assessment_attempts at WHERE at.assessment_id = a.id AND at.user_id = ? AND at.passed = 1
              )
            ORDER BY a.duration_minutes ASC LIMIT 1
            """,
            (spec["id"], user.id),
        ).fetchone()
        if pending_assessments:
            next_actions.append(
                {
                    "kind": "assessment",
                    "title": f"Take: {pending_assessments['title']}",
                    "detail": f"{pending_assessments['difficulty'].title()} knowledge check · {pending_assessments['duration_minutes']} min · not yet passed",
                    "href": f"/app/assessments/{pending_assessments['slug']}",
                    "cta": "Open assessment",
                }
            )
        challenge = conn.execute(
            """
            SELECT c.slug, c.title, c.summary, c.estimated_minutes FROM challenges c
            WHERE c.specialization_id = ? AND c.status = 'published'
              AND NOT EXISTS (
                SELECT 1 FROM evidence_submissions e WHERE e.challenge_id = c.id AND e.user_id = ? AND e.status = 'submitted'
              )
            ORDER BY c.estimated_minutes ASC LIMIT 1
            """,
            (spec["id"], user.id),
        ).fetchone()
        if challenge:
            next_actions.append(
                {
                    "kind": "challenge",
                    "title": f"Practice: {challenge['title']}",
                    "detail": f"{challenge['summary']}",
                    "href": f"/app/challenges/{challenge['slug']}",
                    "cta": "Open challenge",
                }
            )
    if not enrolled_paths:
        path = conn.execute(
            """
            SELECT cp.slug, cp.title, cp.summary FROM career_paths cp
            WHERE (? IS NULL OR cp.specialization_id = ?) ORDER BY cp.title LIMIT 1
            """,
            (spec["id"] if spec else None, spec["id"] if spec else None),
        ).fetchone()
        if path:
            next_actions.append(
                {
                    "kind": "career_path",
                    "title": f"Follow a career path: {path['title']}",
                    "detail": path["summary"],
                    "href": f"/app/careers/{path['slug']}",
                    "cta": "View career path",
                }
            )

    return {
        "profile": {
            "id": full["id"] if full else user.id,
            "full_name": full["full_name"] if full else user.full_name,
            "specialization": dict(spec) if spec else None,
        },
        "catalog": {
            "published_challenges": conn.execute("SELECT COUNT(*) AS c FROM challenges WHERE status = 'published'").fetchone()["c"],
            "published_assessments": conn.execute("SELECT COUNT(*) AS c FROM assessments WHERE status = 'published'").fetchone()["c"],
            "career_paths": conn.execute("SELECT COUNT(*) AS c FROM career_paths").fetchone()["c"],
            "specializations": conn.execute("SELECT COUNT(*) AS c FROM specializations").fetchone()["c"],
        },
        "my_stats": {
            "assessments_submitted": submitted_total,
            "assessments_passed": passed_total,
            "assessments_in_progress": len(in_progress),
            "evidence_drafts": evidence_by_status.get("draft", 0),
            "evidence_submitted": evidence_by_status.get("submitted", 0),
            "paths_followed": len(enrolled_paths),
            "skills_proficient": skills_data["summary"]["proficient"],
            "skills_developing": skills_data["summary"]["developing"],
            "skills_not_assessed": skills_data["summary"]["not_assessed"],
        },
        "enrolled_paths": enrolled_paths,
        "in_progress_attempts": in_progress,
        "recent_results": recent_results[:5],
        "recent_evidence": recent_evidence,
        "notifications": notifications,
        "unread_notifications": unread,
        "next_actions": next_actions,
        "system_status": {
            "cyber_range": {"status": "not_connected", "label": "Cyber range not connected", "detail": RANGE_NOTE},
            "evaluation_engine": {"status": "not_connected", "label": "Evaluation engine not connected", "detail": "Evidence is stored and locked for future evaluation; no automated or human scoring runs in this alpha."},
            "ai": {"status": ai["status"], "label": {"disabled": "AI provider disabled", "misconfigured": "AI provider misconfigured", "configured": "AI provider configured (advisory only)"}[ai["status"]], "detail": ai["detail"]},
        },
        "generated_at": now_iso(),
    }

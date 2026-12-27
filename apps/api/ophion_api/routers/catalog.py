from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request

from ..audit import write_audit
from ..db import get_db
from ..deps import CurrentUser, get_current_user, get_current_user_optional
from ..errors import ProblemError
from ..security import client_ip
from ..serializers import serialize_specialization
from ..services.ai import ai_status
from ..services.skills import latest_attempt_score
from ..utils import now_iso, row_to_dict

router = APIRouter(prefix="/api/v1", tags=["catalog"])

RANGE_DETAIL = "Cyber-range infrastructure, the Session Gateway, and Kali workspaces are not connected in this internal alpha. Lab blueprints are catalogued for planning only; nothing can be launched."


def _json_list(value: str | None) -> list:
    if not value:
        return []
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, list) else []
    except (ValueError, TypeError):
        return []


def _spec_rows(conn) -> list[dict]:
    specs = conn.execute("SELECT * FROM specializations ORDER BY order_index ASC").fetchall()
    result = []
    for spec in specs:
        item = serialize_specialization(spec)
        item["challenge_count"] = conn.execute(
            "SELECT COUNT(*) AS c FROM challenges WHERE specialization_id = ? AND status = 'published'", (spec["id"],)
        ).fetchone()["c"]
        item["assessment_count"] = conn.execute(
            "SELECT COUNT(*) AS c FROM assessments WHERE specialization_id = ? AND status = 'published'", (spec["id"],)
        ).fetchone()["c"]
        item["career_path_count"] = conn.execute(
            "SELECT COUNT(*) AS c FROM career_paths WHERE specialization_id = ?", (spec["id"],)
        ).fetchone()["c"]
        result.append(item)
    return result


def _challenge_summary(row) -> dict:
    return {
        "id": row["id"],
        "slug": row["slug"],
        "title": row["title"],
        "summary": row["summary"],
        "specialization_id": row["specialization_id"],
        "specialization_name": row["specialization_name"],
        "specialization_slug": row["specialization_slug"],
        "specialization_accent": row["specialization_accent"],
        "difficulty": row["difficulty"],
        "estimated_minutes": row["estimated_minutes"],
        "skills": _json_list(row["skills_json"]),
        "status": row["status"],
    }


def _assessment_summary(row, conn, user_id: str | None) -> dict:
    question_count = conn.execute(
        "SELECT COUNT(*) AS c, COALESCE(SUM(points), 0) AS max_score FROM assessment_questions WHERE assessment_id = ?",
        (row["id"],),
    ).fetchone()
    return {
        "id": row["id"],
        "slug": row["slug"],
        "title": row["title"],
        "summary": row["summary"],
        "specialization_id": row["specialization_id"],
        "specialization_name": row["specialization_name"],
        "specialization_accent": row["specialization_accent"],
        "difficulty": row["difficulty"],
        "duration_minutes": row["duration_minutes"],
        "passing_score": row["passing_score"],
        "question_count": question_count["c"],
        "max_score": question_count["max_score"],
        "latest_result": latest_attempt_score(conn, user_id, row["id"]) if user_id else None,
    }


def _career_path_detail(conn, row, user_id: str | None) -> dict:
    spec = conn.execute("SELECT * FROM specializations WHERE id = ?", (row["specialization_id"],)).fetchone()
    spec_generic = serialize_specialization(spec)
    skills = conn.execute(
        "SELECT id, slug, name, description FROM skills WHERE specialization_id = ? ORDER BY id", (row["specialization_id"],)
    ).fetchall()
    challenges = conn.execute(
        """
        SELECT c.*, sp.name AS specialization_name, sp.slug AS specialization_slug, sp.accent AS specialization_accent
        FROM challenges c JOIN specializations sp ON sp.id = c.specialization_id
        WHERE c.specialization_id = ? AND c.status = 'published' ORDER BY c.estimated_minutes ASC
        """,
        (row["specialization_id"],),
    ).fetchall()
    assessments = conn.execute(
        """
        SELECT a.*, sp.name AS specialization_name, sp.accent AS specialization_accent
        FROM assessments a JOIN specializations sp ON sp.id = a.specialization_id
        WHERE a.specialization_id = ? AND a.status = 'published' ORDER BY a.duration_minutes ASC
        """,
        (row["specialization_id"],),
    ).fetchall()
    assessment_summaries = [_assessment_summary(a, conn, user_id) for a in assessments]
    passed = sum(1 for a in assessment_summaries if a["latest_result"] and a["latest_result"]["passed"])
    enrollment = None
    challenge_submitted = 0
    if user_id:
        row_enroll = conn.execute(
            "SELECT created_at FROM career_path_enrollments WHERE user_id = ? AND career_path_id = ?",
            (user_id, row["id"]),
        ).fetchone()
        if row_enroll:
            enrollment = {"enrolled": True, "enrolled_at": row_enroll["created_at"]}
        else:
            enrollment = {"enrolled": False, "enrolled_at": None}
        if challenges:
            ids = [c["id"] for c in challenges]
            placeholders = ",".join("?" for _ in ids)
            challenge_submitted = conn.execute(
                f"""
                SELECT COUNT(DISTINCT challenge_id) AS c FROM evidence_submissions
                WHERE user_id = ? AND status = 'submitted' AND challenge_id IN ({placeholders})
                """,
                (user_id, *ids),
            ).fetchone()["c"]
    total_assessments = len(assessment_summaries)
    return {
        "id": row["id"],
        "slug": row["slug"],
        "title": row["title"],
        "summary": row["summary"],
        "description": row["description"],
        "level": row["level"],
        "duration_weeks": row["duration_weeks"],
        "stages": _json_list(row["stages_json"]),
        "specialization": spec_generic,
        "skills": [dict(s) for s in skills],
        "challenges": [_challenge_summary(c) for c in challenges],
        "assessments": assessment_summaries,
        "enrollment": enrollment,
        "progress": {
            "assessments_total": total_assessments,
            "assessments_passed": passed,
            "percent": round((passed / total_assessments) * 100) if total_assessments else 0,
            "challenges_total": len(challenges),
            "challenges_with_submitted_evidence": challenge_submitted,
            "derivation": "Derived only from your own submitted, server-scored assessment attempts and submitted evidence.",
        },
    }


def _get_career_path_or_404(conn, slug: str):
    row = conn.execute(
        """
        SELECT cp.*, sp.name AS specialization_name, sp.accent AS specialization_accent
        FROM career_paths cp JOIN specializations sp ON sp.id = cp.specialization_id
        WHERE cp.slug = ?
        """,
        (slug,),
    ).fetchone()
    if not row:
        raise ProblemError(404, "Career path not found", "No career path matches that address.", code="not_found")
    return row


@router.get("/specializations")
def list_specializations(conn=Depends(get_db)) -> dict:
    specs = _spec_rows(conn)
    return {"items": specs, "total": len(specs)}


@router.get("/public/overview")
def public_overview(conn=Depends(get_db)) -> dict:
    specs = _spec_rows(conn)
    paths = conn.execute(
        """
        SELECT cp.id, cp.slug, cp.title, cp.summary, cp.level, cp.duration_weeks,
               sp.name AS specialization_name, sp.slug AS specialization_slug, sp.accent AS specialization_accent
        FROM career_paths cp JOIN specializations sp ON sp.id = cp.specialization_id
        ORDER BY sp.order_index ASC
        """
    ).fetchall()
    ai = ai_status()
    published_challenges = conn.execute("SELECT COUNT(*) AS c FROM challenges WHERE status = 'published'").fetchone()["c"]
    published_assessments = conn.execute("SELECT COUNT(*) AS c FROM assessments WHERE status = 'published'").fetchone()["c"]
    skills_count = conn.execute("SELECT COUNT(*) AS c FROM skills").fetchone()["c"]
    planned_labs = conn.execute("SELECT COUNT(*) AS c FROM lab_environments WHERE status IN ('planned', 'unavailable', 'retired')").fetchone()["c"]
    return {
        "product": {"name": "OPHION", "tagline": "Practice. Prove. Get Discovered."},
        "counts": {
            "specializations": len(specs),
            "career_paths": len(paths),
            "published_challenges": published_challenges,
            "published_assessments": published_assessments,
            "skills": skills_count,
            "planned_labs": planned_labs,
            "launchable_labs": 0,
        },
        "specializations": specs,
        "career_paths": [dict(p) for p in paths],
        "capabilities": {
            "cyber_range": {
                "status": "not_connected",
                "label": "Not connected",
                "detail": RANGE_DETAIL,
            },
            "ai": {
                "status": ai["status"],
                "label": {"disabled": "Provider disabled", "misconfigured": "Misconfigured", "configured": "Configured (advisory)"}[ai["status"]],
                "detail": ai["detail"],
            },
            "evaluation_engine": {
                "status": "not_connected",
                "label": "Not connected (planned)",
                "detail": "Automated evidence evaluation, rubric scoring, and human assessor workflows are not implemented in this internal team alpha. Submitted evidence is locked and shown as awaiting evaluation.",
            },
            "evidence_scanning": {
                "status": "not_available",
                "label": "Not available",
                "detail": "Uploaded files are stored quarantined and are never rendered or downloadable. Malware scanning is not connected.",
            },
        },
    }


@router.get("/career-paths")
def list_career_paths(conn=Depends(get_db), user: CurrentUser | None = Depends(get_current_user_optional), specialization: str | None = None) -> dict:
    rows = conn.execute(
        """
        SELECT cp.*, sp.slug AS specialization_slug, sp.name AS specialization_name, sp.accent AS specialization_accent
        FROM career_paths cp JOIN specializations sp ON sp.id = cp.specialization_id
        ORDER BY sp.order_index ASC
        """
    ).fetchall()
    items = []
    for row in rows:
        if specialization and row["specialization_slug"] != specialization:
            continue
        detail = _career_path_detail(conn, row, user.id if user else None)
        spec = detail["specialization"]
        items.append(
            {
                "id": row["id"],
                "slug": row["slug"],
                "title": row["title"],
                "summary": row["summary"],
                "level": row["level"],
                "duration_weeks": row["duration_weeks"],
                "specialization": {
                    "id": spec["id"],
                    "slug": spec["slug"],
                    "name": spec["name"],
                    "accent": spec["accent"],
                    "icon": spec["icon"],
                },
                "stage_count": len(detail["stages"]),
                "skill_count": len(detail["skills"]),
                "challenge_count": len(detail["challenges"]),
                "assessment_count": len(detail["assessments"]),
                "enrollment": detail["enrollment"],
                "progress": detail["progress"],
            }
        )
    return {"items": items, "total": len(items)}


@router.get("/career-paths/{slug}")
def get_career_path(slug: str, conn=Depends(get_db), user: CurrentUser | None = Depends(get_current_user_optional)) -> dict:
    row = _get_career_path_or_404(conn, slug)
    return _career_path_detail(conn, row, user.id if user else None)


@router.post("/career-paths/{slug}/enroll")
def enroll_career_path(slug: str, request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    row = _get_career_path_or_404(conn, slug)
    existing = conn.execute(
        "SELECT created_at FROM career_path_enrollments WHERE user_id = ? AND career_path_id = ?", (user.id, row["id"])
    ).fetchone()
    if not existing:
        now = now_iso()
        conn.execute(
            "INSERT INTO career_path_enrollments (user_id, career_path_id, created_at) VALUES (?, ?, ?)",
            (user.id, row["id"], now),
        )
        write_audit(
            conn,
            "career_path.enrolled",
            actor_id=user.id,
            actor_email=user.email,
            target_type="career_path",
            target_id=row["id"],
            request_id=request.state.request_id,
            ip=client_ip(request),
        )
    return _career_path_detail(conn, row, user.id)


@router.delete("/career-paths/{slug}/enroll")
def unenroll_career_path(slug: str, request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    row = _get_career_path_or_404(conn, slug)
    cur = conn.execute(
        "DELETE FROM career_path_enrollments WHERE user_id = ? AND career_path_id = ?", (user.id, row["id"])
    )
    if cur.rowcount:
        write_audit(
            conn,
            "career_path.unenrolled",
            actor_id=user.id,
            actor_email=user.email,
            target_type="career_path",
            target_id=row["id"],
            request_id=request.state.request_id,
            ip=client_ip(request),
        )
    return _career_path_detail(conn, row, user.id)


@router.get("/challenges")
def list_challenges(
    specialization: str | None = None,
    difficulty: str | None = None,
    q: str | None = None,
    conn=Depends(get_db),
) -> dict:
    clauses = ["c.status = 'published'"]
    params: list = []
    if specialization:
        clauses.append("sp.slug = ?")
        params.append(specialization)
    if difficulty:
        if difficulty not in {"foundation", "intermediate", "advanced", "expert"}:
            raise ProblemError(422, "Validation failed", "Unknown difficulty filter.", code="validation_error", errors=[{"field": "difficulty", "message": "Unknown difficulty filter.", "code": "invalid"}])
        clauses.append("c.difficulty = ?")
        params.append(difficulty)
    if q:
        needle = f"%{q.strip()[:100]}%"
        clauses.append("(c.title LIKE ? OR c.summary LIKE ?)")
        params.extend([needle, needle])
    rows = conn.execute(
        f"""
        SELECT c.*, sp.name AS specialization_name, sp.slug AS specialization_slug, sp.accent AS specialization_accent
        FROM challenges c JOIN specializations sp ON sp.id = c.specialization_id
        WHERE {' AND '.join(clauses)} ORDER BY sp.order_index ASC, c.estimated_minutes ASC
        """,
        params,
    ).fetchall()
    skill_names = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM skills").fetchall()}
    labs = conn.execute(
        "SELECT id, name, status, specialization_id, availability_note FROM lab_environments WHERE status != 'draft'"
    ).fetchall()
    lab_by_spec: dict[str, dict] = {}
    for lab in labs:
        if lab["specialization_id"] and lab["specialization_id"] not in lab_by_spec:
            lab_by_spec[lab["specialization_id"]] = dict(lab)
    items = []
    for row in rows:
        item = _challenge_summary(row)
        item["skills_detail"] = [{"id": sid, "name": skill_names.get(sid, sid)} for sid in item["skills"]]
        item["objectives_count"] = len(_json_list(row["objectives_json"]))
        item["evidence_requirements_count"] = len(_json_list(row["evidence_requirements_json"]))
        lab = lab_by_spec.get(row["specialization_id"])
        item["practical_lab"] = {
            "available": False,
            "blueprint_name": lab["name"] if lab else None,
            "status": lab["status"] if lab else None,
            "note": RANGE_DETAIL,
        }
        items.append(item)
    return {"items": items, "total": len(items)}


@router.get("/challenges/{slug}")
def get_challenge(slug: str, conn=Depends(get_db), user: CurrentUser | None = Depends(get_current_user_optional)) -> dict:
    row = conn.execute(
        """
        SELECT c.*, sp.name AS specialization_name, sp.slug AS specialization_slug, sp.accent AS specialization_accent
        FROM challenges c JOIN specializations sp ON sp.id = c.specialization_id
        WHERE c.slug = ? AND c.status = 'published'
        """,
        (slug,),
    ).fetchone()
    if not row:
        raise ProblemError(404, "Challenge not found", "No published challenge matches that address.", code="not_found")
    skill_ids = _json_list(row["skills_json"])
    skill_rows = conn.execute(
        "SELECT s.id, s.name, s.description FROM skills s WHERE s.specialization_id = ? ORDER BY s.id", (row["specialization_id"],)
    ).fetchall()
    skills_by_id = {s["id"]: dict(s) for s in skill_rows}
    labs = conn.execute(
        "SELECT * FROM lab_environments WHERE specialization_id = ? AND status != 'draft' ORDER BY name", (row["specialization_id"],)
    ).fetchall()
    assessments = conn.execute(
        """
        SELECT a.*, sp.name AS specialization_name, sp.accent AS specialization_accent
        FROM assessments a JOIN specializations sp ON sp.id = a.specialization_id
        WHERE a.specialization_id = ? AND a.status = 'published' ORDER BY a.duration_minutes ASC
        """,
        (row["specialization_id"],),
    ).fetchall()
    my_evidence = []
    if user:
        my_evidence = [
            {"id": e["id"], "title": e["title"], "status": e["status"], "updated_at": e["updated_at"], "submitted_at": e["submitted_at"]}
            for e in conn.execute(
                "SELECT id, title, status, updated_at, submitted_at FROM evidence_submissions WHERE user_id = ? AND challenge_id = ? ORDER BY updated_at DESC",
                (user.id, row["id"]),
            ).fetchall()
        ]
    return {
        "id": row["id"],
        "slug": row["slug"],
        "title": row["title"],
        "summary": row["summary"],
        "description": row["description"],
        "specialization_id": row["specialization_id"],
        "specialization_name": row["specialization_name"],
        "specialization_slug": row["specialization_slug"],
        "specialization_accent": row["specialization_accent"],
        "difficulty": row["difficulty"],
        "estimated_minutes": row["estimated_minutes"],
        "lab_requirement": row["lab_requirement"],
        "objectives": _json_list(row["objectives_json"]),
        "evidence_requirements": _json_list(row["evidence_requirements_json"]),
        "skills": [skills_by_id.get(sid, {"id": sid, "name": sid, "description": ""}) for sid in skill_ids],
        "practical_lab": {
            "available": False,
            "connected": False,
            "note": RANGE_DETAIL,
            "blueprints": [
                {
                    "id": lab["id"],
                    "slug": lab["slug"],
                    "name": lab["name"],
                    "target_class": lab["target_class"],
                    "status": lab["status"],
                    "availability_note": lab["availability_note"],
                }
                for lab in labs
            ],
        },
        "related_assessments": [_assessment_summary(a, conn, user.id if user else None) for a in assessments],
        "my_evidence": my_evidence,
        "published_at": row["published_at"],
    }


@router.get("/labs")
def list_labs(conn=Depends(get_db), _: CurrentUser = Depends(get_current_user)) -> dict:
    rows = conn.execute(
        """
        SELECT l.*, sp.name AS specialization_name, sp.slug AS specialization_slug, sp.accent AS specialization_accent
        FROM lab_environments l LEFT JOIN specializations sp ON sp.id = l.specialization_id
        WHERE l.status != 'draft' ORDER BY l.name
        """
    ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        del item["created_by"]
        item["launch_available"] = False
        item["range_connected"] = False
        item["launch_note"] = RANGE_DETAIL
        items.append(item)
    return {
        "items": items,
        "total": len(items),
        "range_connected": False,
        "detail": RANGE_DETAIL,
    }

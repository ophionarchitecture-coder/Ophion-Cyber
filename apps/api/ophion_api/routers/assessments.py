from __future__ import annotations

import json
import secrets
from typing import Any

from fastapi import APIRouter, Depends, Request

from ..audit import write_audit
from ..db import get_db
from ..deps import CurrentUser, get_current_user
from ..errors import ProblemError, field_error
from ..schemas import SubmitAnswersIn
from ..security import audit_denied, client_ip
from ..services.notifications import create_notification
from ..utils import now_iso

router = APIRouter(prefix="/api/v1", tags=["assessments"])

INSTRUCTIONS = (
    "Answer every question. Answers are submitted once and graded on the server; "
    "submitted attempts are immutable, and you may start a new attempt afterwards."
)


def _json_obj(value: str | None) -> dict[str, Any]:
    if not value:
        return {}
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, dict) else {}
    except (ValueError, TypeError):
        return {}


def _json_list(value: str | None) -> list[Any]:
    if not value:
        return []
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, list) else []
    except (ValueError, TypeError):
        return []


def _assessment_meta(row) -> dict[str, Any]:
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
        "duration_minutes": row["duration_minutes"],
        "passing_score": row["passing_score"],
    }


def _attempt_meta(row) -> dict[str, Any]:
    return {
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
        "percent": round((row["score"] / row["max_score"]) * 100) if row["status"] == "submitted" and row["max_score"] else None,
        "passed": None if row["passed"] is None else bool(row["passed"]),
        "started_at": row["started_at"],
        "submitted_at": row["submitted_at"],
    }


def _load_assessment(conn, slug: str):
    row = conn.execute(
        """
        SELECT a.*, sp.name AS specialization_name, sp.slug AS specialization_slug, sp.accent AS specialization_accent
        FROM assessments a JOIN specializations sp ON sp.id = a.specialization_id
        WHERE a.slug = ? AND a.status = 'published'
        """,
        (slug,),
    ).fetchone()
    if not row:
        raise ProblemError(404, "Assessment not found", "No published assessment matches that address.", code="not_found")
    return row


def _load_owned_attempt(conn, attempt_id: str, user: CurrentUser, request: Request):
    row = conn.execute(
        """
        SELECT at.*, a.slug AS assessment_slug, a.title AS assessment_title, a.summary AS assessment_summary,
               a.description AS assessment_description, a.specialization_id AS assessment_specialization_id,
               a.difficulty, a.duration_minutes, a.passing_score, a.status AS assessment_status,
               sp.name AS specialization_name, sp.slug AS specialization_slug, sp.accent AS specialization_accent
        FROM assessment_attempts at
        JOIN assessments a ON a.id = at.assessment_id
        JOIN specializations sp ON sp.id = a.specialization_id
        WHERE at.id = ?
        """,
        (attempt_id,),
    ).fetchone()
    if not row:
        raise ProblemError(404, "Attempt not found", "No assessment attempt matches that id.", code="not_found")
    if row["user_id"] != user.id or row["assessment_status"] != "published":
        audit_denied(
            "assessment.attempt_access_denied",
            request,
            actor_id=user.id,
            actor_email=user.email,
            target_type="assessment_attempt",
            target_id=attempt_id,
            metadata={"reason": "not_owner" if row["user_id"] != user.id else "assessment_not_published"},
        )
        raise ProblemError(404, "Attempt not found", "No assessment attempt matches that id.", code="not_found")
    return row


def _attempt_payload(conn, row) -> dict[str, Any]:
    assessment = {
        "id": row["assessment_id"],
        "slug": row["assessment_slug"],
        "title": row["assessment_title"],
        "summary": row["assessment_summary"],
        "description": row["assessment_description"],
        "specialization_id": row["assessment_specialization_id"],
        "specialization_name": row["specialization_name"],
        "specialization_slug": row["specialization_slug"],
        "specialization_accent": row["specialization_accent"],
        "difficulty": row["difficulty"],
        "duration_minutes": row["duration_minutes"],
        "passing_score": row["passing_score"],
    }
    question_rows = conn.execute(
        """
        SELECT q.*, s.name AS skill_name FROM assessment_questions q
        LEFT JOIN skills s ON s.id = q.skill_id
        WHERE q.assessment_id = ? ORDER BY q.order_index ASC, q.id ASC
        """,
        (row["assessment_id"],),
    ).fetchall()
    passed = None if row["passed"] is None else bool(row["passed"])
    percent = round((row["score"] / row["max_score"]) * 100) if row["status"] == "submitted" and row["max_score"] else None
    base = {
        "id": row["id"],
        "assessment": assessment,
        "status": row["status"],
        "started_at": row["started_at"],
        "submitted_at": row["submitted_at"],
        "score": row["score"],
        "max_score": row["max_score"],
        "percent": percent,
        "passed": passed,
        "question_count": len(question_rows),
    }
    if row["status"] == "in_progress":
        # Never expose correct answers or explanations while an attempt is open.
        base["questions"] = [
            {
                "id": q["id"],
                "order_index": q["order_index"],
                "prompt": q["prompt"],
                "options": _json_list(q["options_json"]),
                "points": q["points"],
                "skill_id": q["skill_id"],
                "skill_name": q["skill_name"],
            }
            for q in question_rows
        ]
        base["instructions"] = INSTRUCTIONS
        return base
    results = _json_obj(row["results_json"])
    base["questions"] = results.get("questions", [])
    base["skills"] = results.get("skills", [])
    base["grade"] = results.get("grade", "passed" if passed else "not_yet")
    return base


@router.get("/assessments")
def list_assessments(
    specialization: str | None = None,
    difficulty: str | None = None,
    user: CurrentUser = Depends(get_current_user),
    conn=Depends(get_db),
) -> dict:
    clauses = ["a.status = 'published'"]
    params: list[Any] = []
    if specialization:
        clauses.append("sp.slug = ?")
        params.append(specialization)
    if difficulty:
        clauses.append("a.difficulty = ?")
        params.append(difficulty)
    rows = conn.execute(
        f"""
        SELECT a.*, sp.name AS specialization_name, sp.slug AS specialization_slug, sp.accent AS specialization_accent
        FROM assessments a JOIN specializations sp ON sp.id = a.specialization_id
        WHERE {' AND '.join(clauses)} ORDER BY sp.order_index ASC, a.duration_minutes ASC
        """,
        params,
    ).fetchall()
    items = []
    for row in rows:
        stats = conn.execute(
            "SELECT COUNT(*) AS c, COALESCE(SUM(points), 0) AS max_score FROM assessment_questions WHERE assessment_id = ?",
            (row["id"],),
        ).fetchone()
        attempts = conn.execute(
            "SELECT status, score, max_score, passed FROM assessment_attempts WHERE assessment_id = ? AND user_id = ?",
            (row["id"], user.id),
        ).fetchall()
        submitted = [a for a in attempts if a["status"] == "submitted"]
        best = max(submitted, key=lambda a: (a["score"] or 0), default=None)
        in_progress = next((a for a in attempts if a["status"] == "in_progress"), None)
        items.append(
            {
                **_assessment_meta(row),
                "question_count": stats["c"],
                "max_score": stats["max_score"],
                "my_attempts": {
                    "total": len(attempts),
                    "submitted": len(submitted),
                    "has_in_progress": in_progress is not None,
                    "passed_ever": any(bool(a["passed"]) for a in submitted),
                    "best_percent": round((best["score"] / best["max_score"]) * 100) if best and best["max_score"] else None,
                },
            }
        )
    return {"items": items, "total": len(items)}


@router.get("/assessments/{slug}")
def get_assessment(slug: str, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    row = _load_assessment(conn, slug)
    stats = conn.execute(
        "SELECT COUNT(*) AS c, COALESCE(SUM(points), 0) AS max_score FROM assessment_questions WHERE assessment_id = ?",
        (row["id"],),
    ).fetchone()
    attempts = conn.execute(
        """
        SELECT at.*, a.slug AS assessment_slug, a.title AS assessment_title, a.difficulty,
               sp.name AS specialization_name, sp.accent AS specialization_accent
        FROM assessment_attempts at JOIN assessments a ON a.id = at.assessment_id
        JOIN specializations sp ON sp.id = a.specialization_id
        WHERE at.assessment_id = ? AND at.user_id = ? ORDER BY at.started_at DESC
        """,
        (row["id"], user.id),
    ).fetchall()
    in_progress = next((a for a in attempts if a["status"] == "in_progress"), None)
    return {
        **_assessment_meta(row),
        "question_count": stats["c"],
        "max_score": stats["max_score"],
        "instructions": INSTRUCTIONS,
        "active_attempt_id": in_progress["id"] if in_progress else None,
        "attempts": [_attempt_meta(a) for a in attempts],
    }


@router.post("/assessments/{slug}/attempts")
def start_attempt(slug: str, request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    assessment = _load_assessment(conn, slug)
    question_count = conn.execute(
        "SELECT COUNT(*) AS c FROM assessment_questions WHERE assessment_id = ?", (assessment["id"],)
    ).fetchone()["c"]
    if question_count == 0:
        raise ProblemError(409, "Assessment not ready", "This assessment has no questions yet, so it cannot be started.", code="assessment_empty")
    existing = conn.execute(
        "SELECT id FROM assessment_attempts WHERE assessment_id = ? AND user_id = ? AND status = 'in_progress' ORDER BY started_at DESC LIMIT 1",
        (assessment["id"], user.id),
    ).fetchone()
    created = False
    if existing:
        attempt_id = existing["id"]
    else:
        attempt_id = secrets.token_hex(12)
        conn.execute(
            "INSERT INTO assessment_attempts (id, assessment_id, user_id, status, started_at) VALUES (?, ?, ?, 'in_progress', ?)",
            (attempt_id, assessment["id"], user.id, now_iso()),
        )
        write_audit(
            conn,
            "assessment.attempt_started",
            actor_id=user.id,
            actor_email=user.email,
            target_type="assessment",
            target_id=assessment["id"],
            request_id=request.state.request_id,
            ip=client_ip(request),
            metadata={"attempt_id": attempt_id},
        )
        created = True
    row = conn.execute(
        """
        SELECT at.*, a.slug AS assessment_slug, a.title AS assessment_title, a.summary AS assessment_summary,
               a.description AS assessment_description, a.specialization_id AS assessment_specialization_id,
               a.difficulty, a.duration_minutes, a.passing_score, a.status AS assessment_status,
               sp.name AS specialization_name, sp.slug AS specialization_slug, sp.accent AS specialization_accent
        FROM assessment_attempts at JOIN assessments a ON a.id = at.assessment_id
        JOIN specializations sp ON sp.id = a.specialization_id WHERE at.id = ?
        """,
        (attempt_id,),
    ).fetchone()
    payload = _attempt_payload(conn, row)
    return {"attempt": payload, "created": created}


@router.get("/assessment-attempts/{attempt_id}")
def get_attempt(attempt_id: str, request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    row = _load_owned_attempt(conn, attempt_id, user, request)
    return _attempt_payload(conn, row)


@router.post("/assessment-attempts/{attempt_id}/submit")
def submit_attempt(attempt_id: str, payload: SubmitAnswersIn, request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    row = _load_owned_attempt(conn, attempt_id, user, request)
    if row["status"] != "in_progress":
        raise ProblemError(
            409,
            "Attempt already submitted",
            "Submitted attempts are immutable. Start a new attempt if you want to try again.",
            code="attempt_locked",
        )
    questions = conn.execute(
        """
        SELECT q.*, s.name AS skill_name FROM assessment_questions q
        LEFT JOIN skills s ON s.id = q.skill_id
        WHERE q.assessment_id = ? ORDER BY q.order_index ASC, q.id ASC
        """,
        (row["assessment_id"],),
    ).fetchall()
    if not questions:
        raise ProblemError(409, "Assessment not ready", "This assessment has no questions.", code="assessment_empty")

    errors: list[dict[str, str]] = []
    valid_ids = {q["id"] for q in questions}
    for q in questions:
        if q["id"] not in payload.answers:
            errors.append(field_error(f"answers.{q['id']}", "An answer is required.", "required"))
        else:
            idx = payload.answers[q["id"]]
            if idx < 0 or idx >= len(_json_list(q["options_json"])):
                errors.append(field_error(f"answers.{q['id']}", "Answer index is out of range.", "out_of_range"))
    for key in payload.answers:
        if key not in valid_ids:
            errors.append(field_error(f"answers.{key}", "Unknown question for this assessment.", "unknown_question"))
    if errors:
        raise ProblemError(422, "Validation failed", "Some answers are missing or invalid.", code="validation_error", errors=errors)

    graded_questions = []
    skill_stats: dict[str, dict[str, Any]] = {}
    score = 0
    max_score = 0
    for q in questions:
        options = _json_list(q["options_json"])
        selected = payload.answers[q["id"]]
        correct_index = int(q["correct_index"])
        is_correct = selected == correct_index
        points = int(q["points"])
        awarded = points if is_correct else 0
        score += awarded
        max_score += points
        graded_questions.append(
            {
                "id": q["id"],
                "order_index": q["order_index"],
                "prompt": q["prompt"],
                "options": options,
                "selected_index": selected,
                "correct_index": correct_index,
                "correct": is_correct,
                "points_awarded": awarded,
                "max_points": points,
                "skill_id": q["skill_id"],
                "skill_name": q["skill_name"],
                "explanation": q["explanation"],
            }
        )
        if q["skill_id"]:
            bucket = skill_stats.setdefault(
                q["skill_id"],
                {"skill_id": q["skill_id"], "skill_name": q["skill_name"], "earned_points": 0, "max_points": 0, "correct_questions": 0, "question_count": 0},
            )
            bucket["earned_points"] += awarded
            bucket["max_points"] += points
            bucket["correct_questions"] += 1 if is_correct else 0
            bucket["question_count"] += 1
    passing_score = int(row["passing_score"])
    passed = max_score > 0 and (score * 100) >= (passing_score * max_score)
    percent = round((score / max_score) * 100) if max_score else 0
    results = {
        "percent": percent,
        "grade": "passed" if passed else "not_yet",
        "passing_score": passing_score,
        "questions": graded_questions,
        "skills": list(skill_stats.values()),
    }
    submitted_at = now_iso()
    cur = conn.execute(
        """
        UPDATE assessment_attempts
        SET status = 'submitted', answers_json = ?, results_json = ?, score = ?, max_score = ?, passed = ?, submitted_at = ?
        WHERE id = ? AND status = 'in_progress'
        """,
        (json.dumps(payload.answers), json.dumps(results), score, max_score, 1 if passed else 0, submitted_at, attempt_id),
    )
    if cur.rowcount != 1:
        raise ProblemError(409, "Attempt already submitted", "This attempt was already submitted.", code="attempt_locked")
    write_audit(
        conn,
        "assessment.submitted",
        actor_id=user.id,
        actor_email=user.email,
        target_type="assessment",
        target_id=row["assessment_id"],
        request_id=request.state.request_id,
        ip=client_ip(request),
        metadata={"attempt_id": attempt_id, "score": score, "max_score": max_score, "passed": passed},
    )
    create_notification(
        conn,
        user.id,
        f"Assessment submitted: {row['assessment_title']}",
        f"Server-scored result: {score}/{max_score} ({percent}%) — {'passed' if passed else 'not yet passed'}. Passing score: {passing_score}%.",
        kind="success" if passed else "info",
        link=f"/app/results/{attempt_id}",
    )
    updated = conn.execute(
        """
        SELECT at.*, a.slug AS assessment_slug, a.title AS assessment_title, a.summary AS assessment_summary,
               a.description AS assessment_description, a.specialization_id AS assessment_specialization_id,
               a.difficulty, a.duration_minutes, a.passing_score, a.status AS assessment_status,
               sp.name AS specialization_name, sp.slug AS specialization_slug, sp.accent AS specialization_accent
        FROM assessment_attempts at JOIN assessments a ON a.id = at.assessment_id
        JOIN specializations sp ON sp.id = a.specialization_id WHERE at.id = ?
        """,
        (attempt_id,),
    ).fetchone()
    return _attempt_payload(conn, updated)

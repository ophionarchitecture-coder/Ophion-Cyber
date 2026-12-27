from __future__ import annotations

import json
from typing import Any

from ..utils import now_iso

PROFICIENT_THRESHOLD = 0.75


def _loads(value: str | None, fallback):
    if not value:
        return fallback
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, type(fallback)) else fallback
    except (ValueError, TypeError):
        return fallback


def latest_attempt_score(conn, user_id: str, assessment_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT id, score, max_score, passed, submitted_at FROM assessment_attempts
        WHERE user_id = ? AND assessment_id = ? AND status = 'submitted'
        ORDER BY submitted_at DESC LIMIT 1
        """,
        (user_id, assessment_id),
    ).fetchone()
    if not row:
        return None
    return {
        "attempt_id": row["id"],
        "score": row["score"],
        "max_score": row["max_score"],
        "percent": round((row["score"] / row["max_score"]) * 100) if row["max_score"] else 0,
        "passed": bool(row["passed"]),
        "submitted_at": row["submitted_at"],
    }


def compute_skills(conn, user_id: str) -> dict[str, Any]:
    """Derive a skills profile strictly from the user's own submitted work.

    - Knowledge-check status comes only from submitted, server-scored assessment attempts.
    - Practical evidence is reported separately as 'submitted, not yet evaluated'
      because the evaluation engine is not connected in this internal alpha.
    """
    skill_rows = conn.execute(
        """
        SELECT s.id, s.slug, s.name, s.description, s.specialization_id,
               sp.name AS specialization_name, sp.accent AS specialization_accent, sp.slug AS specialization_slug
        FROM skills s JOIN specializations sp ON sp.id = s.specialization_id
        ORDER BY sp.order_index ASC, s.id ASC
        """
    ).fetchall()

    stats: dict[str, dict[str, Any]] = {
        row["id"]: {
            "question_count": 0,
            "correct_questions": 0,
            "earned_points": 0,
            "max_points": 0,
            "assessments": set(),
        }
        for row in skill_rows
    }

    attempts = conn.execute(
        "SELECT id, assessment_id, results_json, submitted_at FROM assessment_attempts WHERE user_id = ? AND status = 'submitted'",
        (user_id,),
    ).fetchall()
    assessed_count = 0
    for attempt in attempts:
        result = _loads(attempt["results_json"], {})
        skills_result = result.get("skills", []) if isinstance(result, dict) else []
        if not isinstance(skills_result, list):
            continue
        assessed_count += 1
        for entry in skills_result:
            if not isinstance(entry, dict):
                continue
            skill_id = entry.get("skill_id")
            if skill_id not in stats:
                continue
            s = stats[skill_id]
            s["question_count"] += int(entry.get("question_count") or 0)
            s["correct_questions"] += int(entry.get("correct_questions") or 0)
            s["earned_points"] += int(entry.get("earned_points") or 0)
            s["max_points"] += int(entry.get("max_points") or 0)
            s["assessments"].add(attempt["assessment_id"])

    evidence_counts: dict[str, dict[str, Any]] = {}
    evidence_rows = conn.execute(
        """
        SELECT e.id, c.skills_json, e.status, e.submitted_at
        FROM evidence_submissions e JOIN challenges c ON c.id = e.challenge_id
        WHERE e.user_id = ?
        """,
        (user_id,),
    ).fetchall()
    for row in evidence_rows:
        for skill_id in _loads(row["skills_json"], []):
            if skill_id not in stats:
                continue
            bucket = evidence_counts.setdefault(skill_id, {"submitted": 0, "draft": 0, "last_submitted_at": None})
            if row["status"] == "submitted":
                bucket["submitted"] += 1
                if row["submitted_at"] and (bucket["last_submitted_at"] is None or row["submitted_at"] > bucket["last_submitted_at"]):
                    bucket["last_submitted_at"] = row["submitted_at"]
            else:
                bucket["draft"] += 1

    skills: list[dict[str, Any]] = []
    summary = {"proficient": 0, "developing": 0, "not_assessed": 0, "evidence_submitted": 0, "evidence_not_evaluated": 0}
    for row in skill_rows:
        s = stats[row["id"]]
        if s["question_count"] == 0:
            status = "not_assessed"
            percent = None
        else:
            ratio = s["earned_points"] / s["max_points"] if s["max_points"] else 0
            status = "proficient" if ratio >= PROFICIENT_THRESHOLD else "developing"
            percent = round(ratio * 100)
        summary[status] += 1
        ev = evidence_counts.get(row["id"], {"submitted": 0, "draft": 0, "last_submitted_at": None})
        summary["evidence_submitted"] += ev["submitted"]
        skills.append(
            {
                "id": row["id"],
                "slug": row["slug"],
                "name": row["name"],
                "description": row["description"],
                "specialization_id": row["specialization_id"],
                "specialization_name": row["specialization_name"],
                "specialization_slug": row["specialization_slug"],
                "specialization_accent": row["specialization_accent"],
                "status": status,
                "status_label": {"proficient": "Evidenced by knowledge check", "developing": "Developing", "not_assessed": "Not assessed yet"}[status],
                "knowledge_check": {
                    "status": status,
                    "percent": percent,
                    "earned_points": s["earned_points"],
                    "max_points": s["max_points"],
                    "correct_questions": s["correct_questions"],
                    "question_count": s["question_count"],
                    "assessments_count": len(s["assessments"]),
                    "source": "Submitted OPHION assessment attempts (server-scored)",
                },
                "practical_evidence": {
                    "submitted": ev["submitted"],
                    "drafts": ev["draft"],
                    "last_submitted_at": ev["last_submitted_at"],
                    "evaluation_status": "not_evaluated" if ev["submitted"] else "none",
                    "evaluation_label": "Submitted — evaluation engine not connected" if ev["submitted"] else None,
                },
            }
        )
    summary["evidence_not_evaluated"] = summary["evidence_submitted"]
    return {
        "skills": skills,
        "summary": summary,
        "attempts_considered": assessed_count,
        "generated_at": now_iso(),
        "disclaimer": "This profile reflects only your own submitted work in this internal alpha. Knowledge checks are server-scored; practical evidence cannot be evaluated until the OPHION evaluation engine and cyber range are connected.",
    }

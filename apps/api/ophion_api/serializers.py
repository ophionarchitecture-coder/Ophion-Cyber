from __future__ import annotations

import json
from typing import Any


def _json_list(value: str | None) -> list[Any]:
    if not value:
        return []
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, list) else []
    except (ValueError, TypeError):
        return []


def _json_obj(value: str | None) -> dict[str, Any]:
    if not value:
        return {}
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, dict) else {}
    except (ValueError, TypeError):
        return {}


def serialize_user(user) -> dict[str, Any]:
    return {
        "id": user["id"],
        "email": user["email"],
        "full_name": user["full_name"],
        "headline": user["headline"],
        "bio": user["bio"],
        "location": user["location"],
        "handle": user["handle"],
        "specialization_id": user["specialization_id"],
        "profile_visibility": user["profile_visibility"],
        "platform_role": user["platform_role"],
        "status": user["status"],
        "created_at": user["created_at"],
        "updated_at": user["updated_at"],
        "last_login_at": user["last_login_at"],
    }


def serialize_specialization(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "slug": row["slug"],
        "name": row["name"],
        "short_name": row["short_name"],
        "tagline": row["tagline"],
        "description": row["description"],
        "icon": row["icon"],
        "accent": row["accent"],
        "order_index": row["order_index"],
    }


def serialize_skill(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "specialization_id": row["specialization_id"],
        "slug": row["slug"],
        "name": row["name"],
        "description": row["description"],
    }


def serialize_career_path(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "specialization_id": row["specialization_id"],
        "specialization_slug": row["specialization_slug"] if "specialization_slug" in row.keys() else None,
        "specialization_name": row["specialization_name"] if "specialization_name" in row.keys() else None,
        "slug": row["slug"],
        "title": row["title"],
        "summary": row["summary"],
        "description": row["description"],
        "level": row["level"],
        "duration_weeks": row["duration_weeks"],
        "stages": _json_list(row["stages_json"]),
    }


def serialize_challenge(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "slug": row["slug"],
        "title": row["title"],
        "summary": row["summary"],
        "description": row["description"],
        "specialization_id": row["specialization_id"],
        "specialization_name": row["specialization_name"] if "specialization_name" in row.keys() else None,
        "specialization_slug": row["specialization_slug"] if "specialization_slug" in row.keys() else None,
        "difficulty": row["difficulty"],
        "estimated_minutes": row["estimated_minutes"],
        "lab_requirement": row["lab_requirement"],
        "objectives": _json_list(row["objectives_json"]),
        "evidence_requirements": _json_list(row["evidence_requirements_json"]),
        "skills": _json_list(row["skills_json"]),
        "status": row["status"],
        "created_by": row["created_by"],
        "published_by": row["published_by"],
        "published_at": row["published_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def serialize_lab_environment(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "slug": row["slug"],
        "name": row["name"],
        "description": row["description"],
        "target_class": row["target_class"],
        "specialization_id": row["specialization_id"],
        "specialization_name": row["specialization_name"] if "specialization_name" in row.keys() else None,
        "status": row["status"],
        "availability_note": row["availability_note"],
        "estimated_cpu": row["estimated_cpu"],
        "estimated_ram_mb": row["estimated_ram_mb"],
        "estimated_storage_gb": row["estimated_storage_gb"],
        "isolation_summary": row["isolation_summary"],
        "created_by": row["created_by"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def serialize_assessment(row, *, include_questions: bool = False) -> dict[str, Any]:
    result = {
        "id": row["id"],
        "slug": row["slug"],
        "title": row["title"],
        "summary": row["summary"],
        "description": row["description"],
        "specialization_id": row["specialization_id"],
        "specialization_name": row["specialization_name"] if "specialization_name" in row.keys() else None,
        "specialization_slug": row["specialization_slug"] if "specialization_slug" in row.keys() else None,
        "difficulty": row["difficulty"],
        "duration_minutes": row["duration_minutes"],
        "passing_score": row["passing_score"],
        "status": row["status"],
        "created_by": row["created_by"],
        "published_by": row["published_by"],
        "published_at": row["published_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
    if include_questions:
        result["questions"] = [
            {
                "id": q["id"],
                "order_index": q["order_index"],
                "prompt": q["prompt"],
                "options": _json_list(q["options_json"]),
                "points": q["points"],
                "skill_id": q["skill_id"],
                "correct_index": q["correct_index"],
                "explanation": q["explanation"],
            }
            for q in row.get("_questions", [])
        ]
    return result


def serialize_attempt(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "assessment_id": row["assessment_id"],
        "assessment_slug": row["assessment_slug"] if "assessment_slug" in row.keys() else None,
        "assessment_title": row["assessment_title"] if "assessment_title" in row.keys() else None,
        "user_id": row["user_id"],
        "status": row["status"],
        "answers": _json_obj(row["answers_json"]),
        "results": _json_obj(row["results_json"]),
        "score": row["score"],
        "max_score": row["max_score"],
        "passed": None if row["passed"] is None else bool(row["passed"]),
        "started_at": row["started_at"],
        "submitted_at": row["submitted_at"],
    }


def serialize_evidence(row, files: list | None = None) -> dict[str, Any]:
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "challenge_id": row["challenge_id"],
        "challenge_title": row["challenge_title"] if "challenge_title" in row.keys() else None,
        "challenge_slug": row["challenge_slug"] if "challenge_slug" in row.keys() else None,
        "assessment_attempt_id": row["assessment_attempt_id"],
        "title": row["title"],
        "summary": row["summary"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "submitted_at": row["submitted_at"],
        "files": files or [],
    }


def serialize_evidence_file(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "submission_id": row["submission_id"],
        "filename": row["filename"],
        "content_type": row["content_type"],
        "size_bytes": row["size_bytes"],
        "sha256": row["sha256"],
        "scan_status": row["scan_status"],
        "uploaded_at": row["uploaded_at"],
    }


def serialize_notification(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "title": row["title"],
        "body": row["body"],
        "kind": row["kind"],
        "link": row["link"],
        "read_at": row["read_at"],
        "created_at": row["created_at"],
    }

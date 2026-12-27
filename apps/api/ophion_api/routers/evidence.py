from __future__ import annotations

import hashlib
import re
import secrets
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Request, UploadFile

from ..audit import write_audit
from ..config import settings
from ..db import get_db
from ..deps import CurrentUser, get_current_user
from ..errors import ProblemError, field_error
from ..schemas import EvidenceCreateIn, EvidenceUpdateIn
from ..security import audit_denied, client_ip
from ..serializers import serialize_evidence_file
from ..services.notifications import create_notification
from ..utils import now_iso

router = APIRouter(prefix="/api/v1/evidence", tags=["evidence"])

MAX_FILES_PER_SUBMISSION = 5
ALLOWED_EXTENSIONS = {
    ".txt": {"text/plain", "application/octet-stream"},
    ".md": {"text/markdown", "text/plain", "text/x-markdown", "application/octet-stream"},
    ".log": {"text/plain", "text/x-log", "application/octet-stream"},
    ".csv": {"text/csv", "application/vnd.ms-excel", "text/plain", "application/octet-stream"},
    ".json": {"application/json", "text/json", "text/plain", "application/octet-stream"},
    ".pdf": {"application/pdf"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
}
EVALUATION_NOTE = (
    "Evidence is locked and stored for future evaluation. The OPHION evaluation engine and human assessor "
    "workflow are not connected in this internal alpha, so no score, verification, or review exists yet."
)
QUARANTINE_NOTE = (
    "Uploaded files stay quarantined. Malware scanning is not connected and files are never rendered, "
    "executed, or available for download in this alpha."
)
EVIDENCE_DISABLED_NOTE = (
    "Evidence uploads are disabled in this deployment until durable, secure storage is configured. "
    "Existing metadata may be visible, but no new files can be stored."
)


def _safe_filename(raw: str | None) -> str:
    base = Path(raw or "").name.strip()
    base = re.sub(r"[^A-Za-z0-9._ -]+", "_", base)
    base = re.sub(r"\s+", " ", base).strip(" .")
    if not base:
        return ""
    return base[:120]


def _evidence_detail(conn, row) -> dict[str, Any]:
    files = conn.execute(
        "SELECT * FROM evidence_files WHERE submission_id = ? ORDER BY uploaded_at ASC", (row["id"],)
    ).fetchall()
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "challenge_id": row["challenge_id"],
        "challenge_title": row["challenge_title"],
        "challenge_slug": row["challenge_slug"],
        "challenge_specialization": row["challenge_specialization"],
        "title": row["title"],
        "summary": row["summary"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "submitted_at": row["submitted_at"],
        "immutable": row["status"] == "submitted",
        "files": [serialize_evidence_file(f) for f in files],
        "file_policy": {
            "max_files": MAX_FILES_PER_SUBMISSION,
            "max_bytes_per_file": settings.max_upload_bytes,
            "allowed_extensions": sorted(ALLOWED_EXTENSIONS.keys()),
            "scan_status": "not_available",
            "download_available": False,
            "storage_enabled": bool(settings.evidence_storage_enabled),
            "storage_note": QUARANTINE_NOTE if settings.evidence_storage_enabled else EVIDENCE_DISABLED_NOTE,
        },
        "evaluation": {
            "status": "not_evaluated",
            "label": "Awaiting evaluation" if row["status"] == "submitted" else "Draft — not submitted",
            "detail": EVALUATION_NOTE,
        },
    }


def _load_owned_evidence(conn, evidence_id: str, user: CurrentUser, request: Request):
    row = conn.execute(
        """
        SELECT e.*, c.title AS challenge_title, c.slug AS challenge_slug,
               sp.name AS challenge_specialization
        FROM evidence_submissions e
        LEFT JOIN challenges c ON c.id = e.challenge_id
        LEFT JOIN specializations sp ON sp.id = c.specialization_id
        WHERE e.id = ?
        """,
        (evidence_id,),
    ).fetchone()
    if not row:
        raise ProblemError(404, "Evidence not found", "No evidence submission matches that id.", code="not_found")
    if row["user_id"] != user.id:
        audit_denied(
            "evidence.access_denied",
            request,
            actor_id=user.id,
            actor_email=user.email,
            target_type="evidence_submission",
            target_id=evidence_id,
            metadata={"reason": "not_owner"},
        )
        raise ProblemError(404, "Evidence not found", "No evidence submission matches that id.", code="not_found")
    return row


def _validate_challenge(conn, challenge_id: str | None) -> str | None:
    if challenge_id is None or challenge_id == "":
        return None
    row = conn.execute("SELECT id FROM challenges WHERE id = ? AND status = 'published'", (challenge_id,)).fetchone()
    if not row:
        raise ProblemError(
            422,
            "Validation failed",
            "The selected challenge is not available for evidence.",
            code="validation_error",
            errors=[field_error("challenge_id", "Unknown or unpublished challenge.", "invalid_choice")],
        )
    return challenge_id


def _require_draft(row) -> None:
    if row["status"] != "draft":
        raise ProblemError(
            409,
            "Evidence is locked",
            "Submitted evidence is immutable in this internal alpha. Create a new submission to add more evidence.",
            code="evidence_locked",
        )


def _storage_path(storage_key: str) -> Path:
    root = settings.evidence_dir.resolve()
    target = (root / storage_key).resolve()
    if root not in target.parents and target != root:
        raise ProblemError(400, "Invalid upload", "The upload path is not allowed.", code="invalid_upload")
    return target


@router.get("")
def list_evidence(status: str | None = None, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    if status and status not in {"draft", "submitted"}:
        raise ProblemError(422, "Validation failed", "Unknown status filter.", code="validation_error", errors=[field_error("status", "Use draft or submitted.", "invalid")])
    clauses = ["e.user_id = ?"]
    params: list[Any] = [user.id]
    if status:
        clauses.append("e.status = ?")
        params.append(status)
    rows = conn.execute(
        f"""
        SELECT e.*, c.title AS challenge_title, c.slug AS challenge_slug, sp.name AS challenge_specialization
        FROM evidence_submissions e
        LEFT JOIN challenges c ON c.id = e.challenge_id
        LEFT JOIN specializations sp ON sp.id = c.specialization_id
        WHERE {' AND '.join(clauses)} ORDER BY e.updated_at DESC
        """,
        params,
    ).fetchall()
    items = []
    for row in rows:
        detail = _evidence_detail(conn, row)
        items.append(detail)
    return {"items": items, "total": len(items)}


@router.post("", status_code=201)
def create_evidence(payload: EvidenceCreateIn, request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    challenge_id = _validate_challenge(conn, payload.challenge_id)
    evidence_id = secrets.token_hex(12)
    now = now_iso()
    conn.execute(
        """
        INSERT INTO evidence_submissions (id, user_id, challenge_id, title, summary, status, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, 'draft', ?, ?)
        """,
        (evidence_id, user.id, challenge_id, payload.title.strip(), payload.summary.strip(), now, now),
    )
    write_audit(
        conn,
        "evidence.draft_created",
        actor_id=user.id,
        actor_email=user.email,
        target_type="evidence_submission",
        target_id=evidence_id,
        request_id=request.state.request_id,
        ip=client_ip(request),
        metadata={"challenge_id": challenge_id or ""},
    )
    row = conn.execute(
        """
        SELECT e.*, c.title AS challenge_title, c.slug AS challenge_slug, sp.name AS challenge_specialization
        FROM evidence_submissions e LEFT JOIN challenges c ON c.id = e.challenge_id
        LEFT JOIN specializations sp ON sp.id = c.specialization_id WHERE e.id = ?
        """,
        (evidence_id,),
    ).fetchone()
    return _evidence_detail(conn, row)


@router.get("/{evidence_id}")
def get_evidence(evidence_id: str, request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    row = _load_owned_evidence(conn, evidence_id, user, request)
    return _evidence_detail(conn, row)


@router.patch("/{evidence_id}")
def update_evidence(evidence_id: str, payload: EvidenceUpdateIn, request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    row = _load_owned_evidence(conn, evidence_id, user, request)
    _require_draft(row)
    data = payload.model_dump(exclude_unset=True)
    updates: dict[str, Any] = {}
    if "title" in data and data["title"] is not None:
        updates["title"] = data["title"].strip()
    if "summary" in data and data["summary"] is not None:
        updates["summary"] = data["summary"].strip()
    if "challenge_id" in data:
        updates["challenge_id"] = _validate_challenge(conn, data["challenge_id"])
    if updates:
        set_sql = ", ".join(f"{key} = ?" for key in updates)
        conn.execute(
            f"UPDATE evidence_submissions SET {set_sql}, updated_at = ? WHERE id = ? AND status = 'draft'",
            (*updates.values(), now_iso(), evidence_id),
        )
        write_audit(
            conn,
            "evidence.updated",
            actor_id=user.id,
            actor_email=user.email,
            target_type="evidence_submission",
            target_id=evidence_id,
            request_id=request.state.request_id,
            ip=client_ip(request),
            metadata={"fields": sorted(updates.keys())},
        )
    return get_evidence(evidence_id, request, user, conn)


@router.delete("/{evidence_id}")
def delete_evidence(evidence_id: str, request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    row = _load_owned_evidence(conn, evidence_id, user, request)
    _require_draft(row)
    files = conn.execute("SELECT storage_key FROM evidence_files WHERE submission_id = ?", (evidence_id,)).fetchall()
    conn.execute("DELETE FROM evidence_submissions WHERE id = ?", (evidence_id,))
    for f in files:
        try:
            _storage_path(f["storage_key"]).unlink(missing_ok=True)
        except OSError:
            pass
    write_audit(
        conn,
        "evidence.draft_deleted",
        actor_id=user.id,
        actor_email=user.email,
        target_type="evidence_submission",
        target_id=evidence_id,
        request_id=request.state.request_id,
        ip=client_ip(request),
    )
    return {"ok": True, "deleted_id": evidence_id}


@router.post("/{evidence_id}/files", status_code=201)
async def upload_evidence_file(
    evidence_id: str,
    request: Request,
    file: UploadFile = File(...),
    user: CurrentUser = Depends(get_current_user),
    conn=Depends(get_db),
) -> dict:
    if not settings.evidence_storage_enabled:
        raise ProblemError(
            503,
            "Evidence storage unavailable",
            "Evidence uploads are disabled in this deployment until durable, secure storage is configured. No file was stored.",
            code="evidence_storage_unavailable",
        )
    row = _load_owned_evidence(conn, evidence_id, user, request)
    _require_draft(row)
    count = conn.execute("SELECT COUNT(*) AS c FROM evidence_files WHERE submission_id = ?", (evidence_id,)).fetchone()["c"]
    if count >= MAX_FILES_PER_SUBMISSION:
        raise ProblemError(409, "File limit reached", f"A submission can hold at most {MAX_FILES_PER_SUBMISSION} files in this alpha.", code="file_limit")

    filename = _safe_filename(file.filename)
    if not filename:
        raise ProblemError(422, "Validation failed", "The upload needs a file name.", code="validation_error", errors=[field_error("file", "Missing or invalid file name.", "invalid")])
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ProblemError(
            415,
            "Unsupported file type",
            "Allowed evidence file types: " + ", ".join(sorted(ALLOWED_EXTENSIONS)),
            code="unsupported_media_type",
        )
    declared_type = (file.content_type or "application/octet-stream").split(";")[0].strip().lower()
    if declared_type not in ALLOWED_EXTENSIONS[ext]:
        raise ProblemError(
            415,
            "Unsupported file type",
            f"The declared content type '{declared_type}' does not match the allowed types for {ext} files.",
            code="unsupported_media_type",
        )

    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) == 0:
        raise ProblemError(422, "Validation failed", "The file is empty.", code="validation_error", errors=[field_error("file", "Empty files are not accepted.", "empty")])
    if len(data) > settings.max_upload_bytes:
        raise ProblemError(
            413,
            "File too large",
            f"Files are limited to {settings.max_upload_bytes // (1024 * 1024)} MB in this internal alpha.",
            code="file_too_large",
        )

    sha256 = hashlib.sha256(data).hexdigest()
    file_id = secrets.token_hex(12)
    storage_key = f"{evidence_id}/{secrets.token_hex(12)}{ext}"
    target = _storage_path(storage_key)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    except OSError as exc:
        raise ProblemError(503, "Storage unavailable", "The evidence store is not writable right now. Nothing was saved.", code="storage_unavailable") from exc

    now = now_iso()
    try:
        conn.execute(
            """
            INSERT INTO evidence_files (id, submission_id, filename, content_type, size_bytes, sha256, storage_key, scan_status, uploaded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'quarantined_unscanned', ?)
            """,
            (file_id, evidence_id, filename, declared_type, len(data), sha256, storage_key, now),
        )
        conn.execute("UPDATE evidence_submissions SET updated_at = ? WHERE id = ?", (now, evidence_id))
        write_audit(
            conn,
            "evidence.file_uploaded",
            actor_id=user.id,
            actor_email=user.email,
            target_type="evidence_submission",
            target_id=evidence_id,
            request_id=request.state.request_id,
            ip=client_ip(request),
            metadata={"file_id": file_id, "filename": filename, "size_bytes": len(data), "sha256": sha256, "scan_status": "quarantined_unscanned"},
        )
    except Exception:
        target.unlink(missing_ok=True)
        raise
    file_row = conn.execute("SELECT * FROM evidence_files WHERE id = ?", (file_id,)).fetchone()
    result = serialize_evidence_file(file_row)
    result["note"] = QUARANTINE_NOTE
    return result


@router.delete("/{evidence_id}/files/{file_id}")
def delete_evidence_file(evidence_id: str, file_id: str, request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    row = _load_owned_evidence(conn, evidence_id, user, request)
    _require_draft(row)
    existing = conn.execute("SELECT * FROM evidence_files WHERE id = ? AND submission_id = ?", (file_id, evidence_id)).fetchone()
    if not existing:
        raise ProblemError(404, "File not found", "No uploaded file matches that id for this submission.", code="not_found")
    conn.execute("DELETE FROM evidence_files WHERE id = ?", (file_id,))
    conn.execute("UPDATE evidence_submissions SET updated_at = ? WHERE id = ?", (now_iso(), evidence_id))
    try:
        _storage_path(existing["storage_key"]).unlink(missing_ok=True)
    except OSError:
        pass
    write_audit(
        conn,
        "evidence.file_removed",
        actor_id=user.id,
        actor_email=user.email,
        target_type="evidence_submission",
        target_id=evidence_id,
        request_id=request.state.request_id,
        ip=client_ip(request),
        metadata={"file_id": file_id},
    )
    return {"ok": True, "deleted_file_id": file_id}


@router.post("/{evidence_id}/submit")
def submit_evidence(evidence_id: str, request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    row = _load_owned_evidence(conn, evidence_id, user, request)
    _require_draft(row)
    if len((row["summary"] or "").strip()) < 20:
        raise ProblemError(422, "Validation failed", "Add a narrative of at least 20 characters before submitting.", code="validation_error", errors=[field_error("summary", "Narrative is too short.", "too_short")])
    now = now_iso()
    cur = conn.execute(
        "UPDATE evidence_submissions SET status = 'submitted', submitted_at = ?, updated_at = ? WHERE id = ? AND status = 'draft'",
        (now, now, evidence_id),
    )
    if cur.rowcount != 1:
        raise ProblemError(409, "Evidence is locked", "This submission was already locked.", code="evidence_locked")
    file_count = conn.execute("SELECT COUNT(*) AS c FROM evidence_files WHERE submission_id = ?", (evidence_id,)).fetchone()["c"]
    write_audit(
        conn,
        "evidence.submitted",
        actor_id=user.id,
        actor_email=user.email,
        target_type="evidence_submission",
        target_id=evidence_id,
        request_id=request.state.request_id,
        ip=client_ip(request),
        metadata={"challenge_id": row["challenge_id"] or "", "file_count": file_count, "evaluation": "not_connected"},
    )
    create_notification(
        conn,
        user.id,
        f"Evidence locked: {row['title']}",
        f"Your evidence ({file_count} file{'s' if file_count != 1 else ''}) is locked and awaiting evaluation. The evaluation engine is not connected in this alpha, so no score or verification exists yet.",
        kind="info",
        link=f"/app/evidence/{evidence_id}",
    )
    return get_evidence(evidence_id, request, user, conn)

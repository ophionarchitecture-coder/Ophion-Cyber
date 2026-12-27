from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ..config import settings
from ..db import get_db
from ..deps import get_current_user, get_current_user_optional, require_roles
from ..errors import ProblemError
from ..security import audit_denied
from ..services.labs import app_row_to_catalog, ensure_app, get_runner_status, instance_row, start_instance
from ..utils import now_iso
import secrets

router = APIRouter(prefix="/api/v1", tags=["training-labs"])


@router.get("/training/catalog")
def training_catalog(conn=Depends(get_db), user=Depends(get_current_user_optional)) -> dict:
    rows = conn.execute(
        "SELECT * FROM upstream_applications WHERE status != 'retired' ORDER BY CASE difficulty WHEN 'beginner' THEN 1 WHEN 'beginner-to-intermediate' THEN 2 WHEN 'beginner-to-advanced' THEN 3 WHEN 'intermediate' THEN 4 WHEN 'advanced' THEN 5 ELSE 9 END, name"
    ).fetchall()
    runner = get_runner_status()
    items = []
    for row in rows:
        item = app_row_to_catalog(row)
        item["launch_available"] = bool(row["launch_enabled"]) and runner.safe_to_launch
        item["launch_status"] = "available" if item["launch_available"] else "unavailable"
        item["launch_reason"] = None if item["launch_available"] else (item["availability_note"] or runner.reason)
        items.append(item)
    return {
        "items": items,
        "total": len(items),
        "runner": {
            "configured": runner.configured,
            "runner": runner.runner,
            "safe_to_launch": runner.safe_to_launch,
            "reason": runner.reason,
        },
        "trust_boundary": {
            "public_site": "OPHION web app and API",
            "lab_execution": "Separate isolated lab environment (not the public app network)",
            "public_exposure": "Vulnerable applications are never exposed directly to the public internet.",
        },
    }


@router.get("/training/catalog/{slug}")
def training_catalog_item(slug: str, conn=Depends(get_db), user=Depends(get_current_user_optional)) -> dict:
    row = conn.execute("SELECT * FROM upstream_applications WHERE slug = ? AND status != 'retired'", (slug,)).fetchone()
    if not row:
        raise ProblemError(404, "Training application not found", "No training application matches this slug.", code="not_found")
    runner = get_runner_status()
    item = app_row_to_catalog(row)
    item["launch_available"] = bool(row["launch_enabled"]) and runner.safe_to_launch
    item["launch_status"] = "available" if item["launch_available"] else "unavailable"
    item["launch_reason"] = None if item["launch_available"] else (item["availability_note"] or runner.reason)
    item["runner"] = {"configured": runner.configured, "runner": runner.runner, "safe_to_launch": runner.safe_to_launch, "reason": runner.reason}
    # show user's own instances for this app
    my_instances = []
    if user:
        rows = conn.execute(
            "SELECT * FROM lab_instances WHERE app_id = ? AND user_id = ? ORDER BY requested_at DESC LIMIT 10",
            (row["id"], user.id),
        ).fetchall()
        my_instances = [instance_row(r) for r in rows]
    item["my_instances"] = my_instances
    return item


@router.post("/training/catalog/{slug}/start")
def start_training_lab(slug: str, request: Request, conn=Depends(get_db), user=Depends(get_current_user)):
    row = conn.execute("SELECT * FROM upstream_applications WHERE slug = ? AND status != 'retired'", (slug,)).fetchone()
    if not row:
        raise ProblemError(404, "Training application not found", "No training application matches this slug.", code="not_found")
    result = start_instance(conn, app_row=row, user=user, request=request)
    conn.commit()
    # Return 503 when unavailable so UI cannot mistake it for a running lab.
    if not result["launch"]["started"]:
        body = {
            "type": "about:blank",
            "title": "Lab unavailable",
            "status": 503,
            "detail": result["launch"]["reason"],
            "code": "lab_unavailable",
            "instance_path": str(request.url.path),
            "request_id": getattr(request.state, "request_id", ""),
            "lab_instance": result["instance"],
            "launch": result["launch"],
        }
        return JSONResponse(status_code=503, content=body, media_type="application/problem+json")
    return result


@router.get("/training/instances")
def my_lab_instances(conn=Depends(get_db), user=Depends(get_current_user)) -> dict:
    rows = conn.execute(
        """
        SELECT li.*, ua.name AS app_name, ua.slug AS app_slug
        FROM lab_instances li JOIN upstream_applications ua ON ua.id = li.app_id
        WHERE li.user_id = ? ORDER BY li.requested_at DESC LIMIT 50
        """,
        (user.id,),
    ).fetchall()
    items = []
    for row in rows:
        item = instance_row(row)
        item["app_name"] = row["app_name"]
        item["app_slug"] = row["app_slug"]
        items.append(item)
    return {"items": items, "total": len(items)}


@router.post("/training/instances/{instance_id}/stop")
def stop_training_lab(instance_id: str, request: Request, conn=Depends(get_db), user=Depends(get_current_user)) -> dict:
    row = conn.execute("SELECT * FROM lab_instances WHERE id = ?", (instance_id,)).fetchone()
    if not row or row["user_id"] != user.id:
        audit_denied(
            "lab.stop_denied",
            request,
            actor_id=user.id,
            actor_email=user.email,
            target_type="lab_instance",
            target_id=instance_id,
            metadata={"reason": "not_found_or_not_owner"},
        )
        raise ProblemError(404, "Lab instance not found", "No lab instance was found for your account.", code="not_found")
    if row["status"] in {"stopped", "expired", "failed", "unavailable"}:
        return {"instance": instance_row(row), "message": "Instance is already not running."}
    # No real runner -> cannot have a running instance; mark stopped only if it was somehow active.
    now = now_iso()
    conn.execute("UPDATE lab_instances SET status='stopped', stopped_at=?, status_reason='Stopped by user / no active runner.' WHERE id=?", (now, instance_id))
    conn.execute(
        "INSERT INTO lab_instance_events (id, instance_id, actor_user_id, event_type, outcome, detail, created_at, metadata_json) VALUES (?, ?, ?, 'stop_requested', 'ok', 'Stop recorded.', ?, '{}')",
        (f"lie_{__import__('secrets').token_hex(12)}", instance_id, user.id, now),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM lab_instances WHERE id = ?", (instance_id,)).fetchone()
    return {"instance": instance_row(row), "message": "Instance stop recorded."}


@router.get("/admin/training/apps")
def admin_training_apps(conn=Depends(get_db), user=Depends(require_roles("security_admin", "lab_operator"))) -> dict:
    rows = conn.execute("SELECT * FROM upstream_applications ORDER BY name").fetchall()
    return {"items": [app_row_to_catalog(r) for r in rows], "total": len(rows), "runner": get_runner_status().__dict__}


@router.get("/admin/training/instances")
def admin_training_instances(conn=Depends(get_db), user=Depends(require_roles("security_admin", "lab_operator", "auditor"))) -> dict:
    rows = conn.execute(
        """
        SELECT li.*, ua.name AS app_name, ua.slug AS app_slug, u.email AS user_email, u.full_name AS user_name
        FROM lab_instances li
        JOIN upstream_applications ua ON ua.id = li.app_id
        JOIN users u ON u.id = li.user_id
        ORDER BY li.requested_at DESC LIMIT 200
        """
    ).fetchall()
    items = []
    for row in rows:
        item = instance_row(row)
        item["app_name"] = row["app_name"]
        item["app_slug"] = row["app_slug"]
        item["user_email"] = row["user_email"]
        item["user_name"] = row["user_name"]
        items.append(item)
    return {"items": items, "total": len(items)}

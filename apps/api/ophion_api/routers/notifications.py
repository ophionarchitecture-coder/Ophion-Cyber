from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ..db import get_db
from ..deps import CurrentUser, get_current_user
from ..errors import ProblemError
from ..utils import now_iso

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    limit: int = Query(default=50, ge=1, le=100),
    unread_only: bool = False,
    user: CurrentUser = Depends(get_current_user),
    conn=Depends(get_db),
) -> dict:
    clauses = ["user_id = ?"]
    if unread_only:
        clauses.append("read_at IS NULL")
    rows = conn.execute(
        f"SELECT id, title, body, kind, link, read_at, created_at FROM notifications WHERE {' AND '.join(clauses)} ORDER BY created_at DESC LIMIT ?",
        (user.id, limit),
    ).fetchall()
    unread = conn.execute(
        "SELECT COUNT(*) AS c FROM notifications WHERE user_id = ? AND read_at IS NULL", (user.id,)
    ).fetchone()["c"]
    return {"items": [dict(r) for r in rows], "total": len(rows), "unread_count": unread}


@router.post("/read-all")
def mark_all_read(user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    cur = conn.execute(
        "UPDATE notifications SET read_at = ? WHERE user_id = ? AND read_at IS NULL", (now_iso(), user.id)
    )
    return {"ok": True, "updated": cur.rowcount, "unread_count": 0}


@router.post("/{notification_id}/read")
def mark_read(notification_id: str, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    row = conn.execute(
        "SELECT id, read_at FROM notifications WHERE id = ? AND user_id = ?", (notification_id, user.id)
    ).fetchone()
    if not row:
        raise ProblemError(404, "Notification not found", "No notification matches that id.", code="not_found")
    if not row["read_at"]:
        conn.execute("UPDATE notifications SET read_at = ? WHERE id = ? AND user_id = ?", (now_iso(), notification_id, user.id))
    unread = conn.execute(
        "SELECT COUNT(*) AS c FROM notifications WHERE user_id = ? AND read_at IS NULL", (user.id,)
    ).fetchone()["c"]
    return {"ok": True, "id": notification_id, "unread_count": unread}

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from ..db import get_db
from ..deps import CurrentUser, get_current_user
from ..schemas import AIChatIn
from ..security import client_ip
from ..services.ai import ai_status, chat

router = APIRouter(prefix="/api/v1/ai", tags=["intelligence"])


@router.get("/status")
def intelligence_status(_: CurrentUser = Depends(get_current_user)) -> dict:
    return ai_status()


@router.get("/history")
def intelligence_history(
    limit: int = Query(default=50, ge=1, le=100),
    user: CurrentUser = Depends(get_current_user),
    conn=Depends(get_db),
) -> dict:
    rows = conn.execute(
        "SELECT id, provider, model, prompt, response, created_at FROM ai_interactions WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
        (user.id, limit),
    ).fetchall()
    return {
        "items": [dict(r) for r in rows],
        "total": len(rows),
        "disclaimer": "Advisory only. Not evidence, not verified, and never used in scoring.",
    }


@router.post("/chat")
def intelligence_chat(payload: AIChatIn, request: Request, user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    row = conn.execute(
        "SELECT id, email, full_name, platform_role, specialization_id FROM users WHERE id = ?", (user.id,)
    ).fetchone()
    if not row:
        raise ProblemError(401, "Authentication required", "Sign in to continue.", code="unauthenticated")
    return chat(conn, {key: row[key] for key in row.keys()}, payload.message, request_id=request.state.request_id, ip=client_ip(request))

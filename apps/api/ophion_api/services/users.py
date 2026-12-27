from __future__ import annotations

import json
from typing import Any

from ..serializers import serialize_user

CONTENT_WRITE_ROLES = {"content_author", "content_approver", "security_admin"}
CONTENT_PUBLISH_ROLES = {"content_approver", "security_admin"}
ADMIN_READ_ROLES = {"security_admin", "auditor"}
LABS_READ_ROLES = {"security_admin", "lab_operator", "auditor"}
ADMIN_PANEL_ROLES = {"security_admin", "auditor", "content_author", "content_approver", "lab_operator"}


def permissions_for(role: str) -> dict[str, bool]:
    return {
        "admin_panel": role in ADMIN_PANEL_ROLES,
        "admin_write": role == "security_admin",
        "admin_read": role in ADMIN_READ_ROLES,
        "audit_read": role in ADMIN_READ_ROLES,
        "users_read": role in ADMIN_READ_ROLES,
        "users_write": role == "security_admin",
        "team_read": role in ADMIN_READ_ROLES,
        "content_read": role in CONTENT_WRITE_ROLES or role in ADMIN_READ_ROLES,
        "content_write": role in CONTENT_WRITE_ROLES,
        "content_publish": role in CONTENT_PUBLISH_ROLES,
        "labs_read": role in LABS_READ_ROLES,
        "labs_write": role == "security_admin",
    }


def user_payload(conn, user_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        return None
    teams = conn.execute(
        """
        SELECT tm.team_id, t.name AS team_name, t.slug AS team_slug, tm.team_role, tm.joined_at
        FROM team_members tm JOIN teams t ON t.id = tm.team_id
        WHERE tm.user_id = ? ORDER BY tm.joined_at ASC
        """,
        (user_id,),
    ).fetchall()
    unread = conn.execute(
        "SELECT COUNT(*) AS count FROM notifications WHERE user_id = ? AND read_at IS NULL",
        (user_id,),
    ).fetchone()["count"]
    data = serialize_user(row)
    data["teams"] = [
        {
            "team_id": t["team_id"],
            "team_name": t["team_name"],
            "team_slug": t["team_slug"],
            "team_role": t["team_role"],
            "joined_at": t["joined_at"],
        }
        for t in teams
    ]
    data["unread_notifications"] = unread
    data["permissions"] = permissions_for(row["platform_role"])
    return data


def json_list(value: str | None) -> list[Any]:
    if not value:
        return []
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, list) else []
    except (ValueError, TypeError):
        return []

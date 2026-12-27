from __future__ import annotations

from fastapi import APIRouter, Depends

from ..db import get_db
from ..deps import CurrentUser, get_current_user

router = APIRouter(prefix="/api/v1/team", tags=["team"])


@router.get("")
def my_team_directory(user: CurrentUser = Depends(get_current_user), conn=Depends(get_db)) -> dict:
    teams = conn.execute(
        "SELECT t.*, tm.team_role FROM team_members tm JOIN teams t ON t.id = tm.team_id WHERE tm.user_id = ? ORDER BY t.name",
        (user.id,),
    ).fetchall()
    items = []
    for team in teams:
        members = conn.execute(
            """
            SELECT u.id, u.full_name, u.platform_role, u.status, u.headline, u.bio, u.location, u.profile_visibility,
                   u.specialization_id, sp.name AS specialization_name, sp.accent AS specialization_accent, sp.icon AS specialization_icon,
                   tm.team_role, tm.joined_at
            FROM team_members tm
            JOIN users u ON u.id = tm.user_id
            LEFT JOIN specializations sp ON sp.id = u.specialization_id
            WHERE tm.team_id = ? ORDER BY u.full_name COLLATE NOCASE ASC
            """,
            (team["id"],),
        ).fetchall()
        member_items = []
        for m in members:
            show_profile = m["profile_visibility"] == "team" or m["id"] == user.id or m["status"] != "active"
            member_items.append(
                {
                    "id": m["id"],
                    "full_name": m["full_name"],
                    "platform_role": m["platform_role"],
                    "team_role": m["team_role"],
                    "joined_at": m["joined_at"],
                    "is_self": m["id"] == user.id,
                    "specialization_id": m["specialization_id"],
                    "specialization_name": m["specialization_name"],
                    "specialization_accent": m["specialization_accent"],
                    "specialization_icon": m["specialization_icon"],
                    "profile_shared_with_team": m["profile_visibility"] == "team",
                    "headline": m["headline"] if show_profile and m["profile_visibility"] == "team" else "",
                    "bio": m["bio"] if show_profile and m["profile_visibility"] == "team" else "",
                    "location": m["location"] if show_profile and m["profile_visibility"] == "team" else "",
                    "inactive": m["status"] != "active",
                }
            )
        items.append(
            {
                "id": team["id"],
                "name": team["name"],
                "slug": team["slug"],
                "description": team["description"],
                "my_team_role": team["team_role"],
                "member_count": len(member_items),
                "members": member_items,
            }
        )
    return {
        "teams": items,
        "note": "Team members can see each other's name, role, and specialization. Headline, bio, and location are only shared when a member sets profile visibility to Team.",
    }

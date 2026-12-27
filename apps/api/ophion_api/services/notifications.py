from __future__ import annotations

import secrets

from ..utils import now_iso


def create_notification(conn, user_id: str, title: str, body: str, *, kind: str = "info", link: str = "") -> str:
    notification_id = secrets.token_hex(16)
    conn.execute(
        "INSERT INTO notifications (id, user_id, title, body, kind, link, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (notification_id, user_id, title, body, kind, link, now_iso()),
    )
    return notification_id

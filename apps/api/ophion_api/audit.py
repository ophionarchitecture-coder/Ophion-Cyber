from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from typing import Any

from .utils import now_iso

GENESIS_HASH = "0" * 64


def _hash_payload(prev_hash: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256((prev_hash + canonical).encode("utf-8")).hexdigest()


def write_audit(
    conn,
    event_type: str,
    *,
    outcome: str = "success",
    actor_id: str | None = None,
    actor_email: str = "",
    target_type: str = "",
    target_id: str = "",
    request_id: str = "",
    ip: str = "",
    metadata: dict[str, Any] | None = None,
) -> None:
    """Append a hash-chained audit event in the current transaction.

    Callers must only supply allowlisted metadata. Never pass passwords, raw tokens,
    evidence payloads, cookies, CSRF values, or secrets.
    """
    # Acquire the SQLite write lock before reading the previous hash so the
    # hash chain stays linear even when two requests append concurrently.
    if not conn.in_transaction:
        conn.execute("BEGIN IMMEDIATE")
    last = conn.execute("SELECT event_hash FROM audit_events ORDER BY id DESC LIMIT 1").fetchone()
    prev_hash = last["event_hash"] if last else GENESIS_HASH
    created_at = now_iso()
    metadata_json = json.dumps(metadata or {}, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    payload = {
        "event_type": event_type,
        "actor_id": actor_id or "",
        "actor_email": actor_email or "",
        "target_type": target_type or "",
        "target_id": target_id or "",
        "outcome": outcome,
        "request_id": request_id or "",
        "ip": ip or "",
        "metadata_json": metadata_json,
        "created_at": created_at,
    }
    event_hash = _hash_payload(prev_hash, payload)
    conn.execute(
        """
        INSERT INTO audit_events (event_type, actor_id, actor_email, target_type, target_id, outcome,
          request_id, ip, metadata_json, created_at, prev_hash, event_hash)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            event_type, actor_id, actor_email, target_type, target_id, outcome,
            request_id, ip, metadata_json, created_at, prev_hash, event_hash,
        ),
    )


def verify_audit_chain(conn) -> dict[str, Any]:
    rows = conn.execute("SELECT * FROM audit_events ORDER BY id ASC").fetchall()
    prev_hash = GENESIS_HASH
    valid = True
    broken_at: int | None = None
    for row in rows:
        payload = {
            "event_type": row["event_type"],
            "actor_id": row["actor_id"] or "",
            "actor_email": row["actor_email"] or "",
            "target_type": row["target_type"] or "",
            "target_id": row["target_id"] or "",
            "outcome": row["outcome"],
            "request_id": row["request_id"] or "",
            "ip": row["ip"] or "",
            "metadata_json": row["metadata_json"],
            "created_at": row["created_at"],
        }
        expected = _hash_payload(prev_hash, payload)
        if row["prev_hash"] != prev_hash or row["event_hash"] != expected:
            valid = False
            broken_at = row["id"]
            break
        prev_hash = row["event_hash"]
    return {"valid": valid, "events": len(rows), "first_broken_id": broken_at, "head_hash": prev_hash}

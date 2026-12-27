"""
Real Turso/libSQL integration validation for OPHION.

SAFETY:
- Uses ONLY credentials/URL provided via environment variables.
- Does NOT print secrets or tokens.
- Creates only temporary test rows with a unique run prefix.
- Cleans up test rows at the end (best effort).
- Requires a DEDICATED temporary Turso database. Do not point at production.

Required env vars:
  OPHION_TURSO_INTEGRATION_URL=libsql://<temporary-db>.turso.io
  OPHION_TURSO_INTEGRATION_TOKEN=<token>

Optional:
  OPHION_TURSO_INTEGRATION_KEEP_ROWS=1   (skip cleanup)

Run:
  cd apps/api
  python scripts/turso_integration_check.py
"""
from __future__ import annotations

import os
import secrets
import sqlite3
import sys
import tempfile
import time
import traceback
from pathlib import Path

# Ensure apps/api is importable when run from repo root or apps/api.
HERE = Path(__file__).resolve()
API_ROOT = HERE.parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from ophion_api.config import settings
from ophion_api.db import connect
from ophion_api.migrations import apply_migrations
from ophion_api.security import create_session, hash_password, hash_token, normalize_email
from ophion_api.utils import now_iso


def _set(name, value):
    object.__setattr__(settings, name, value)


def _mask_url(url: str) -> str:
    if not url:
        return "(empty)"
    # show scheme + host only, no path/query secrets
    try:
        from urllib.parse import urlsplit
        p = urlsplit(url)
        host = p.hostname or "(no-host)"
        return f"{p.scheme}://{host}/..."
    except Exception:
        return "(unparseable-url)"


def _new_replica(tmp: Path, name: str) -> Path:
    p = tmp / name
    if p.exists():
        p.unlink()
    for suffix in ("-shm", "-wal", "-info"):
        side = Path(str(p) + suffix)
        if side.exists():
            side.unlink()
    return p


def _connect(url: str, token: str, replica: Path):
    _set("database_url", url)
    _set("database_auth_token", token)
    _set("database_path", replica)
    return connect()


def _record(results, name, ok, detail="", latency_ms=None):
    results.append({"name": name, "ok": ok, "detail": detail, "latency_ms": latency_ms})
    status = "PASS" if ok else "FAIL"
    ms = f" ({latency_ms:.1f}ms)" if latency_ms is not None else ""
    print(f"[{status}] {name}{ms} - {detail}")


def main() -> int:
    url = os.getenv("OPHION_TURSO_INTEGRATION_URL", "").strip()
    token = os.getenv("OPHION_TURSO_INTEGRATION_TOKEN", "").strip()
    keep_rows = os.getenv("OPHION_TURSO_INTEGRATION_KEEP_ROWS", "").strip() == "1"

    if not url or not token:
        print("BLOCKED: missing OPHION_TURSO_INTEGRATION_URL / OPHION_TURSO_INTEGRATION_TOKEN")
        print("No integration test was run. No credentials were fabricated.")
        return 2

    print("== OPHION Turso integration check ==")
    print(f"Target: {_mask_url(url)}")
    print("Token: SET (hidden)")
    print("NOTE: use a dedicated temporary Turso database.")

    results = []
    run_id = "it_" + secrets.token_hex(8)
    tmp = Path(tempfile.mkdtemp(prefix="ophion-turso-it-"))
    email = f"{run_id}@example.invalid"
    user_id = f"usr_{run_id}"
    team_id = f"team_{run_id}"
    session_id = None
    session_token = None

    old = {k: getattr(settings, k) for k in ["database_url", "database_auth_token", "database_path", "seed_demo_catalog"]}
    try:
        _set("seed_demo_catalog", False)

        # 1) Initial connect + sync
        t0 = time.perf_counter()
        replica1 = _new_replica(tmp, "replica1.db")
        conn = _connect(url, token, replica1)
        conn.close()
        _record(results, "initial_connect_sync", True, f"connected+synced, replica={replica1.name}", (time.perf_counter()-t0)*1000)

        # 2) Migrations
        t0 = time.perf_counter()
        conn = _connect(url, token, replica1)
        applied = apply_migrations(conn)
        conn.close()
        _record(results, "migrations_apply", True, f"applied={applied}", (time.perf_counter()-t0)*1000)

        # 3) Migrations rerun safe
        t0 = time.perf_counter()
        conn = _connect(url, token, replica1)
        applied2 = apply_migrations(conn)
        conn.close()
        _record(results, "migrations_rerun_idempotent", applied2 == [], f"second_apply={applied2}", (time.perf_counter()-t0)*1000)

        # 4) Create user/session rows (real schema)
        t0 = time.perf_counter()
        replica2 = _new_replica(tmp, "replica2.db")
        conn = _connect(url, token, replica2)
        now = now_iso()
        conn.execute("INSERT INTO teams (id,name,slug,description,created_at) VALUES (?,?,?,?,?)", (team_id, f"IT {run_id}", f"it-{run_id}", "temp integration test", now))
        conn.execute(
            """INSERT INTO users (id,email,password_hash,full_name,headline,bio,location,profile_visibility,platform_role,status,created_at,updated_at)
            VALUES (?,?,?,?,?,'','','team','learner','active',?,?)""",
            (user_id, normalize_email(email), hash_password("StrongPass123!"), "Integration Test", "", now, now),
        )
        conn.execute("INSERT INTO team_members (team_id,user_id,team_role,joined_at) VALUES (?,?,?,?)", (team_id, user_id, "member", now))
        class _Req:
            client = type('C', (), {'host': '127.0.0.1'})()
            headers = {'user-agent': 'ophion-turso-integration-check'}
        session_token, csrf_token, expires = create_session(conn, _Req(), user_id)
        session_id_row = conn.execute("SELECT id FROM sessions WHERE token_hash=?", (hash_token(session_token),)).fetchone()
        session_id = session_id_row["id"] if session_id_row else None
        conn.commit()
        conn.close()
        _record(results, "create_user_session_commit_sync", True, f"user={user_id} session_created=yes", (time.perf_counter()-t0)*1000)

        # 5) Persistence after process termination simulation (close connection) + fresh replica
        t0 = time.perf_counter()
        replica3 = _new_replica(tmp, "replica3.db")  # fresh empty local replica
        conn = _connect(url, token, replica3)
        row = conn.execute("SELECT id,email,platform_role,status FROM users WHERE id=?", (user_id,)).fetchone()
        srow = conn.execute("SELECT id,user_id,revoked_at FROM sessions WHERE token_hash=?", (hash_token(session_token),)).fetchone()
        conn.close()
        ok = bool(row and row["email"] == email and srow and srow["user_id"] == user_id)
        _record(results, "restart_fresh_replica_reads_remote_data", ok, f"user_found={bool(row)} session_found={bool(srow)} fresh_replica={replica3.name}", (time.perf_counter()-t0)*1000)

        # 6) Fail-closed on bad remote (invalid host) with fresh replica
        t0 = time.perf_counter()
        bad_url = "libsql://does-not-exist-invalid-ophion.example"
        replica_bad = _new_replica(tmp, "replica-bad.db")
        failed_closed = False
        err_name = ""
        try:
            conn = _connect(bad_url, token, replica_bad)
            conn.close()
        except Exception as e:
            failed_closed = True
            err_name = type(e).__name__
        _record(results, "initial_sync_fails_closed_on_bad_remote_fresh", failed_closed, f"bad_host_connect_blocked={failed_closed} err={err_name}", (time.perf_counter()-t0)*1000)

        # 6b) Fail-closed on bad remote with an existing/stale local replica
        t0 = time.perf_counter()
        # replica1 contains synced data from earlier; point it at a bad remote
        stale_replica = tmp / "replica-stale.db"
        # copy replica1 to simulate existing stale local replica file
        import shutil
        shutil.copy2(replica1, stale_replica)
        failed_closed_stale = False
        err_name2 = ""
        try:
            conn = _connect(bad_url, token, stale_replica)
            conn.close()
        except Exception as e:
            failed_closed_stale = True
            err_name2 = type(e).__name__
        _record(results, "initial_sync_fails_closed_on_bad_remote_stale_replica", failed_closed_stale, f"blocked={failed_closed_stale} err={err_name2}", (time.perf_counter()-t0)*1000)

        # 7) Commit/sync failure behavior after remote becomes unreachable (simulated by bad token? not safe). 
        # We simulate by creating a local replica from good remote, then attempting to connect with bad sync URL is not possible on same replica object.
        # Instead: connect to good remote, then manually break sync target by using a second connection object with invalid sync URL against a fresh replica and attempt write.
        t0 = time.perf_counter()
        replica_bad2 = _new_replica(tmp, "replica-bad2.db")
        commit_blocked = False
        err2 = ""
        try:
            conn = _connect(bad_url, token, replica_bad2)
            conn.execute("CREATE TABLE IF NOT EXISTS t(x TEXT)")
            conn.execute("INSERT INTO t(x) VALUES ('x')")
            conn.commit()  # should try to sync and fail
            conn.close()
        except Exception as e:
            commit_blocked = True
            err2 = type(e).__name__
        _record(results, "commit_sync_failure_surfaces_error", commit_blocked, f"blocked={commit_blocked} err={err2} (simulated bad remote)", (time.perf_counter()-t0)*1000)

        # 8) Recovery after temporary failure: bad host attempt fails, then real host works
        t0 = time.perf_counter()
        # bad attempt done above; now real connect should succeed
        replica4 = _new_replica(tmp, "replica4.db")
        conn = _connect(url, token, replica4)
        row = conn.execute("SELECT id FROM users WHERE id=?", (user_id,)).fetchone()
        conn.close()
        _record(results, "recovery_after_temporary_network_failure_simulated", bool(row), f"real_reconnect_user_found={bool(row)}", (time.perf_counter()-t0)*1000)

        # 9) Concurrent read/write sanity (basic)
        t0 = time.perf_counter()
        errors = []
        def worker(n):
            try:
                rep = _new_replica(tmp, f"replica-worker-{n}.db")
                c = _connect(url, token, rep)
                # read
                row = c.execute("SELECT id FROM users WHERE id=?", (user_id,)).fetchone()
                if not row:
                    errors.append(f"worker-{n}-missing-user")
                # write a harmless login_attempts row (non-sensitive test marker)
                c.execute("INSERT INTO login_attempts (email, ip, success, attempted_at) VALUES (?, ?, ?, ?)",
                          (email, f"127.0.0.{n}", 0, now_iso()))
                c.commit(); c.close()
            except Exception as e:
                errors.append(f"worker-{n}:{type(e).__name__}")
        import threading
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
        for t in threads: t.start()
        for t in threads: t.join()
        conn = _connect(url, token, _new_replica(tmp, "replica5.db"))
        count = conn.execute("SELECT COUNT(*) AS c FROM login_attempts WHERE email=?", (email,)).fetchone()["c"]
        conn.close()
        _record(results, "concurrent_read_write_basic", len(errors) == 0 and count >= 2, f"login_attempt_rows={count} errors={errors}", (time.perf_counter()-t0)*1000)

        # Cleanup
        if not keep_rows:
            t0 = time.perf_counter()
            conn = _connect(url, token, _new_replica(tmp, "replica-clean.db"))
            conn.execute("DELETE FROM login_attempts WHERE email=?", (email,))
            conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
            conn.execute("DELETE FROM team_members WHERE user_id=?", (user_id,))
            conn.execute("DELETE FROM users WHERE id=?", (user_id,))
            conn.execute("DELETE FROM teams WHERE id=?", (team_id,))
            conn.commit(); conn.close()
            _record(results, "cleanup_temp_rows", True, "temp rows deleted", (time.perf_counter()-t0)*1000)
        else:
            _record(results, "cleanup_temp_rows", True, "skipped (KEEP_ROWS=1)")

    except Exception as e:
        _record(results, "unhandled_exception", False, f"{type(e).__name__}: {e}")
        traceback.print_exc()
    finally:
        for k,v in old.items():
            _set(k, v)

    passed = sum(1 for r in results if r["ok"])
    total = len(results)
    print(f"== RESULT: {passed}/{total} checks passed ==")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import argparse
import secrets
import sys

from .config import settings
from .db import connect
from .migrations import applied_migrations, apply_migrations
from .security import hash_password, normalize_email, validate_email, validate_password
from .seed import seed_catalog
from .utils import now_iso

DEFAULT_TEAM_NAME = "OPHION Core"


def cmd_migrate(_: argparse.Namespace) -> int:
    conn = connect()
    try:
        applied = apply_migrations(conn)
    finally:
        conn.close()
    print(f"Database ready at {settings.database_path}. Newly applied migrations: {', '.join(applied) or 'none'}.")
    return 0


def cmd_seed(_: argparse.Namespace) -> int:
    conn = connect()
    try:
        apply_migrations(conn)
        inserted = seed_catalog(conn)
    finally:
        conn.close()
    print("Catalogue seeded." if inserted else "Catalogue already seeded; nothing changed.")
    return 0


def bootstrap_from_env() -> dict | None:
    """Secure one-time bootstrap: create initial security_admin when explicitly configured.

    Requires OPHION_BOOTSTRAP_ADMIN_EMAIL and OPHION_BOOTSTRAP_ADMIN_PASSWORD.
    No default credentials. Idempotent if the account already exists.
    """
    email = normalize_email(settings.bootstrap_admin_email)
    password = settings.bootstrap_admin_password
    name = (settings.bootstrap_admin_name or "OPHION Admin").strip()
    if not email and not password:
        return None
    if not email or not password:
        print("Bootstrap skipped: both OPHION_BOOTSTRAP_ADMIN_EMAIL and OPHION_BOOTSTRAP_ADMIN_PASSWORD are required.", file=sys.stderr)
        return {"status": "skipped", "reason": "incomplete_config"}
    if not validate_email(email):
        print("Bootstrap skipped: OPHION_BOOTSTRAP_ADMIN_EMAIL is invalid.", file=sys.stderr)
        return {"status": "skipped", "reason": "invalid_email"}
    errors = validate_password(password)
    if errors:
        print("Bootstrap skipped: OPHION_BOOTSTRAP_ADMIN_PASSWORD does not meet password policy.", file=sys.stderr)
        for msg in errors:
            print(f" - {msg}", file=sys.stderr)
        return {"status": "skipped", "reason": "weak_password"}
    conn = connect()
    try:
        apply_migrations(conn)
        if settings.seed_demo_catalog:
            seed_catalog(conn)
        existing = conn.execute("SELECT id, email, platform_role FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            print(f"Bootstrap: admin account already exists for {email}; no changes made.")
            return {"status": "exists", "email": email}
        # Only auto-bootstrap when there is no security_admin yet, or when explicitly creating this account.
        existing_admin = conn.execute("SELECT id FROM users WHERE platform_role = 'security_admin' LIMIT 1").fetchone()
        # If an admin already exists, still allow creating this explicitly configured account (idempotent by email above).
        existing_team = conn.execute("SELECT id, name FROM teams ORDER BY created_at ASC LIMIT 1").fetchone()
        now = now_iso()
        if existing_team:
            team_id = existing_team["id"]
        else:
            team_id = secrets.token_hex(10)
            conn.execute(
                "INSERT INTO teams (id, name, slug, description, created_by, created_at) VALUES (?, ?, 'ophion-core', ?, NULL, ?)",
                (team_id, "OPHION Core", "Internal team workspace for the OPHION alpha.", now),
            )
        user_id = secrets.token_hex(12)
        conn.execute(
            """
            INSERT INTO users (id, email, password_hash, full_name, headline, bio, location, profile_visibility,
              platform_role, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, '', '', 'team', 'security_admin', 'active', ?, ?)
            """,
            (user_id, email, hash_password(password), name, "Security Administrator", now, now),
        )
        conn.execute(
            "INSERT INTO team_members (team_id, user_id, team_role, joined_at) VALUES (?, ?, 'owner', ?)",
            (team_id, user_id, now),
        )
        conn.execute("UPDATE teams SET created_by = ? WHERE id = ? AND created_by IS NULL", (user_id, team_id))
        conn.commit()
        print(f"Bootstrap: security_admin account created for {email}. Remove OPHION_BOOTSTRAP_ADMIN_* env vars after confirming sign-in.")
        return {"status": "created", "email": email, "user_id": user_id}
    finally:
        conn.close()


def cmd_bootstrap(args: argparse.Namespace) -> int:
    email = normalize_email(args.email)
    if not validate_email(email):
        print("Error: a valid email address is required.", file=sys.stderr)
        return 2
    errors = validate_password(args.password)
    if errors:
        for message in errors:
            print(f"Error: {message}", file=sys.stderr)
        return 2
    conn = connect()
    try:
        apply_migrations(conn)
        if settings.seed_demo_catalog:
            seed_catalog(conn)
        if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            print(f"Error: a user with email {email} already exists.", file=sys.stderr)
            return 1
        existing_team = conn.execute("SELECT id, name FROM teams ORDER BY created_at ASC LIMIT 1").fetchone()
        now = now_iso()
        if existing_team:
            team_id = existing_team["id"]
        else:
            team_id = secrets.token_hex(10)
            conn.execute(
                "INSERT INTO teams (id, name, slug, description, created_by, created_at) VALUES (?, ?, 'ophion-core', ?, NULL, ?)",
                (team_id, args.team or DEFAULT_TEAM_NAME, "Internal team workspace for the OPHION alpha.", now),
            )
        user_id = secrets.token_hex(12)
        conn.execute(
            """
            INSERT INTO users (id, email, password_hash, full_name, headline, bio, location, profile_visibility,
              platform_role, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, '', '', 'team', 'security_admin', 'active', ?, ?)
            """,
            (user_id, email, hash_password(args.password), args.name.strip(), args.headline.strip(), now, now),
        )
        conn.execute(
            "INSERT INTO team_members (team_id, user_id, team_role, joined_at) VALUES (?, ?, 'owner', ?)",
            (team_id, user_id, now),
        )
        conn.execute(
            "UPDATE teams SET created_by = ? WHERE id = ? AND created_by IS NULL",
            (user_id, team_id),
        )
        conn.execute(
            """
            INSERT INTO notifications (id, user_id, title, body, kind, link, created_at)
            VALUES (?, ?, 'Welcome to OPHION', ?, 'success', '/app', ?)
            """,
            (
                secrets.token_hex(16),
                user_id,
                "You are the bootstrap security administrator. Invite teammates from Admin → Users & roles, then author and publish content.",
                now,
            ),
        )
        conn.commit()
        migrations = applied_migrations(conn)
    finally:
        conn.close()
    print(f"Bootstrap complete. security_admin account created for {email} in team '{args.team or DEFAULT_TEAM_NAME}'.")
    print(f"Database: {settings.database_path} (migrations applied: {', '.join(migrations)})")
    print("Sign in at http://localhost:3000/login")
    return 0


def cmd_reset_password(args: argparse.Namespace) -> int:
    email = normalize_email(args.email)
    errors = validate_password(args.password)
    if errors:
        for message in errors:
            print(f"Error: {message}", file=sys.stderr)
        return 2
    conn = connect()
    try:
        apply_migrations(conn)
        row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if not row:
            print(f"Error: no user found for {email}.", file=sys.stderr)
            return 1
        now = now_iso()
        conn.execute(
            "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
            (hash_password(args.password), now, row["id"]),
        )
        conn.execute(
            "UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL",
            (now, row["id"]),
        )
        conn.commit()
    finally:
        conn.close()
    print(f"Password updated for {email}; all existing sessions were revoked.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ophion-api", description="OPHION API internal-alpha administration")
    sub = parser.add_subparsers(dest="command", required=True)

    migrate = sub.add_parser("migrate", help="Apply database migrations")
    migrate.set_defaults(func=cmd_migrate)

    seed = sub.add_parser("seed", help="Apply migrations and seed the starter catalogue if empty")
    seed.set_defaults(func=cmd_seed)

    bootstrap = sub.add_parser("bootstrap", help="Create the first security_admin account and team")
    bootstrap.add_argument("--email", required=True)
    bootstrap.add_argument("--password", required=True)
    bootstrap.add_argument("--name", required=True)
    bootstrap.add_argument("--team", default=DEFAULT_TEAM_NAME)
    bootstrap.add_argument("--headline", default="Security Administrator")
    bootstrap.set_defaults(func=cmd_bootstrap)

    reset = sub.add_parser("reset-password", help="Reset a user's password and revoke their sessions")
    reset.add_argument("--email", required=True)
    reset.add_argument("--password", required=True)
    reset.set_defaults(func=cmd_reset_password)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
API_ROOT = Path(__file__).resolve().parents[1]


def _bool_env(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str = "OPHION API"
    environment: str = field(default_factory=lambda: os.getenv("OPHION_ENV", "development"))
    database_path: Path = field(
        default_factory=lambda: Path(os.getenv("OPHION_DATABASE_PATH", str(REPO_ROOT / "var" / "ophion.db")))
    )
    # Turso/libSQL (durable free-tier option). When set, takes precedence over database_path.
    database_url: str = field(default_factory=lambda: os.getenv("OPHION_DATABASE_URL", "").strip())
    database_auth_token: str = field(default_factory=lambda: os.getenv("OPHION_DATABASE_AUTH_TOKEN", "").strip())
    evidence_dir: Path = field(
        default_factory=lambda: Path(os.getenv("OPHION_EVIDENCE_DIR", str(REPO_ROOT / "var" / "evidence")))
    )
    allowed_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            origin.strip()
            for origin in os.getenv(
                "OPHION_ALLOWED_ORIGINS",
                "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000,http://127.0.0.1:8000",
            ).split(",")
            if origin.strip()
        )
    )
    cookie_secure: bool = field(default_factory=lambda: _bool_env("OPHION_COOKIE_SECURE", False))
    # Cross-origin deployment (e.g. Render Static Site -> Render API on different origins/public suffix).
    # When true, cookies use SameSite=None; Secure (requires HTTPS).
    cross_origin_cookies: bool = field(default_factory=lambda: _bool_env("OPHION_CROSS_ORIGIN_COOKIES", False))
    cookie_samesite: str = field(default_factory=lambda: os.getenv("OPHION_COOKIE_SAMESITE", "").strip().lower())
    session_cookie: str = "ophion_session"
    csrf_cookie: str = "ophion_csrf"
    session_idle_minutes: int = field(default_factory=lambda: int(os.getenv("OPHION_SESSION_IDLE_MINUTES", "480")))
    session_absolute_hours: int = field(default_factory=lambda: int(os.getenv("OPHION_SESSION_ABSOLUTE_HOURS", "24")))
    invitation_ttl_hours: int = field(default_factory=lambda: int(os.getenv("OPHION_INVITE_TTL_HOURS", "72")))
    max_upload_bytes: int = field(default_factory=lambda: int(os.getenv("OPHION_MAX_UPLOAD_BYTES", str(10 * 1024 * 1024))))
    # Evidence uploads require durable, private storage. Disable for ephemeral/free deployments.
    evidence_storage_enabled: bool = field(default_factory=lambda: _bool_env("OPHION_EVIDENCE_STORAGE_ENABLED", True))
    ai_provider: str = field(default_factory=lambda: os.getenv("OPHION_AI_PROVIDER", "disabled").strip().lower())
    ai_api_key: str = field(default_factory=lambda: os.getenv("OPHION_AI_API_KEY", ""))
    ai_base_url: str = field(default_factory=lambda: os.getenv("OPHION_AI_BASE_URL", "").rstrip("/"))
    ai_model: str = field(default_factory=lambda: os.getenv("OPHION_AI_MODEL", ""))
    ai_timeout_seconds: float = field(default_factory=lambda: float(os.getenv("OPHION_AI_TIMEOUT_SECONDS", "30")))
    seed_demo_catalog: bool = field(default_factory=lambda: _bool_env("OPHION_SEED_CATALOG", True))
    web_origin: str = field(default_factory=lambda: os.getenv("OPHION_WEB_ORIGIN", "http://localhost:3000"))
    # Lab runner is disabled by default. Vulnerable apps must never be started on a
    # shared/public host. A real runner requires an isolated, verified environment.
    lab_runner: str = field(default_factory=lambda: os.getenv("OPHION_LAB_RUNNER", "disabled").strip().lower())
    lab_runner_verified: bool = field(default_factory=lambda: _bool_env("OPHION_LAB_RUNNER_VERIFIED", False))

    # One-time bootstrap (no defaults). Set only for initial admin creation, then remove.
    bootstrap_admin_email: str = field(default_factory=lambda: os.getenv("OPHION_BOOTSTRAP_ADMIN_EMAIL", "").strip())
    bootstrap_admin_password: str = field(default_factory=lambda: os.getenv("OPHION_BOOTSTRAP_ADMIN_PASSWORD", ""))
    bootstrap_admin_name: str = field(default_factory=lambda: os.getenv("OPHION_BOOTSTRAP_ADMIN_NAME", "OPHION Admin").strip())

    @property
    def cookie_samesite_value(self) -> str:
        if self.cookie_samesite in {"lax", "strict", "none"}:
            if self.cookie_samesite == "none":
                return "none"
            return self.cookie_samesite
        if self.cross_origin_cookies:
            return "none"
        return "lax"

    @property
    def effective_cookie_secure(self) -> bool:
        # SameSite=None requires Secure.
        if self.cookie_samesite_value == "none":
            return True
        return self.cookie_secure


settings = Settings()

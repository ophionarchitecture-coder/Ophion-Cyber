from __future__ import annotations

import logging
import re
import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .audit import write_audit
from .config import settings
from .db import connect, describe_database, database_backend
from .errors import ProblemError, problem_response
from .migrations import applied_migrations, apply_migrations
from .routers import admin, assessments, auth, catalog, evidence, intelligence, me, notifications, team
from .routers import training
from .security import audit_denied, client_ip, constant_time_equal, find_session, hash_token
from .seed import seed_catalog
from .upstream_apps import seed_upstream_apps
from .cli import bootstrap_from_env
from .utils import now_iso

logger = logging.getLogger("ophion.api")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
ALLOWED_CORS_HEADERS = ["Content-Type", "X-CSRF-Token", "X-Request-ID"]
ALLOWED_ERROR_HEADERS = {"allow", "www-authenticate", "retry-after"}


def initialize_database() -> list[str]:
    """Apply migrations and optionally seed the internal-alpha catalogue."""
    conn = connect()
    try:
        applied = apply_migrations(conn)
        if settings.seed_demo_catalog:
            seed_catalog(conn)
            seed_upstream_apps(conn)
        return applied
    finally:
        conn.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    applied = initialize_database()
    if applied:
        logger.info("Applied migrations: %s", ", ".join(applied))
    db_label = settings.database_url[:40] + '...' if settings.database_url else settings.database_path.name
    logger.info("OPHION API ready (env=%s, db=%s)", settings.environment, db_label)
    try:
        result = bootstrap_from_env()
        if result:
            logger.info("Bootstrap result: %s", result.get('status'))
    except Exception:
        logger.exception("Bootstrap from env failed")
    yield


app = FastAPI(
    title="OPHION API",
    version="0.1.0-internal-alpha",
    description="Internal team alpha API. All data is database-backed; unavailable infrastructure is reported honestly.",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url="/api/v1/openapi.json" if settings.environment == "development" else None,
)


def _csrf_failure(request: Request) -> tuple[str, str] | None:
    """Validate Origin + double-submit CSRF cookie/header (+ session binding when signed in)."""
    origin = request.headers.get("origin")
    if origin is not None:
        origin_ok = origin.rstrip("/") in {o.rstrip("/") for o in settings.allowed_origins}
    else:
        origin_ok = False
    if not origin_ok:
        return ("origin_not_allowed", "The request origin is not allowed.")
    cookie_token = request.cookies.get(settings.csrf_cookie)
    header_token = request.headers.get("x-csrf-token")
    if not cookie_token or not header_token or not constant_time_equal(cookie_token, header_token):
        return ("csrf_token_mismatch", "CSRF token is missing or does not match.")
    session_cookie = request.cookies.get(settings.session_cookie)
    if session_cookie:
        conn = connect()
        try:
            session = find_session(conn, session_cookie)
            if session and not constant_time_equal(hash_token(header_token), session["csrf_token_hash"]):
                return ("csrf_session_mismatch", "CSRF token is not bound to the active session.")
        finally:
            conn.close()
    return None


@app.middleware("http")
async def request_context(request: Request, call_next):
    incoming = request.headers.get("x-request-id", "")
    request_id = incoming if REQUEST_ID_PATTERN.fullmatch(incoming) else secrets.token_hex(8)
    request.state.request_id = request_id

    if request.method in MUTATING_METHODS:
        failure = _csrf_failure(request)
        if failure:
            code, detail = failure
            try:
                audit_denied(
                    "csrf.rejected",
                    request,
                    target_type="route",
                    target_id=request.url.path,
                    metadata={"reason": code},
                )
            except Exception:  # pragma: no cover - audit best effort on rejected requests
                logger.exception("Failed to persist CSRF denial audit event")
            body = {
                "type": "about:blank",
                "title": "Request blocked",
                "status": 403,
                "detail": detail,
                "code": "csrf_failed",
                "instance": request.url.path,
                "request_id": request_id,
            }
            response = JSONResponse(status_code=403, content=body, media_type="application/problem+json")
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["Cache-Control"] = "no-store"
            return response

    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Unhandled error on request %s", request_id)
        body = {
            "type": "about:blank",
            "title": "Internal server error",
            "status": 500,
            "detail": "An unexpected error occurred. Quote the request id when contacting the team.",
            "code": "internal_error",
            "instance": request.url.path,
            "request_id": request_id,
        }
        response = JSONResponse(status_code=500, content=body, media_type="application/problem+json")

    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    return response


# Registered after the request-context middleware so CORS is the outermost layer
# and preflight OPTIONS requests are answered before CSRF checks.
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=ALLOWED_CORS_HEADERS,
    expose_headers=["X-Request-ID"],
    max_age=600,
)


@app.exception_handler(ProblemError)
async def problem_error_handler(request: Request, exc: ProblemError):
    return problem_response(request, exc)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    errors: list[dict[str, str]] = []
    for err in exc.errors()[:25]:
        loc = [str(part) for part in err.get("loc", []) if part not in {"body", "query", "path"}]
        errors.append(
            {
                "field": ".".join(loc) or "body",
                "message": err.get("msg", "Invalid value."),
                "code": err.get("type", "invalid"),
            }
        )
    wrapped = ProblemError(
        422,
        "Validation failed",
        "One or more fields are invalid. Review the errors and try again.",
        code="validation_error",
        errors=errors,
    )
    return problem_response(request, wrapped)


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    mapping = {
        404: ("Not found", "No resource matches this request.", "not_found"),
        405: ("Method not allowed", "This method is not supported for this route.", "method_not_allowed"),
        401: ("Authentication required", "Sign in to continue.", "unauthenticated"),
        403: ("Forbidden", "You do not have permission to perform this action.", "forbidden"),
        400: ("Bad request", "The request could not be understood.", "bad_request"),
    }
    title, detail, code = mapping.get(exc.status_code, ("Request failed", "The request could not be completed.", "http_error"))
    safe_headers = {}
    for key, value in (getattr(exc, "headers", None) or {}).items():
        if key.lower() in ALLOWED_ERROR_HEADERS:
            safe_headers[key] = value
    return problem_response(request, ProblemError(exc.status_code, title, detail, code=code, headers=safe_headers))


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", "")
    logger.exception("Unhandled error on request %s: %s", request_id, type(exc).__name__)
    return problem_response(
        request,
        ProblemError(500, "Internal server error", "An unexpected error occurred. Quote the request id when contacting the team.", code="internal_error"),
    )


@app.get("/api/v1/health", tags=["system"])
def health():
    try:
        db = describe_database()
    except Exception as exc:
        return JSONResponse(status_code=503, content={
            "status": "degraded",
            "service": "ophion-api",
            "environment": settings.environment,
            "database": {
                "backend": database_backend().get("backend") if "database_backend" in globals() else "unknown",
                "durable": False,
                "remote": bool(settings.database_url),
                "connected": False,
                "error": type(exc).__name__,
            },
            "migrations_applied": 0,
            "time": now_iso(),
        })
    payload = {
        "status": "ok" if db.get("connected") else "degraded",
        "service": "ophion-api",
        "environment": settings.environment,
        "database": {
            "backend": db.get("backend"),
            "durable": db.get("durable"),
            "remote": db.get("remote"),
            "connected": db.get("connected"),
        },
        "migrations_applied": db.get("migrations_applied", 0),
        "time": now_iso(),
    }
    status = 200 if payload["status"] == "ok" else 503
    return JSONResponse(status_code=status, content=payload)


for router_module in (catalog, training, auth, me, assessments, evidence, intelligence, notifications, team, admin):
    app.include_router(router_module.router)

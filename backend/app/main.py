"""
EduCore SaaS ERP - FastAPI Main Application Entrypoint
Enterprise multi-tenant School & College ERP gateway with vendor control plane,
pay-per-function licensing, staff-only RBAC, Redis-backed rate limiting, and security headers.
"""

from collections import OrderedDict, deque
from contextlib import asynccontextmanager
import secrets
from threading import Lock
import time
import uuid

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.features import PLATFORM_OWNER_ROLE
from app.core.logging import logger
from app.core.security import get_password_hash
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.user import User
from app.routers import (
    academics_router,
    api_keys_router,
    attendance_router,
    auth_router,
    documents_router,
    fees_router,
    health_router,
    payroll_router,
    reports_router,
    students_router,
    teachers_router,
    tenant_admin_router,
    vendor_router,
)

# Bounded LRU fallback for rate limiting when Redis is unavailable
_MAX_RATE_KEYS = 10000
_rate_buckets: "OrderedDict[str, deque[float]]" = OrderedDict()
_rate_lock = Lock()
_redis_rl_client = None
_redis_rl_checked = False


def _get_rl_redis():
    global _redis_rl_client, _redis_rl_checked
    if _redis_rl_checked:
        return _redis_rl_client
    _redis_rl_checked = True
    try:
        import redis

        client = redis.Redis.from_url(
            settings.redis_connection_url,
            decode_responses=True,
            socket_connect_timeout=0.4,
            socket_timeout=0.4,
        )
        client.ping()
        _redis_rl_client = client
    except Exception:
        _redis_rl_client = None
    return _redis_rl_client


def _resolve_client_ip(request: Request) -> str:
    peer_ip = request.client.host if request.client else "unknown"
    if peer_ip in settings.TRUSTED_PROXY_IPS:
        xff = request.headers.get("X-Forwarded-For")
        if xff:
            return xff.split(",")[0].strip()
    return peer_ip


def _check_rate_limit(key: str, limit: int) -> bool:
    """Return True if allowed, False if rate limit exceeded."""
    r = _get_rl_redis()
    if r is not None:
        try:
            window_key = f"rl:{key}:{int(time.time() // 60)}"
            count = r.incr(window_key)
            if count == 1:
                r.expire(window_key, 65)
            return int(count) <= limit
        except Exception:
            pass

    now = time.monotonic()
    with _rate_lock:
        if key in _rate_buckets:
            _rate_buckets.move_to_end(key)
        else:
            while len(_rate_buckets) >= _MAX_RATE_KEYS:
                _rate_buckets.popitem(last=False)
            _rate_buckets[key] = deque()

        bucket = _rate_buckets[key]
        while bucket and now - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        return True


def _bootstrap_owner_from_env() -> None:
    if not (settings.PLATFORM_OWNER_EMAIL and settings.PLATFORM_OWNER_PASSWORD):
        return
    pw = settings.PLATFORM_OWNER_PASSWORD.get_secret_value()
    if not pw:
        return
    db = SessionLocal()
    try:
        exists = db.execute(select(User.id).where(User.is_platform_owner == True)).first()
        if exists is None:
            owner = User(
                uid=f"vnd_{secrets.token_hex(8)}",
                email=settings.PLATFORM_OWNER_EMAIL.lower().strip(),
                hashed_password=get_password_hash(pw),
                name=settings.PLATFORM_OWNER_NAME,
                role=PLATFORM_OWNER_ROLE,
                is_platform_owner=True,
                status="approved",
                is_active=True,
                token_version=1,
                tenant_id=None,
            )
            db.add(owner)
            db.commit()
            logger.info("Bootstrapped platform owner account from environment configuration.")
    except Exception as exc:
        logger.warning(f"Platform owner env bootstrap skipped: {exc}")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_runtime()
    if not settings.is_production:
        try:
            Base.metadata.create_all(bind=engine)
            _bootstrap_owner_from_env()
        except Exception as exc:
            logger.warning(f"Development DB auto-init skipped: {exc}")
    else:
        _bootstrap_owner_from_env()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "Enterprise multi-tenant B2B School & College ERP SaaS API Gateway. "
        "Strictly vendor + institution staff access with plan-based module entitlements."
    ),
    version="2.0.0",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-School-Tenant", "X-API-Key", "X-Request-ID"],
)


@app.middleware("http")
async def security_rate_limit_and_logging(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    path = request.url.path

    if path not in ("/", "/api/v1/health", "/api/v1/health/ready"):
        client_ip = _resolve_client_ip(request)
        is_auth_sensitive = path in (
            "/api/v1/auth/login",
            "/api/v1/auth/bootstrap-owner",
            "/api/v1/auth/refresh",
        )
        limit = settings.AUTH_RATE_LIMIT_PER_MINUTE if is_auth_sensitive else settings.RATE_LIMIT_PER_MINUTE
        rl_key = f"{'auth' if is_auth_sensitive else 'api'}:{client_ip}"
        if not _check_rate_limit(rl_key, limit):
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded. Please retry shortly."},
                headers={"X-Request-ID": request_id},
            )

    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000.0, 2)

    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    logger.info(
        f"{request.method} {path} -> {response.status_code}",
        extra={
            "request_id": request_id,
            "method": request.method,
            "path": path,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
            "tenant_uid": getattr(request.state, "tenant_uid", None),
            "user_uid": getattr(request.state, "user_uid", None),
        },
    )
    return response


register_exception_handlers(app)

api_v1 = settings.API_V1_STR
app.include_router(health_router, prefix=api_v1)
app.include_router(auth_router, prefix=api_v1)
app.include_router(vendor_router, prefix=api_v1)
app.include_router(tenant_admin_router, prefix=api_v1)
app.include_router(api_keys_router, prefix=api_v1)
app.include_router(students_router, prefix=api_v1)
app.include_router(teachers_router, prefix=api_v1)
app.include_router(attendance_router, prefix=api_v1)
app.include_router(academics_router, prefix=api_v1)
app.include_router(fees_router, prefix=api_v1)
app.include_router(payroll_router, prefix=api_v1)
app.include_router(reports_router, prefix=api_v1)
app.include_router(documents_router, prefix=api_v1)


@app.get("/", tags=["Root"])
def root_info():
    return {
        "service": settings.PROJECT_NAME,
        "version": "2.0.0",
        "status": "operational",
    }

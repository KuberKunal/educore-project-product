"""
EduCore SaaS ERP - Security, Password Hashing, JWT, Revocation & Cookie Utilities
"""

from collections import OrderedDict
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from threading import Lock
from typing import Any, Dict, Optional

import bcrypt
import jwt
from fastapi import HTTPException, Request, status
from fastapi.responses import Response

from app.core.config import settings

# Bounded fallback revocation store when Redis is unavailable (e.g., unit tests).
_MAX_REVOKED_MEMORY = 10000
_revoked_jti_memory: "OrderedDict[str, float]" = OrderedDict()
_revoked_lock = Lock()
_redis_client = None
_redis_checked = False


def _get_redis():
    global _redis_client, _redis_checked
    if _redis_checked:
        return _redis_client
    _redis_checked = True
    try:
        import redis

        client = redis.Redis.from_url(
            settings.redis_connection_url,
            decode_responses=True,
            socket_connect_timeout=0.5,
            socket_timeout=0.5,
        )
        client.ping()
        _redis_client = client
    except Exception:
        _redis_client = None
    return _redis_client


def _prehash_password(plain_password: str) -> bytes:
    """
    Pre-hash passwords with SHA-256 hex digest (64 ASCII bytes, always <= 72 bytes)
    to eliminate bcrypt's 72-byte truncation / ValueError crash on bcrypt>=5.0.
    """
    return hashlib.sha256(plain_password.encode("utf-8")).hexdigest().encode("ascii")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against a stored bcrypt hash (supports legacy raw bcrypt and sha256+bcrypt)."""
    if not plain_password or not hashed_password:
        return False
    try:
        stored = hashed_password.encode("utf-8")
        # Support new prefixed sha256+bcrypt hashes and legacy direct bcrypt hashes
        if hashed_password.startswith("sha256$"):
            raw_bcrypt = hashed_password[7:].encode("utf-8")
            return bcrypt.checkpw(_prehash_password(plain_password), raw_bcrypt)
        pw_bytes = plain_password.encode("utf-8")
        if len(pw_bytes) <= 72:
            return bcrypt.checkpw(pw_bytes, stored)
        return False
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    """Hash a password securely using SHA-256 pre-hashing + bcrypt."""
    hashed = bcrypt.hashpw(_prehash_password(password), bcrypt.gensalt(rounds=12)).decode("utf-8")
    return f"sha256${hashed}"


def validate_password_strength(password: str) -> None:
    """Enforce production password complexity rules."""
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(password.encode("utf-8")) > 256:
        raise ValueError("Password exceeds maximum allowed length (256 bytes).")
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    if not (has_upper and has_lower and has_digit):
        raise ValueError("Password must contain uppercase, lowercase, and at least one digit.")


def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None,
    token_type: str = "access",
) -> str:
    """Generate a signed JWT token with unique jti for revocation tracking."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    default_delta = (
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        if token_type == "refresh"
        else timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    expire = now + (expires_delta or default_delta)
    to_encode.update(
        {
            "iat": int(now.timestamp()),
            "exp": int(expire.timestamp()),
            "jti": secrets.token_hex(16),
            "typ": token_type,
        }
    )
    secret_key = settings.JWT_SECRET_KEY.get_secret_value()
    return jwt.encode(to_encode, secret_key, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str, expected_type: Optional[str] = "access") -> Dict[str, Any]:
    """Decode and validate a JWT token, checking signature, expiry, type, and revocation."""
    try:
        secret_key = settings.JWT_SECRET_KEY.get_secret_value()
        claims = jwt.decode(token, secret_key, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session token has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if expected_type and claims.get("typ", "access") != expected_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    jti = claims.get("jti")
    if jti and is_token_revoked(jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return claims


def revoke_token_jti(jti: str, exp_ts: Optional[int] = None) -> None:
    """Revoke a token ID until its expiration in Redis and bounded memory fallback."""
    if not jti:
        return
    now_ts = datetime.now(timezone.utc).timestamp()
    ttl = max(60, int((exp_ts or (now_ts + settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)) - now_ts))

    r = _get_redis()
    if r is not None:
        try:
            r.setex(f"revoked_jti:{jti}", ttl, "1")
            return
        except Exception:
            pass

    with _revoked_lock:
        # Evict expired or oldest entries to prevent unbounded memory growth
        expired_keys = [k for k, v in _revoked_jti_memory.items() if v < now_ts]
        for k in expired_keys:
            _revoked_jti_memory.pop(k, None)
        while len(_revoked_jti_memory) >= _MAX_REVOKED_MEMORY:
            _revoked_jti_memory.popitem(last=False)
        _revoked_jti_memory[jti] = now_ts + ttl


def is_token_revoked(jti: str) -> bool:
    """Check whether a token ID has been revoked."""
    if not jti:
        return False
    r = _get_redis()
    if r is not None:
        try:
            if r.get(f"revoked_jti:{jti}"):
                return True
        except Exception:
            pass

    now_ts = datetime.now(timezone.utc).timestamp()
    with _revoked_lock:
        exp = _revoked_jti_memory.get(jti)
        if exp is None:
            return False
        if exp < now_ts:
            _revoked_jti_memory.pop(jti, None)
            return False
        return True


def set_auth_cookie(response: Response, token: str, refresh_token: Optional[str] = None) -> None:
    """Store access (and optional refresh) JWT in HttpOnly cookies."""
    response.set_cookie(
        key=settings.COOKIE_NAME,
        value=token,
        httponly=settings.COOKIE_HTTPONLY,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    if refresh_token:
        response.set_cookie(
            key=settings.REFRESH_COOKIE_NAME,
            value=refresh_token,
            httponly=True,
            secure=settings.COOKIE_SECURE,
            samesite=settings.COOKIE_SAMESITE,
            max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
            path="/api/v1/auth",
        )


def clear_auth_cookie(response: Response) -> None:
    """Clear authentication cookies upon logout."""
    response.delete_cookie(
        key=settings.COOKIE_NAME,
        path="/",
        httponly=settings.COOKIE_HTTPONLY,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
    )
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
    )


def extract_token_from_request(request: Request) -> Optional[str]:
    """Extract JWT token from Authorization header or HttpOnly session cookie."""
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header[7:].strip()

    cookie_token = request.cookies.get(settings.COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()

    return None

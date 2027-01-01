"""
EduCore SaaS ERP - Global Application Configuration
Using Pydantic v2 Settings for strict validation, type safety, and .env loading.
"""

from pathlib import Path
from typing import List, Optional

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
_ENV_FILES = [str(p) for p in (_ROOT_ENV_FILE, Path(".env")) if p.exists()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_FILES or ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    PROJECT_NAME: str = "EduCore SaaS ERP"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    API_V1_STR: str = "/api/v1"
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    TRUSTED_PROXY_IPS: List[str] = ["127.0.0.1", "::1"]

    POSTGRES_SERVER: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "appuser"
    POSTGRES_PASSWORD: str = "password"
    POSTGRES_DB: str = "schooldb"
    DATABASE_URL: Optional[str] = None

    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: Optional[str] = None
    REDIS_URL: Optional[str] = None

    CELERY_BROKER_URL: Optional[str] = None
    CELERY_RESULT_BACKEND: Optional[str] = None

    JWT_SECRET_KEY: SecretStr = Field(
        default="change-me-in-production-must-be-32-chars",
        description="Cryptographic secret key for signing JWT tokens",
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_NAME: str = "educore_session"
    REFRESH_COOKIE_NAME: str = "educore_refresh"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    COOKIE_HTTPONLY: bool = True

    RATE_LIMIT_PER_MINUTE: int = 120
    AUTH_RATE_LIMIT_PER_MINUTE: int = 15

    # Platform owner ("Me") bootstrap credentials (used only by explicit CLI/bootstrap when no owner exists)
    PLATFORM_OWNER_EMAIL: Optional[str] = None
    PLATFORM_OWNER_NAME: str = "Platform Owner"
    PLATFORM_OWNER_PASSWORD: Optional[SecretStr] = None

    S3_ENDPOINT_URL: Optional[str] = None
    S3_ACCESS_KEY_ID: Optional[SecretStr] = None
    S3_SECRET_ACCESS_KEY: Optional[SecretStr] = None
    S3_BUCKET_NAME: str = "educore-vault"
    S3_REGION: str = "us-east-1"

    GEMINI_API_KEY: Optional[SecretStr] = None
    OPENAI_API_KEY: Optional[SecretStr] = None

    RESEND_API_KEY: Optional[SecretStr] = None
    RESEND_FROM_EMAIL: str = "notifications@educore.io"
    MSG91_AUTH_KEY: Optional[SecretStr] = None
    MSG91_SENDER_ID: str = "EDUCR"
    WHATSAPP_API_TOKEN: Optional[SecretStr] = None
    WHATSAPP_PHONE_NUMBER_ID: Optional[str] = None

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"

    @property
    def sync_database_url(self) -> str:
        if self.DATABASE_URL:
            url = self.DATABASE_URL
            if url.startswith("postgresql://"):
                return url.replace("postgresql://", "postgresql+psycopg://", 1)
            return url
        return (
            f"postgresql+psycopg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def redis_connection_url(self) -> str:
        if self.REDIS_URL:
            return self.REDIS_URL
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    @property
    def celery_broker(self) -> str:
        return self.CELERY_BROKER_URL or self.redis_connection_url

    @property
    def celery_backend(self) -> str:
        return self.CELERY_RESULT_BACKEND or self.redis_connection_url

    def validate_runtime(self) -> None:
        if self.is_production:
            secret = self.JWT_SECRET_KEY.get_secret_value() if self.JWT_SECRET_KEY else ""
            insecure_defaults = {
                "change-me-in-production",
                "change-me-in-production-must-be-32-chars",
                "educore-enterprise-super-secret-key-2026-authz",
            }
            if not secret or secret in insecure_defaults or len(secret) < 32:
                raise RuntimeError("JWT_SECRET_KEY must be set to a unique >=32-char value in production.")
            if not self.DATABASE_URL and (not self.POSTGRES_PASSWORD or self.POSTGRES_PASSWORD == "password"):
                raise RuntimeError("Production database credentials must be configured (default password forbidden).")
            if self.DATABASE_URL and (":password@" in self.DATABASE_URL or "replace-with-strong" in self.DATABASE_URL):
                raise RuntimeError("Production DATABASE_URL cannot use default or placeholder password.")
            if self.COOKIE_SECURE is False:
                raise RuntimeError("COOKIE_SECURE must be enabled in production.")
            if self.DEBUG:
                raise RuntimeError("DEBUG must be False in production.")
            if "*" in self.BACKEND_CORS_ORIGINS:
                raise RuntimeError("Wildcard CORS origins are forbidden in production.")


settings = Settings()

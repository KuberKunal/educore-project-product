"""
EduCore SaaS ERP - API Key Storage and Fetching Registry
Centralized module to fetch, store, validate, and securely mask API keys
for both external provider services and tenant integration keys.
"""

import os
import hmac
import hashlib
import secrets
from typing import Optional, Dict, Any, List

from app.core.config import settings


class APIKeyManager:
    """
    Central API Key Manager that fetches credentials from application settings,
    system environment variables, or dynamic runtime stores.
    """

    def __init__(self):
        # Runtime key overrides (e.g. injected during tests or multi-tenant customer keys)
        self._runtime_overrides: Dict[str, str] = {}

    def get_api_key(self, service_name: str) -> Optional[str]:
        """
        Fetch an API key for a specified service name.
        Checks runtime overrides first, then typed settings, then raw os.environ.
        
        Supported service_names:
            - 'gemini'
            - 'openai'
            - 'resend'
            - 'msg91'
            - 'whatsapp'
            - 's3_access_key'
            - 's3_secret_key'
            - 'jwt_secret'
            - 'redis'
            - 'database'
        """
        service_normalized = service_name.strip().lower()

        # 1. Check runtime overrides
        if service_normalized in self._runtime_overrides:
            return self._runtime_overrides[service_normalized]

        # 2. Check typed Pydantic v2 settings
        key_mapping = {
            "gemini": lambda: settings.GEMINI_API_KEY.get_secret_value() if settings.GEMINI_API_KEY else None,
            "openai": lambda: settings.OPENAI_API_KEY.get_secret_value() if settings.OPENAI_API_KEY else None,
            "resend": lambda: settings.RESEND_API_KEY.get_secret_value() if settings.RESEND_API_KEY else None,
            "msg91": lambda: settings.MSG91_AUTH_KEY.get_secret_value() if settings.MSG91_AUTH_KEY else None,
            "whatsapp": lambda: settings.WHATSAPP_API_TOKEN.get_secret_value() if settings.WHATSAPP_API_TOKEN else None,
            "s3_access_key": lambda: settings.S3_ACCESS_KEY_ID.get_secret_value() if settings.S3_ACCESS_KEY_ID else None,
            "s3_secret_key": lambda: settings.S3_SECRET_ACCESS_KEY.get_secret_value() if settings.S3_SECRET_ACCESS_KEY else None,
            "jwt_secret": lambda: settings.JWT_SECRET_KEY.get_secret_value() if settings.JWT_SECRET_KEY else None,
            "redis": lambda: settings.redis_connection_url,
            "database": lambda: settings.sync_database_url,
        }

        if service_normalized in key_mapping:
            val = key_mapping[service_normalized]()
            if val:
                return val

        # 3. Fallback to raw os.environ check
        env_fallback_names = {
            "gemini": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
            "openai": ["OPENAI_API_KEY"],
            "resend": ["RESEND_API_KEY"],
            "msg91": ["MSG91_AUTH_KEY"],
            "whatsapp": ["WHATSAPP_API_TOKEN", "WHATSAPP_TOKEN"],
            "s3_access_key": ["AWS_ACCESS_KEY_ID", "S3_ACCESS_KEY_ID"],
            "s3_secret_key": ["AWS_SECRET_ACCESS_KEY", "S3_SECRET_ACCESS_KEY"],
            "jwt_secret": ["JWT_SECRET", "JWT_SECRET_KEY"],
            "redis": ["REDIS_URL"],
            "database": ["DATABASE_URL"],
        }

        for env_var in env_fallback_names.get(service_normalized, [service_normalized.upper()]):
            env_val = os.getenv(env_var)
            if env_val:
                return env_val.strip()

        return None

    def require_api_key(self, service_name: str) -> str:
        """
        Fetch an API key or raise ValueError if the key has not been configured.
        """
        key = self.get_api_key(service_name)
        if not key or not key.strip():
            raise ValueError(
                f"[EduCore Configuration Error] Required API key for '{service_name}' "
                f"is not set. Please define it in your .env or environment variables."
            )
        return key

    def has_api_key(self, service_name: str) -> bool:
        """
        Check if an API key is present and non-empty.
        """
        key = self.get_api_key(service_name)
        return bool(key and len(key.strip()) > 0)

    @staticmethod
    def mask_key(key: Optional[str]) -> str:
        """
        Mask a sensitive key for secure display in API responses or logs.
        e.g., 'AIzaSyDe...9A1x'
        """
        if not key:
            return "(not configured)"
        cleaned = key.strip()
        if len(cleaned) <= 8:
            return "••••••••"
        return f"{cleaned[:4]}••••••••{cleaned[-4:]}"

    def get_masked_api_key(self, service_name: str) -> str:
        """
        Fetch the masked version of a service's API key.
        """
        return self.mask_key(self.get_api_key(service_name))

    def list_services_status(self) -> Dict[str, Dict[str, Any]]:
        """
        Return the availability and masked preview of all registered external services.
        Safe for admin dashboards and health inspections.
        """
        services = [
            "gemini",
            "openai",
            "resend",
            "msg91",
            "whatsapp",
            "s3_access_key",
            "s3_secret_key",
            "jwt_secret",
            "redis",
            "database",
        ]
        status = {}
        for s in services:
            configured = self.has_api_key(s)
            status[s] = {
                "configured": configured,
                "preview": self.get_masked_api_key(s) if configured else None,
            }
        return status

    def set_runtime_override(self, service_name: str, key_value: str) -> None:
        """
        Dynamically override or store an API key in memory during runtime.
        """
        self._runtime_overrides[service_name.strip().lower()] = key_value.strip()

    def clear_runtime_override(self, service_name: str) -> None:
        """
        Remove a runtime override.
        """
        self._runtime_overrides.pop(service_name.strip().lower(), None)

    # --------------------------------------------------------------------------
    # Tenant & School Integration API Keys Utilities (e.g. CBSE sync, biometric)
    # --------------------------------------------------------------------------

    @staticmethod
    def generate_tenant_api_key(name: str, role: str = "admin") -> Dict[str, str]:
        """
        Generate a secure tenant integration API key.
        Format: edu_<4-char prefix>_live_<32-char random hex>
        Stores the SHA256 hash in database; gives raw_key to caller once.
        """
        prefix = f"edu_{secrets.token_hex(2)}"
        token = secrets.token_hex(16)
        raw_key = f"{prefix}_live_{token}"

        # Cryptographic hash for database storage
        key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

        return {
            "key_name": name,
            "role": role,
            "key_prefix": prefix,
            "raw_key": raw_key,
            "key_hash": key_hash,
        }

    @staticmethod
    def verify_tenant_api_key(raw_key: str, stored_hash: str) -> bool:
        """
        Verify an incoming raw API key against a stored SHA-256 hash using constant-time comparison.
        """
        if not raw_key or not stored_hash:
            return False
        computed_hash = hashlib.sha256(raw_key.strip().encode("utf-8")).hexdigest()
        return hmac.compare_digest(computed_hash, stored_hash.strip())


# Global singleton instance for fetching API keys across the backend application
api_key_manager = APIKeyManager()


# Top-level functional helpers for concise imports:
def get_api_key(service_name: str) -> Optional[str]:
    """Fetch an API key for the given service."""
    return api_key_manager.get_api_key(service_name)


def require_api_key(service_name: str) -> str:
    """Fetch an API key or raise an exception if missing."""
    return api_key_manager.require_api_key(service_name)


def get_masked_api_key(service_name: str) -> str:
    """Fetch a masked preview of the API key for safe display."""
    return api_key_manager.get_masked_api_key(service_name)


def has_api_key(service_name: str) -> bool:
    """Check if an API key is configured."""
    return api_key_manager.has_api_key(service_name)


def mask_key(key: Optional[str]) -> str:
    """Mask a sensitive key for secure display."""
    return APIKeyManager.mask_key(key)

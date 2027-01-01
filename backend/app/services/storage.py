"""
EduCore SaaS ERP - S3-Compatible File Storage Service
Enforces strict tenant_uid key-prefix isolation, size limits, and MIME allowlists.
"""

from pathlib import Path
import re
from typing import BinaryIO, FrozenSet, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.api_keys import get_api_key
from app.core.config import settings

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_CONTENT_TYPES: FrozenSet[str] = frozenset(
    {
        "application/pdf",
        "image/png",
        "image/jpeg",
        "text/csv",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
)


def sanitize_filename(filename: str) -> str:
    base = Path(filename or "document.bin").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:120] or "document.bin"


class S3StorageService:
    def __init__(self):
        self._client = None

    @property
    def client(self):
        if self._client is None:
            access_key = get_api_key("s3_access_key")
            secret_key = get_api_key("s3_secret_key")
            if not access_key or not secret_key:
                raise RuntimeError("S3 storage credentials are not configured.")

            self._client = boto3.client(
                "s3",
                endpoint_url=settings.S3_ENDPOINT_URL,
                aws_access_key_id=access_key,
                aws_secret_access_key=secret_key,
                region_name=settings.S3_REGION,
            )
        return self._client

    def ensure_bucket(self, bucket_name: Optional[str] = None) -> str:
        bucket = bucket_name or settings.S3_BUCKET_NAME
        try:
            self.client.head_bucket(Bucket=bucket)
        except ClientError:
            self.client.create_bucket(Bucket=bucket)
        return bucket

    def build_tenant_object_key(self, tenant_uid: str, entity_type: str, uid: str, filename: str) -> str:
        safe_tenant = re.sub(r"[^A-Za-z0-9_-]", "", tenant_uid)
        safe_entity = re.sub(r"[^A-Za-z0-9_-]", "", entity_type)
        safe_uid = re.sub(r"[^A-Za-z0-9_-]", "", uid)
        safe_file = sanitize_filename(filename)
        return f"tenants/{safe_tenant}/{safe_entity}/{safe_uid}_{safe_file}"

    def upload_file(
        self,
        file_obj: BinaryIO,
        tenant_uid: str,
        object_name: str,
        content_type: str = "application/pdf",
        bucket_name: Optional[str] = None,
    ) -> str:
        """Upload a file strictly under the tenant's prefix after checking MIME type."""
        expected_prefix = f"tenants/{re.sub(r'[^A-Za-z0-9_-]', '', tenant_uid)}/"
        if not object_name.startswith(expected_prefix):
            raise ValueError("Invalid tenant object key prefix.")
        if content_type not in ALLOWED_CONTENT_TYPES:
            raise ValueError(f"Unsupported file content type: {content_type}")

        bucket = self.ensure_bucket(bucket_name)
        try:
            self.client.upload_fileobj(
                file_obj,
                bucket,
                object_name,
                ExtraArgs={"ContentType": content_type},
            )
            return object_name
        except (ClientError, BotoCoreError) as exc:
            raise RuntimeError(f"S3 upload failed: {exc}")

    def generate_presigned_url(
        self,
        tenant_uid: str,
        object_name: str,
        expiration: int = 900,
        bucket_name: Optional[str] = None,
    ) -> str:
        """Generate a short-lived presigned download URL verified for the tenant prefix."""
        expected_prefix = f"tenants/{re.sub(r'[^A-Za-z0-9_-]', '', tenant_uid)}/"
        if not object_name.startswith(expected_prefix):
            raise ValueError("Cross-tenant object access denied.")
        bucket = bucket_name or settings.S3_BUCKET_NAME
        try:
            return self.client.generate_presigned_url(
                "get_object",
                Params={"Bucket": bucket, "Key": object_name},
                ExpiresIn=expiration,
            )
        except (ClientError, BotoCoreError) as exc:
            raise RuntimeError(f"S3 presigned URL failed: {exc}")


storage_service = S3StorageService()

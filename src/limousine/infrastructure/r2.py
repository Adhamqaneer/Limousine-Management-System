"""Private R2 attachment storage via the supported S3 API."""

import re
from contextlib import contextmanager
from shutil import copyfileobj
from tempfile import TemporaryFile

from limousine.infrastructure.attachments import AttachmentStore


class R2AttachmentStore(AttachmentStore):
    def __init__(
        self,
        settings,
    ):
        import boto3
        from botocore.config import Config
        from botocore.exceptions import BotoCoreError, ClientError

        if not re.fullmatch(r"[a-f0-9]{32}", settings.r2_account):
            raise ValueError("Set a valid Cloudflare account ID.")
        self.bucket = settings.r2_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=f"https://{settings.r2_account}.r2.cloudflarestorage.com",
            region_name="auto",
            aws_access_key_id=settings.r2_access_key,
            aws_secret_access_key=settings.r2_secret_key,
            config=Config(
                signature_version="s3v4",
                connect_timeout=5,
                read_timeout=30,
                retries={"mode": "standard", "total_max_attempts": 3},
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )
        self.errors = (BotoCoreError, ClientError)

    def _request(
        self,
        operation,
        **options,
    ):
        try:
            return operation(Bucket=self.bucket, **options)
        except self.errors as exc:
            code = getattr(exc, "response", {}).get("Error", {}).get("Code")
            if code in ("NoSuchKey", "NotFound", "404"):
                raise FileNotFoundError("Attachment not found.") from None
            raise OSError("Private object storage is unavailable.") from None

    def write_bytes(
        self,
        key,
        content,
    ):
        self._check_key(key)
        self._request(self.client.put_object, Key=key, Body=content, IfNoneMatch="*")

    @contextmanager
    def stream(
        self,
        key,
    ):
        self._check_key(key)
        body = self._request(self.client.get_object, Key=key)["Body"]
        try:
            yield body
        except self.errors:
            raise OSError("Private object storage is unavailable.") from None
        finally:
            body.close()

    @contextmanager
    def open(
        self,
        key,
    ):
        # Office document parsers need a seekable file.
        with TemporaryFile() as copy:
            with self.stream(key) as body:
                copyfileobj(body, copy, length=1024 * 1024)
            copy.seek(0)
            yield copy

    def delete(
        self,
        key,
    ):
        self._check_key(key)
        self._request(self.client.delete_object, Key=key)

    def is_empty(self):
        result = self._request(self.client.list_objects_v2, MaxKeys=1)
        return not result.get("Contents")

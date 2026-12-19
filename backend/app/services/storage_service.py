from pathlib import Path
import re
from typing import Any, Protocol
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status

from app.core.config import Settings

CHUNK_SIZE_BYTES = 1024 * 1024  # 1 MiB


class StorageService(Protocol):
    """Storage abstraction for video artifacts (local filesystem or S3)."""

    async def save_upload(self, file: UploadFile) -> dict[str, object]:
        """Validate and persist an uploaded video file."""
        ...

    def ensure_local_video(self, video_id: str, storage_path: str) -> Path:
        """Return a local filesystem path to the uploaded video for FFmpeg/OpenCV."""
        ...

    def sync_processed_dir(self, video_id: str, output_dir: Path) -> dict[str, str]:
        """Optionally persist processed artifacts and return {relative_path: remote_uri}."""
        ...


def _sanitize_filename(filename: str) -> str:
    base_name = Path(filename).name.strip()
    sanitized = re.sub(r"[^A-Za-z0-9._-]", "_", base_name)
    return sanitized or "video.mp4"


def _validate_upload_metadata(file: UploadFile, settings: Settings) -> tuple[str, str]:
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must include a filename.",
        )

    safe_name = _sanitize_filename(file.filename)
    extension = Path(safe_name).suffix.lower()
    allowed = {ext.lower() for ext in settings.allowed_video_extensions}
    if extension not in allowed:
        allowed_display = ", ".join(sorted(allowed))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported video extension '{extension}'. Allowed: {allowed_display}.",
        )

    content_type = (file.content_type or "application/octet-stream").lower()
    if not (
        content_type.startswith("video/")
        or content_type == "application/octet-stream"
    ):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported content type '{content_type}'. Expected a video MIME type.",
        )

    return safe_name, content_type


async def _stream_upload_to_path(
    file: UploadFile,
    target_path: Path,
    settings: Settings,
) -> int:
    total_bytes = 0
    max_bytes = settings.max_upload_bytes
    target_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        with target_path.open("wb") as out_file:
            while chunk := await file.read(CHUNK_SIZE_BYTES):
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=getattr(
                            status,
                            "HTTP_413_CONTENT_TOO_LARGE",
                            413,
                        ),
                        detail=f"Video exceeds maximum allowed size of {settings.max_upload_mb} MB.",
                    )
                out_file.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded video file is empty.",
            )
    except HTTPException:
        if target_path.exists():
            target_path.unlink(missing_ok=True)
        if target_path.parent.exists() and not any(target_path.parent.iterdir()):
            target_path.parent.rmdir()
        raise
    finally:
        await file.close()

    return total_bytes


class LocalStorageService:
    """Local filesystem storage adapter for zero-AWS local development."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._uploads_dir = settings.uploads_dir
        self._uploads_dir.mkdir(parents=True, exist_ok=True)

    async def save_upload(self, file: UploadFile) -> dict[str, object]:
        """Validate video upload and stream it to local storage."""
        safe_name, content_type = _validate_upload_metadata(file, self._settings)
        video_id = f"vid_{uuid4().hex[:12]}"
        target_path = self._uploads_dir / video_id / safe_name
        total_bytes = await _stream_upload_to_path(file, target_path, self._settings)

        return {
            "video_id": video_id,
            "filename": safe_name,
            "content_type": content_type,
            "size_bytes": total_bytes,
            "storage_path": str(target_path),
        }

    def ensure_local_video(self, video_id: str, storage_path: str) -> Path:
        _ = video_id
        return Path(storage_path)

    def sync_processed_dir(self, video_id: str, output_dir: Path) -> dict[str, str]:
        _ = (video_id, output_dir)
        return {}


class S3StorageService:
    """Optional Amazon S3 storage adapter with local working cache for FFmpeg/OpenCV."""

    def __init__(self, settings: Settings, *, s3_client: Any = None) -> None:
        self._settings = settings
        self._s3_client = s3_client
        self._cache_dir = settings.uploads_dir
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    def _get_client(self) -> Any:
        if not self._settings.s3_bucket_name:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="S3_BUCKET_NAME must be configured when STORAGE_BACKEND=s3.",
            )
        if self._s3_client is not None:
            return self._s3_client
        try:
            import boto3  # type: ignore[import-not-found]
        except ImportError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="boto3 is required when STORAGE_BACKEND=s3.",
            ) from exc
        return boto3.client("s3", region_name=self._settings.aws_region)

    async def save_upload(self, file: UploadFile) -> dict[str, object]:
        """Validate upload, write local cache for processing, and upload to S3."""
        safe_name, content_type = _validate_upload_metadata(file, self._settings)
        client = self._get_client()
        video_id = f"vid_{uuid4().hex[:12]}"
        local_path = self._cache_dir / video_id / safe_name
        total_bytes = await _stream_upload_to_path(file, local_path, self._settings)

        s3_key = f"uploads/{video_id}/{safe_name}"
        try:
            client.upload_file(
                str(local_path),
                self._settings.s3_bucket_name,
                s3_key,
                ExtraArgs={"ContentType": content_type},
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to upload video to S3: {exc}",
            ) from exc

        return {
            "video_id": video_id,
            "filename": safe_name,
            "content_type": content_type,
            "size_bytes": total_bytes,
            "storage_path": f"s3://{self._settings.s3_bucket_name}/{s3_key}",
        }

    def ensure_local_video(self, video_id: str, storage_path: str) -> Path:
        """Return cached local path or download from s3://bucket/key when needed."""
        if not storage_path.startswith("s3://"):
            return Path(storage_path)

        without_scheme = storage_path[len("s3://") :]
        bucket, _, key = without_scheme.partition("/")
        filename = Path(key).name or "video.mp4"
        local_path = self._cache_dir / video_id / filename
        if local_path.is_file():
            return local_path

        local_path.parent.mkdir(parents=True, exist_ok=True)
        client = self._get_client()
        client.download_file(bucket, key, str(local_path))
        return local_path

    def sync_processed_dir(self, video_id: str, output_dir: Path) -> dict[str, str]:
        """Upload extracted audio, sampled frames, and metadata.json to S3 and return URIs."""
        if not output_dir.is_dir():
            return {}
        client = self._get_client()
        uploaded_uris: dict[str, str] = {}
        for file_path in output_dir.rglob("*"):
            if file_path.is_file():
                rel = file_path.relative_to(output_dir).as_posix()
                s3_key = f"processed/{video_id}/{rel}"
                client.upload_file(
                    str(file_path),
                    self._settings.s3_bucket_name,
                    s3_key,
                )
                uploaded_uris[rel] = f"s3://{self._settings.s3_bucket_name}/{s3_key}"
        return uploaded_uris

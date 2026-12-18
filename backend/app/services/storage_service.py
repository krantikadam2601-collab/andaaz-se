from pathlib import Path
import re
from typing import Protocol
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status

from app.core.config import Settings

CHUNK_SIZE_BYTES = 1024 * 1024  # 1 MiB


class StorageService(Protocol):
    """Storage abstraction for video artifacts (local filesystem or S3)."""

    async def save_upload(self, file: UploadFile) -> dict[str, object]:
        """Validate and persist an uploaded video file."""
        ...


def _sanitize_filename(filename: str) -> str:
    base_name = Path(filename).name.strip()
    sanitized = re.sub(r"[^A-Za-z0-9._-]", "_", base_name)
    return sanitized or "video.mp4"


class LocalStorageService:
    """Local filesystem storage adapter for zero-AWS local development."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._uploads_dir = settings.uploads_dir
        self._uploads_dir.mkdir(parents=True, exist_ok=True)

    def _validate_metadata(self, file: UploadFile) -> tuple[str, str]:
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file must include a filename.",
            )

        safe_name = _sanitize_filename(file.filename)
        extension = Path(safe_name).suffix.lower()
        allowed = {ext.lower() for ext in self._settings.allowed_video_extensions}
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

    async def save_upload(self, file: UploadFile) -> dict[str, object]:
        """Validate video upload and stream it to local storage."""
        safe_name, content_type = self._validate_metadata(file)
        video_id = f"vid_{uuid4().hex[:12]}"
        target_dir = self._uploads_dir / video_id
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / safe_name

        total_bytes = 0
        max_bytes = self._settings.max_upload_bytes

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
                            detail=f"Video exceeds maximum allowed size of {self._settings.max_upload_mb} MB.",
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
            if target_dir.exists() and not any(target_dir.iterdir()):
                target_dir.rmdir()
            raise
        finally:
            await file.close()

        return {
            "video_id": video_id,
            "filename": safe_name,
            "content_type": content_type,
            "size_bytes": total_bytes,
            "storage_path": str(target_path),
        }

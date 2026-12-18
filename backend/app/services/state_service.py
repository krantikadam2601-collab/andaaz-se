from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Protocol

from app.core.config import Settings
from app.models.common import VideoProcessingResult, VideoStatus
from app.models.transcript import TranscriptResponse


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class StateService(Protocol):
    """Persistence abstraction for video status and transcripts (local JSON or DynamoDB)."""

    def create_record(
        self,
        *,
        video_id: str,
        filename: str,
        title: str,
        content_type: str,
        size_bytes: int,
        language_code: str,
        storage_path: str,
    ) -> dict[str, Any]: ...

    def get_record(self, video_id: str) -> dict[str, Any] | None: ...

    def update_status(
        self,
        video_id: str,
        *,
        status: VideoStatus,
        progress_stage: str,
        error: str | None = None,
        is_placeholder: bool | None = None,
    ) -> dict[str, Any]: ...

    def save_transcript(self, video_id: str, transcript: TranscriptResponse) -> None: ...

    def save_processing_result(
        self, video_id: str, result: VideoProcessingResult
    ) -> dict[str, Any]: ...

    def get_transcript(self, video_id: str) -> TranscriptResponse | None: ...


class LocalStateService:
    """Local JSON-backed repository for zero-AWS development and testing."""

    def __init__(self, settings: Settings) -> None:
        self._state_dir: Path = settings.state_dir
        self._state_dir.mkdir(parents=True, exist_ok=True)

    def _record_path(self, video_id: str) -> Path:
        return self._state_dir / f"{video_id}.json"

    def _transcript_path(self, video_id: str) -> Path:
        return self._state_dir / f"{video_id}.transcript.json"

    def create_record(
        self,
        *,
        video_id: str,
        filename: str,
        title: str,
        content_type: str,
        size_bytes: int,
        language_code: str,
        storage_path: str,
    ) -> dict[str, Any]:
        now = utc_now().isoformat()
        record = {
            "video_id": video_id,
            "filename": filename,
            "title": title,
            "content_type": content_type,
            "size_bytes": size_bytes,
            "language_code": language_code,
            "storage_path": storage_path,
            "status": VideoStatus.UPLOADED.value,
            "progress_stage": "uploaded",
            "is_placeholder": True,
            "error": None,
            "created_at": now,
            "updated_at": now,
        }
        self._record_path(video_id).write_text(json.dumps(record, indent=2), encoding="utf-8")
        return record

    def get_record(self, video_id: str) -> dict[str, Any] | None:
        path = self._record_path(video_id)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def update_status(
        self,
        video_id: str,
        *,
        status: VideoStatus,
        progress_stage: str,
        error: str | None = None,
        is_placeholder: bool | None = None,
    ) -> dict[str, Any]:
        record = self.get_record(video_id)
        if record is None:
            raise KeyError(f"Video record '{video_id}' not found.")

        record["status"] = status.value
        record["progress_stage"] = progress_stage
        record["error"] = error
        if is_placeholder is not None:
            record["is_placeholder"] = is_placeholder
        record["updated_at"] = utc_now().isoformat()
        self._record_path(video_id).write_text(json.dumps(record, indent=2), encoding="utf-8")
        return record

    def save_transcript(self, video_id: str, transcript: TranscriptResponse) -> None:
        self._transcript_path(video_id).write_text(
            transcript.model_dump_json(indent=2),
            encoding="utf-8",
        )

    def save_processing_result(
        self, video_id: str, result: VideoProcessingResult
    ) -> dict[str, Any]:
        record = self.get_record(video_id)
        if record is None:
            raise KeyError(f"Video record '{video_id}' not found.")

        record["output_dir"] = result.output_dir
        record["metadata"] = result.metadata.model_dump()
        record["sampled_frames"] = [frame.model_dump() for frame in result.frames]
        record["updated_at"] = utc_now().isoformat()
        self._record_path(video_id).write_text(json.dumps(record, indent=2), encoding="utf-8")
        return record

    def get_transcript(self, video_id: str) -> TranscriptResponse | None:
        path = self._transcript_path(video_id)
        if not path.exists():
            return None
        return TranscriptResponse.model_validate_json(path.read_text(encoding="utf-8"))

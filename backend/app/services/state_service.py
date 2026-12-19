from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
from typing import Any, Protocol

from fastapi import HTTPException, status

from app.core.config import Settings
from app.models.common import VideoProcessingResult, VideoStatus
from app.models.transcript import TranscriptResponse


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def _to_dynamo_value(value: Any) -> Any:
    """Convert floats recursively to Decimal for DynamoDB compatibility."""
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_dynamo_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_dynamo_value(v) for v in value]
    return value


def _from_dynamo_value(value: Any) -> Any:
    """Convert DynamoDB Decimal values back to int/float cleanly."""
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, dict):
        return {k: _from_dynamo_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamo_value(v) for v in value]
    return value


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


class DynamoStateService:
    """Optional Amazon DynamoDB-backed repository for video status and transcripts."""

    def __init__(self, settings: Settings, *, table: Any = None) -> None:
        self._settings = settings
        self._table = table

    def _get_table(self) -> Any:
        if not self._settings.dynamodb_table_name:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="DYNAMODB_TABLE_NAME must be configured when REPO_BACKEND=dynamodb.",
            )
        if self._table is not None:
            return self._table
        try:
            import boto3  # type: ignore[import-not-found]
        except ImportError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="boto3 is required when REPO_BACKEND=dynamodb.",
            ) from exc
        resource = boto3.resource("dynamodb", region_name=self._settings.aws_region)
        return resource.Table(self._settings.dynamodb_table_name)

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
        record: dict[str, Any] = {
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
        self._get_table().put_item(Item=_to_dynamo_value(record))
        return record

    def get_record(self, video_id: str) -> dict[str, Any] | None:
        resp = self._get_table().get_item(Key={"video_id": video_id})
        item = resp.get("Item")
        if not item:
            return None
        return _from_dynamo_value(item)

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
        self._get_table().put_item(Item=_to_dynamo_value(record))
        return record

    def save_transcript(self, video_id: str, transcript: TranscriptResponse) -> None:
        record = self.get_record(video_id)
        if record is None:
            raise KeyError(f"Video record '{video_id}' not found.")
        record["transcript_json"] = transcript.model_dump_json()
        record["updated_at"] = utc_now().isoformat()
        self._get_table().put_item(Item=_to_dynamo_value(record))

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
        self._get_table().put_item(Item=_to_dynamo_value(record))
        return record

    def get_transcript(self, video_id: str) -> TranscriptResponse | None:
        record = self.get_record(video_id)
        if not record or not record.get("transcript_json"):
            return None
        return TranscriptResponse.model_validate_json(str(record["transcript_json"]))

from datetime import datetime

from pydantic import BaseModel

from app.models.common import VideoStatus


class UploadResponse(BaseModel):
    """Response schema for POST /upload."""

    video_id: str
    filename: str
    title: str
    content_type: str
    size_bytes: int
    language_code: str
    status: VideoStatus
    created_at: datetime


class ProcessResponse(BaseModel):
    """Response schema for POST /process/{video_id}."""

    video_id: str
    status: VideoStatus
    progress_stage: str
    is_placeholder: bool = True
    message: str
    updated_at: datetime


class StatusResponse(BaseModel):
    """Response schema for GET /status/{video_id}."""

    video_id: str
    title: str
    filename: str
    status: VideoStatus
    progress_stage: str
    is_placeholder: bool = True
    error: str | None = None
    created_at: datetime
    updated_at: datetime

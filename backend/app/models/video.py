from datetime import datetime

from pydantic import BaseModel, Field

from app.models.common import SampledFrame, VideoMetadata, VideoStatus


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
    output_dir: str | None = None
    metadata: VideoMetadata | None = None
    frame_count_sampled: int = 0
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
    output_dir: str | None = None
    metadata: VideoMetadata | None = None
    sampled_frames: list[SampledFrame] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

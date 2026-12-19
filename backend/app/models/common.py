from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class VideoStatus(str, Enum):
    """Lifecycle states for an uploaded video job."""

    UPLOADED = "uploaded"
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    INCOMPLETE = "incomplete"
    FAILED = "failed"


class AdapterStatus(BaseModel):
    """Active backend adapter modes (local/mock vs AWS)."""

    storage: str
    repository: str
    transcribe: str
    bedrock: str


class HealthResponse(BaseModel):
    """Response schema for GET /health."""

    status: Literal["ok"] = "ok"
    service: str
    version: str
    environment: str
    mode: str
    adapters: AdapterStatus


class VisualEvidence(BaseModel):
    """Timestamped visual cue supporting an enriched interpretation."""

    timestamp: float = Field(ge=0.0, description="Timestamp in seconds within the video.")
    frame_id: str
    category: Literal["object", "gesture", "action", "scene", "text"]
    observation: str


class SampledFrame(BaseModel):
    """Metadata for a single sampled video frame stored locally."""

    frame_id: str
    frame_index: int = Field(ge=0)
    timestamp: float = Field(ge=0.0, description="Timestamp in seconds.")
    file_path: str


class VideoMetadata(BaseModel):
    """Extracted technical metadata for a processed video."""

    duration_seconds: float = Field(ge=0.0)
    fps: float = Field(gt=0.0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    frame_count: int = Field(ge=0)
    has_audio: bool
    audio_path: str | None = None
    audio_sample_rate: int | None = None


class VideoProcessingResult(BaseModel):
    """Combined output from local FFmpeg + OpenCV video processing."""

    video_id: str
    output_dir: str
    metadata: VideoMetadata
    frames: list[SampledFrame] = Field(default_factory=list)

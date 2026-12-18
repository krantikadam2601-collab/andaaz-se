from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class VideoStatus(str, Enum):
    """Lifecycle states for an uploaded video job."""

    UPLOADED = "uploaded"
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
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

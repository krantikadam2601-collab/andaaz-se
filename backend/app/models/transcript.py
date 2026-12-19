from datetime import datetime

from pydantic import BaseModel, Field

from app.models.common import AdapterStatus, VideoStatus, VisualEvidence


class FrameAnalysis(BaseModel):
    """Visual analysis of a single sampled video frame."""

    frame_id: str
    timestamp: float = Field(ge=0.0)
    objects: list[str] = Field(default_factory=list)
    gestures: list[str] = Field(default_factory=list)
    actions: list[str] = Field(default_factory=list)
    scene_summary: str
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class SpokenSegment(BaseModel):
    """Verbatim spoken segment from speech-to-text (never altered)."""

    segment_id: str
    start_time: float = Field(ge=0.0)
    end_time: float = Field(ge=0.0)
    text: str
    speaker_label: str | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class SpokenTranscript(BaseModel):
    """Immutable speech-only transcript."""

    language_code: str
    full_text: str
    segments: list[SpokenSegment]


class EnrichedInterpretation(BaseModel):
    """Separate context-enriched interpretation backed by visual evidence."""

    interpretation_id: str
    spoken_segment_id: str
    start_time: float = Field(ge=0.0)
    end_time: float = Field(ge=0.0)
    original_text: str
    enriched_text: str
    context_added: bool
    detected_action: str | None = None
    referenced_object: str | None = None
    visual_evidence: list[VisualEvidence] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    uncertainty: str | None = None


class TranscriptResponse(BaseModel):
    """Response schema for GET /transcript/{video_id}."""

    video_id: str
    title: str
    status: VideoStatus
    pipeline_status: str = "completed"
    is_placeholder: bool = True
    language_code: str
    generated_at: datetime
    adapters: AdapterStatus | None = None
    frame_analyses: list[FrameAnalysis] = Field(default_factory=list)
    spoken_transcript: SpokenTranscript
    enriched_interpretations: list[EnrichedInterpretation]

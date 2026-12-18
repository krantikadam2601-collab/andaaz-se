from datetime import datetime

from pydantic import BaseModel, Field

from app.models.common import VideoStatus, VisualEvidence


class SpokenSegment(BaseModel):
    """Verbatim spoken segment from speech-to-text (never altered)."""

    segment_id: str
    start_time: float = Field(ge=0.0)
    end_time: float = Field(ge=0.0)
    text: str
    speaker_label: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)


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
    visual_evidence: list[VisualEvidence] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    uncertainty: str | None = None


class TranscriptResponse(BaseModel):
    """Response schema for GET /transcript/{video_id}."""

    video_id: str
    title: str
    status: VideoStatus
    is_placeholder: bool = True
    language_code: str
    generated_at: datetime
    spoken_transcript: SpokenTranscript
    enriched_interpretations: list[EnrichedInterpretation]

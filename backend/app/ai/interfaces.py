from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, Field

from app.models.common import SampledFrame
from app.models.transcript import (
    EnrichedInterpretation,
    FrameAnalysis,
    SpokenSegment,
    SpokenTranscript,
)


class AlignedSegmentWindow(BaseModel):
    """A verbatim spoken segment paired with nearby timestamped video frames."""

    segment: SpokenSegment
    aligned_frames: list[SampledFrame] = Field(default_factory=list)


class AIAnalysisResult(BaseModel):
    """Combined output from speech transcription and multimodal vision reasoning."""

    spoken_transcript: SpokenTranscript
    frame_analyses: list[FrameAnalysis] = Field(default_factory=list)
    enriched_interpretations: list[EnrichedInterpretation] = Field(default_factory=list)
    is_placeholder: bool = True


class Transcriber(Protocol):
    """Speech-to-text adapter contract (local mock or Amazon Transcribe)."""

    def transcribe(
        self,
        audio_path: Path | None,
        *,
        video_id: str,
        language_code: str,
        duration_seconds: float,
    ) -> SpokenTranscript:
        """Transcribe audio into immutable timestamped spoken segments."""
        ...


class VisionReasoner(Protocol):
    """Multimodal vision adapter contract (local mock or Amazon Bedrock)."""

    def analyze_and_enrich(
        self,
        *,
        frames: list[SampledFrame],
        aligned_windows: list[AlignedSegmentWindow],
    ) -> tuple[list[FrameAnalysis], list[EnrichedInterpretation]]:
        """Analyze sampled frames and enrich spoken segments with visual context."""
        ...

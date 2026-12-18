from pathlib import Path

from app.ai.aligner import align_frames_to_segments
from app.ai.interfaces import AIAnalysisResult, Transcriber, VisionReasoner
from app.models.common import SampledFrame


class AIAnalysisPipeline:
    """Coordinates speech transcription, timestamp alignment, and vision reasoning."""

    def __init__(
        self,
        *,
        transcriber: Transcriber,
        vision_reasoner: VisionReasoner,
        alignment_window_seconds: float = 2.0,
        is_placeholder: bool = True,
    ) -> None:
        self._transcriber = transcriber
        self._vision_reasoner = vision_reasoner
        self._alignment_window_seconds = alignment_window_seconds
        self._is_placeholder = is_placeholder

    def transcribe(
        self,
        audio_path: Path | None,
        *,
        video_id: str,
        language_code: str,
        duration_seconds: float,
    ):
        """Run configured speech-to-text adapter."""
        return self._transcriber.transcribe(
            audio_path,
            video_id=video_id,
            language_code=language_code,
            duration_seconds=duration_seconds,
        )

    def reason(
        self,
        *,
        spoken_transcript,
        frames: list[SampledFrame],
    ) -> AIAnalysisResult:
        """Align sampled frames with spoken segments and enrich with visual context."""
        aligned_windows = align_frames_to_segments(
            spoken_transcript.segments,
            frames,
            window_seconds=self._alignment_window_seconds,
        )
        frame_analyses, enriched = self._vision_reasoner.analyze_and_enrich(
            frames=frames,
            aligned_windows=aligned_windows,
        )
        return AIAnalysisResult(
            spoken_transcript=spoken_transcript,
            frame_analyses=frame_analyses,
            enriched_interpretations=enriched,
            is_placeholder=self._is_placeholder,
        )

    def run(
        self,
        *,
        video_id: str,
        audio_path: Path | None,
        language_code: str,
        duration_seconds: float,
        frames: list[SampledFrame],
    ) -> AIAnalysisResult:
        """Run full speech transcription and multimodal vision enrichment."""
        spoken_transcript = self.transcribe(
            audio_path,
            video_id=video_id,
            language_code=language_code,
            duration_seconds=duration_seconds,
        )
        return self.reason(spoken_transcript=spoken_transcript, frames=frames)

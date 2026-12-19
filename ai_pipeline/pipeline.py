"""End-to-end multimodal AI pipeline orchestrator and CLI entry point.

Designed to be called cleanly from the backend with:
- video_id
- audio_path OR pre-extracted transcript_segments
- sampled_frames (with timestamps) OR pre-computed visual_observations

Returns the exact agreed shared JSON output contract.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .alignment import align_segments_with_observations
from .configuration import PipelineConfig
from .exceptions import TranscriptionError, ValidationError, VisionAnalysisError
from .interpretation import InterpretationAdapter, create_interpreter
from .schemas import (
    OutputSegment,
    PipelineOutput,
    SampledFrame,
    TranscriptSegment,
    VisualObservation,
    validate_output_contract,
)
from .transcription_adapter import TranscriptionAdapter, create_transcription_adapter
from .vision_adapter import VisionAdapter, create_vision_adapter


class AndaazSePipeline:
    """Coordinates transcription, vision understanding, alignment, and interpretation."""

    def __init__(
        self,
        config: PipelineConfig | None = None,
        *,
        transcription_adapter: TranscriptionAdapter | None = None,
        vision_adapter: VisionAdapter | None = None,
        interpreter: InterpretationAdapter | None = None,
    ) -> None:
        self.config = config or PipelineConfig.from_env()
        self.transcription_adapter = transcription_adapter or create_transcription_adapter(
            self.config
        )
        self.vision_adapter = vision_adapter or create_vision_adapter(self.config)
        self.interpreter = interpreter or create_interpreter(self.config)

    def run(
        self,
        *,
        video_id: str,
        audio_path: str | Path | None = None,
        transcript_segments: list[TranscriptSegment] | None = None,
        sampled_frames: list[SampledFrame] | None = None,
        visual_observations: list[VisualObservation] | None = None,
        language_code: str | None = None,
    ) -> PipelineOutput:
        """Execute the multimodal pipeline and return a validated PipelineOutput."""
        if not video_id or not isinstance(video_id, str) or not video_id.strip():
            raise ValidationError("video_id must be a non-empty string.")
        clean_video_id = video_id.strip()

        # 1. Obtain and validate speech transcript segments
        try:
            if transcript_segments is not None:
                segments = list(transcript_segments)
            else:
                segments = self.transcription_adapter.transcribe(
                    audio_path,
                    video_id=clean_video_id,
                    language_code=language_code or self.config.language_code,
                )
            for seg in segments:
                seg.validate()
        except TranscriptionError:
            return self._build_validated_output(clean_video_id, "failed", [])

        if not segments:
            return self._build_validated_output(clean_video_id, "failed", [])

        # 2. Obtain and validate visual observations from backend-provided frames
        vision_failed_note: str | None = None
        observations: list[VisualObservation] = []
        try:
            if visual_observations is not None:
                observations = list(visual_observations)
            elif sampled_frames is not None:
                for frame in sampled_frames:
                    frame.validate()
                observations = self.vision_adapter.analyze_frames(
                    sampled_frames,
                    video_id=clean_video_id,
                )
            elif self.vision_adapter.provider_name == "mock":
                observations = self.vision_adapter.analyze_frames(
                    [],
                    video_id=clean_video_id,
                )
            for obs in observations:
                obs.validate()
        except VisionAnalysisError as exc:
            # Preserve exact spoken transcript honestly if vision fails
            observations = []
            vision_failed_note = f"Visual analysis unavailable: {exc}"

        # 3. Cross-modal temporal & semantic alignment
        aligned = align_segments_with_observations(
            segments,
            observations,
            overlap_buffer_seconds=self.config.alignment_overlap_buffer_seconds,
            max_gap_seconds=self.config.alignment_max_gap_seconds,
            min_relevance_score=self.config.alignment_min_relevance_score,
        )

        # 4. Contextual interpretation (preserving verbatim speech)
        output_segments = self.interpreter.interpret(aligned)

        # Attach vision failure note without discarding verbatim speech
        if vision_failed_note:
            output_segments = [
                OutputSegment(
                    timestamp_start=s.timestamp_start,
                    timestamp_end=s.timestamp_end,
                    original_speech=s.original_speech,
                    detected_action=s.detected_action,
                    referenced_object=s.referenced_object,
                    enriched_interpretation=s.enriched_interpretation,
                    visual_evidence=s.visual_evidence,
                    confidence=s.confidence,
                    uncertainty=(
                        f"{s.uncertainty} {vision_failed_note}".strip()
                        if s.uncertainty
                        else vision_failed_note
                    ),
                )
                for s in output_segments
            ]

        status = "incomplete" if vision_failed_note else "completed"
        return self._build_validated_output(clean_video_id, status, output_segments)

    def run_as_dict(self, **kwargs: Any) -> dict[str, Any]:
        """Run the pipeline and return the JSON-serializable shared contract dict."""
        return self.run(**kwargs).to_dict()

    @staticmethod
    def _build_validated_output(
        video_id: str,
        status: str,
        segments: list[OutputSegment],
    ) -> PipelineOutput:
        result = PipelineOutput(video_id=video_id, status=status, segments=segments)
        errors = validate_output_contract(result.to_dict())
        if errors:
            raise ValidationError(f"Pipeline output violated shared contract: {'; '.join(errors)}")
        return result


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for running the pipeline locally in mock or env mode."""
    parser = argparse.ArgumentParser(
        description="Run the Andaaz Se multimodal AI pipeline."
    )
    parser.add_argument(
        "--mode",
        choices=("mock", "env"),
        default="mock",
        help="Use credential-free mock adapters ('mock') or environment configuration ('env').",
    )
    parser.add_argument(
        "--video-id",
        default="video_001",
        help="Identifier for the video being analysed.",
    )
    parser.add_argument(
        "--audio",
        default=None,
        help="Optional local audio path or s3:// URI (required in real AWS Transcribe mode).",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Optional file path to write the resulting JSON contract.",
    )
    args = parser.parse_args(argv)

    config = PipelineConfig.mock() if args.mode == "mock" else PipelineConfig.from_env()
    pipeline = AndaazSePipeline(config=config)

    output = pipeline.run_as_dict(
        video_id=args.video_id,
        audio_path=args.audio,
    )
    formatted = json.dumps(output, indent=2)

    if args.output:
        Path(args.output).write_text(formatted + "\n", encoding="utf-8")
        print(f"Wrote pipeline output to {args.output}")
    else:
        print(formatted)
    return 0


if __name__ == "__main__":
    sys.exit(main())

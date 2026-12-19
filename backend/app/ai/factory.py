"""Factory and mapping bridge between backend FastAPI models and AndaazSePipeline."""

from __future__ import annotations

from datetime import datetime
from typing import Callable

from app.ai.configuration import PipelineConfig
from app.ai.pipeline import AndaazSePipeline, DetailedPipelineResult
from app.ai.schemas import SampledFrame as PipelineSampledFrame
from app.ai.schemas import VisualObservation
from app.core.config import Settings
from app.models.common import AdapterStatus, VideoProcessingResult, VideoStatus, VisualEvidence
from app.models.transcript import (
    EnrichedInterpretation,
    FrameAnalysis,
    SpokenSegment,
    SpokenTranscript,
    TranscriptResponse,
)


def build_pipeline_config(settings: Settings, *, language_code: str | None = None) -> PipelineConfig:
    """Create a validated PipelineConfig from backend Settings."""
    return PipelineConfig.from_settings(settings, language_code=language_code)


def build_ai_pipeline(settings: Settings, *, language_code: str | None = None) -> AndaazSePipeline:
    """Instantiate AndaazSePipeline configured from backend Settings."""
    config = build_pipeline_config(settings, language_code=language_code)
    return AndaazSePipeline(config=config)


def to_pipeline_frames(video_result: VideoProcessingResult) -> list[PipelineSampledFrame]:
    """Convert backend OpenCV SampledFrame models into AI pipeline SampledFrame inputs."""
    return [
        PipelineSampledFrame(
            frame_reference=frame.frame_id,
            timestamp=frame.timestamp,
            image_path=frame.file_path,
            media_type="image/jpeg",
        )
        for frame in video_result.frames
    ]


def _infer_evidence_category(obs: VisualObservation | None) -> str:
    if obs is None:
        return "scene"
    if obs.action:
        return "action"
    if obs.gestures:
        return "gesture"
    if obs.objects:
        return "object"
    return "scene"


def to_transcript_response(
    *,
    video_id: str,
    title: str,
    language_code: str,
    generated_at: datetime,
    settings: Settings,
    detailed: DetailedPipelineResult,
) -> TranscriptResponse:
    """Map DetailedPipelineResult to the public FastAPI TranscriptResponse schema."""
    obs_by_frame = {obs.frame_reference: obs for obs in detailed.visual_observations}

    frame_analyses = [
        FrameAnalysis(
            frame_id=obs.frame_reference,
            timestamp=obs.timestamp,
            objects=list(obs.objects),
            gestures=list(obs.gestures),
            actions=[obs.action] if obs.action else [],
            scene_summary=(
                obs.raw_observation
                or obs.action
                or obs.uncertainty_note
                or "No clear visual summary available."
            ),
            confidence=obs.confidence,
        )
        for obs in detailed.visual_observations
    ]

    spoken_segments = [
        SpokenSegment(
            segment_id=f"seg_{idx:03d}",
            start_time=seg.timestamp_start if seg.timestamp_start is not None else 0.0,
            end_time=(
                seg.timestamp_end
                if seg.timestamp_end is not None
                else (seg.timestamp_start if seg.timestamp_start is not None else 0.0)
            ),
            text=seg.text,
            speaker_label=seg.speaker_label,
            confidence=seg.confidence,
        )
        for idx, seg in enumerate(detailed.transcript_segments, start=1)
    ]

    enrichments: list[EnrichedInterpretation] = []
    any_mock_vision = any(o.is_mock for o in detailed.visual_observations)
    for idx, (raw_seg, spoken_seg, out_seg) in enumerate(
        zip(detailed.transcript_segments, spoken_segments, detailed.output.segments, strict=True),
        start=1,
    ):
        evidence_list: list[VisualEvidence] = []
        if out_seg.visual_evidence is not None:
            matched_obs = obs_by_frame.get(out_seg.visual_evidence.frame_reference)
            observation_text = (
                (matched_obs.raw_observation or matched_obs.action)
                if matched_obs is not None
                else out_seg.detected_action
            ) or "Aligned visual frame evidence."
            evidence_list.append(
                VisualEvidence(
                    timestamp=out_seg.visual_evidence.timestamp,
                    frame_id=out_seg.visual_evidence.frame_reference,
                    category=_infer_evidence_category(matched_obs),
                    observation=observation_text,
                )
            )

        context_added = (
            out_seg.enriched_interpretation is not None
            and out_seg.enriched_interpretation != out_seg.original_speech
        )
        enriched_text = (
            out_seg.enriched_interpretation
            if out_seg.enriched_interpretation is not None
            else out_seg.original_speech
        )
        uncertainty = out_seg.uncertainty
        if not uncertainty and (raw_seg.is_mock or any_mock_vision):
            uncertainty = (
                "Mock mode placeholder: actual audio and video were not analyzed. "
                "Set AI_MODE=aws for real Amazon Transcribe and Amazon Bedrock Nova inference."
            )

        enrichments.append(
            EnrichedInterpretation(
                interpretation_id=f"interp_{idx:03d}",
                spoken_segment_id=spoken_seg.segment_id,
                start_time=spoken_seg.start_time,
                end_time=spoken_seg.end_time,
                # Always preserve verbatim speech untouched
                original_text=spoken_seg.text,
                enriched_text=enriched_text,
                context_added=context_added,
                detected_action=out_seg.detected_action,
                referenced_object=out_seg.referenced_object,
                visual_evidence=evidence_list,
                confidence=out_seg.confidence,
                uncertainty=uncertainty,
            )
        )

    has_mock_output = any(s.is_mock for s in detailed.transcript_segments) or any(
        o.is_mock for o in detailed.visual_observations
    )
    is_mock_mode = (
        settings.transcribe_backend == "mock"
        or settings.bedrock_backend == "mock"
        or has_mock_output
    )

    transcript_status = (
        VideoStatus.INCOMPLETE
        if detailed.output.status == "incomplete"
        else VideoStatus.COMPLETED
    )

    return TranscriptResponse(
        video_id=video_id,
        title=title,
        status=transcript_status,
        pipeline_status=detailed.output.status,
        is_placeholder=is_mock_mode,
        language_code=language_code,
        generated_at=generated_at,
        adapters=AdapterStatus(
            storage=settings.storage_backend,
            repository=settings.repo_backend,
            transcribe=settings.transcribe_backend,
            bedrock=settings.bedrock_backend,
        ),
        frame_analyses=frame_analyses,
        spoken_transcript=SpokenTranscript(
            language_code=language_code,
            full_text=" ".join(seg.text for seg in spoken_segments),
            segments=spoken_segments,
        ),
        enriched_interpretations=enrichments,
    )


def run_video_ai_analysis(
    *,
    pipeline: AndaazSePipeline,
    video_id: str,
    video_result: VideoProcessingResult,
    language_code: str,
    audio_uri: str | None = None,
    frame_sample_interval_seconds: float | None = None,
    stage_callback: Callable[[str], None] | None = None,
) -> DetailedPipelineResult:
    """Run AndaazSePipeline on extracted local audio (or reused S3 URI) and OpenCV frames."""
    return pipeline.run_detailed(
        video_id=video_id,
        audio_path=audio_uri or video_result.metadata.audio_path,
        sampled_frames=to_pipeline_frames(video_result),
        language_code=language_code,
        duration_seconds=video_result.metadata.duration_seconds,
        frame_sample_interval_seconds=frame_sample_interval_seconds,
        stage_callback=stage_callback,
    )

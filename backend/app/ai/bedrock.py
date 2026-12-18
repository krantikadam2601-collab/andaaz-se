import json
from pathlib import Path
import re
from typing import Any

import cv2

from app.ai.exceptions import AIConfigurationError, VisionReasoningError
from app.ai.interfaces import AlignedSegmentWindow
from app.core.config import Settings
from app.models.common import SampledFrame, VisualEvidence
from app.models.transcript import EnrichedInterpretation, FrameAnalysis, SpokenSegment


def _inspect_frame_image(frame: SampledFrame) -> str:
    """Read local sampled frame for basic resolution/luminance metadata when available."""
    path = Path(frame.file_path)
    if not path.is_file():
        return "frame file unavailable"
    img = cv2.imread(str(path))
    if img is None:
        return "unreadable image"
    height, width = img.shape[:2]
    mean_luma = float(img.mean())
    lighting = "bright" if mean_luma >= 140 else ("dim" if mean_luma < 65 else "balanced")
    return f"{width}x{height} ({lighting} lighting)"


class MockBedrockVisionAdapter:
    """Deterministic local multimodal vision adapter (no AWS credentials required)."""

    def analyze_and_enrich(
        self,
        *,
        frames: list[SampledFrame],
        aligned_windows: list[AlignedSegmentWindow],
    ) -> tuple[list[FrameAnalysis], list[EnrichedInterpretation]]:
        frame_analyses = self._analyze_frames(frames)
        frame_map = {analysis.frame_id: analysis for analysis in frame_analyses}
        interpretations = [
            self._enrich_window(idx, window, frame_map)
            for idx, window in enumerate(aligned_windows, start=1)
        ]
        return frame_analyses, interpretations

    def _analyze_frames(self, frames: list[SampledFrame]) -> list[FrameAnalysis]:
        analyses: list[FrameAnalysis] = []
        for idx, frame in enumerate(frames):
            img_info = _inspect_frame_image(frame)
            if idx % 3 == 0:
                analyses.append(
                    FrameAnalysis(
                        frame_id=frame.frame_id,
                        timestamp=frame.timestamp,
                        objects=["sugar jar", "spoon", "mixing bowl"],
                        gestures=["scooping motion"],
                        actions=["spooning sugar into mixing bowl"],
                        scene_summary=(
                            f"[Mock Vision] Kitchen counter scene ({img_info}); "
                            "person adding white granular sugar into a bowl."
                        ),
                        confidence=0.89,
                    )
                )
            elif idx % 3 == 1:
                analyses.append(
                    FrameAnalysis(
                        frame_id=frame.frame_id,
                        timestamp=frame.timestamp,
                        objects=["mixing bowl"],
                        gestures=["pointing off-camera"],
                        actions=["gesturing toward off-frame area"],
                        scene_summary=(
                            f"[Mock Vision] Countertop scene ({img_info}); "
                            "hand points outside the visible camera frame."
                        ),
                        confidence=0.45,
                    )
                )
            else:
                analyses.append(
                    FrameAnalysis(
                        frame_id=frame.frame_id,
                        timestamp=frame.timestamp,
                        objects=["wooden spoon", "mixing bowl"],
                        gestures=["circular stirring"],
                        actions=["stirring ingredients in bowl"],
                        scene_summary=(
                            f"[Mock Vision] Kitchen counter scene ({img_info}); "
                            "stirring mixture in the bowl."
                        ),
                        confidence=0.86,
                    )
                )
        return analyses

    def _enrich_window(
        self,
        index: int,
        window: AlignedSegmentWindow,
        frame_map: dict[str, FrameAnalysis],
    ) -> EnrichedInterpretation:
        segment = window.segment
        interp_id = f"interp_{index:03d}"

        if not window.aligned_frames:
            return EnrichedInterpretation(
                interpretation_id=interp_id,
                spoken_segment_id=segment.segment_id,
                start_time=segment.start_time,
                end_time=segment.end_time,
                original_text=segment.text,
                enriched_text=segment.text,
                context_added=False,
                visual_evidence=[],
                confidence=0.35,
                uncertainty=(
                    "No sampled video frames align within the segment window; "
                    "literal spoken phrasing preserved."
                ),
            )

        lowered = segment.text.lower()
        primary_frame = window.aligned_frames[0]
        analysis = frame_map.get(primary_frame.frame_id)

        if "add a little more" in lowered:
            target_frame = window.aligned_frames[0]
            target_analysis = frame_map.get(target_frame.frame_id)
            return EnrichedInterpretation(
                interpretation_id=interp_id,
                spoken_segment_id=segment.segment_id,
                start_time=segment.start_time,
                end_time=segment.end_time,
                original_text=segment.text,
                enriched_text="Add a little more sugar to the mixing bowl.",
                context_added=True,
                visual_evidence=[
                    VisualEvidence(
                        timestamp=target_frame.timestamp,
                        frame_id=target_frame.frame_id,
                        category="action",
                        observation=(
                            target_analysis.scene_summary
                            if target_analysis
                            else "[Mock Vision] Person adding sugar to a mixing bowl."
                        ),
                    )
                ],
                confidence=0.89,
                uncertainty=None,
            )

        if "stir" in lowered:
            target_frame = window.aligned_frames[-1]
            return EnrichedInterpretation(
                interpretation_id=interp_id,
                spoken_segment_id=segment.segment_id,
                start_time=segment.start_time,
                end_time=segment.end_time,
                original_text=segment.text,
                enriched_text="Stir the sugar mixture in the bowl gently until combined.",
                context_added=True,
                visual_evidence=[
                    VisualEvidence(
                        timestamp=target_frame.timestamp,
                        frame_id=target_frame.frame_id,
                        category="action",
                        observation="[Mock Vision] Wooden spoon stirring mixture in the bowl.",
                    )
                ],
                confidence=0.84,
                uncertainty=None,
            )

        # Ambiguous / deictic phrasing without unambiguous target in frame
        evidence_frame = (
            window.aligned_frames[1]
            if len(window.aligned_frames) > 1
            else primary_frame
        )
        evidence_analysis = frame_map.get(evidence_frame.frame_id, analysis)
        return EnrichedInterpretation(
            interpretation_id=interp_id,
            spoken_segment_id=segment.segment_id,
            start_time=segment.start_time,
            end_time=segment.end_time,
            original_text=segment.text,
            enriched_text=segment.text,
            context_added=False,
            visual_evidence=[
                VisualEvidence(
                    timestamp=evidence_frame.timestamp,
                    frame_id=evidence_frame.frame_id,
                    category="gesture",
                    observation=(
                        evidence_analysis.scene_summary
                        if evidence_analysis
                        else "[Mock Vision] Hand pointing off-camera; target surface is not visible."
                    ),
                )
            ],
            confidence=0.42,
            uncertainty=(
                "Target object and destination are outside the visible frame; "
                "literal spoken wording preserved."
            ),
        )


def _select_frames_for_bedrock(
    frames: list[SampledFrame],
    max_frames: int,
) -> list[SampledFrame]:
    """Select up to max_frames evenly distributed across the video."""
    if len(frames) <= max_frames:
        return frames
    if max_frames <= 1:
        return frames[:1]
    step = (len(frames) - 1) / (max_frames - 1)
    indices = sorted({round(i * step) for i in range(max_frames)})
    return [frames[i] for i in indices]


def _extract_json_block(raw_text: str) -> dict[str, Any]:
    """Extract JSON object from Bedrock response text (handling optional code fences)."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_start = cleaned.find("{")
        brace_end = cleaned.rfind("}")
        if brace_start != -1 and brace_end > brace_start:
            cleaned = cleaned[brace_start : brace_end + 1]
    return json.loads(cleaned)


class AmazonBedrockVisionAdapter:
    """Optional Amazon Bedrock multimodal vision adapter using boto3 converse API."""

    SYSTEM_PROMPT = (
        "You are a multimodal transcription analyst for Andaaz Se.\n"
        "Strict rules:\n"
        "1. NEVER alter original spoken words. Copy original_text verbatim.\n"
        "2. Analyze provided video keyframes for visible objects, gestures, and actions.\n"
        "3. Generate a separate context-enriched interpretation ONLY when visual evidence clearly resolves ambiguity.\n"
        "4. If visual evidence is unclear or absent, set context_added=false, keep enriched_text equal to original_text, and explain uncertainty.\n"
        "5. Respond ONLY with valid JSON matching:\n"
        '{"frame_analyses":[{"frame_id":"...","timestamp":0.0,"objects":[],"gestures":[],"actions":[],"scene_summary":"...","confidence":0.8}],'
        '"interpretations":[{"spoken_segment_id":"...","enriched_text":"...","context_added":true,'
        '"visual_evidence":[{"timestamp":0.0,"frame_id":"...","category":"action","observation":"..."}],'
        '"confidence":0.8,"uncertainty":null}]}'
    )

    def __init__(
        self,
        settings: Settings,
        *,
        bedrock_client: Any = None,
    ) -> None:
        self._settings = settings
        self._bedrock_client = bedrock_client

    def _get_client(self) -> Any:
        if self._bedrock_client is not None:
            return self._bedrock_client

        try:
            import boto3
        except ImportError as exc:
            raise AIConfigurationError(
                "boto3 is required when BEDROCK_BACKEND=aws."
            ) from exc

        return boto3.client("bedrock-runtime", region_name=self._settings.aws_region)

    def analyze_and_enrich(
        self,
        *,
        frames: list[SampledFrame],
        aligned_windows: list[AlignedSegmentWindow],
    ) -> tuple[list[FrameAnalysis], list[EnrichedInterpretation]]:
        if not self._settings.bedrock_model_id:
            raise AIConfigurationError(
                "BEDROCK_MODEL_ID must be configured when BEDROCK_BACKEND=aws."
            )

        selected_frames = _select_frames_for_bedrock(
            frames,
            self._settings.max_frames_for_bedrock,
        )
        segments: list[SpokenSegment] = [w.segment for w in aligned_windows]

        if not selected_frames and not segments:
            return [], []

        content_blocks: list[dict[str, Any]] = [
            {
                "text": (
                    "Analyze these timestamped frames and enrich the verbatim spoken segments.\n"
                    f"Frames metadata: {json.dumps([{'frame_id': f.frame_id, 'timestamp': f.timestamp} for f in selected_frames])}\n"
                    f"Spoken segments: {json.dumps([s.model_dump() for s in segments])}"
                )
            }
        ]

        for frame in selected_frames:
            frame_path = Path(frame.file_path)
            if frame_path.is_file():
                content_blocks.append(
                    {
                        "text": f"Frame {frame.frame_id} at {frame.timestamp}s:",
                    }
                )
                content_blocks.append(
                    {
                        "image": {
                            "format": "jpeg",
                            "source": {"bytes": frame_path.read_bytes()},
                        }
                    }
                )

        client = self._get_client()
        try:
            response = client.converse(
                modelId=self._settings.bedrock_model_id,
                system=[{"text": self.SYSTEM_PROMPT}],
                messages=[{"role": "user", "content": content_blocks}],
                inferenceConfig={"temperature": 0.1, "maxTokens": 2048},
            )
            message_blocks = response["output"]["message"]["content"]
            raw_text = "\n".join(
                block["text"] for block in message_blocks if "text" in block
            )
            parsed = _extract_json_block(raw_text)
        except (AIConfigurationError, VisionReasoningError):
            raise
        except Exception as exc:
            raise VisionReasoningError(f"Amazon Bedrock vision error: {exc}") from exc

        frame_analyses = [
            FrameAnalysis.model_validate(item)
            for item in parsed.get("frame_analyses", [])
        ]

        raw_interps = {
            str(item.get("spoken_segment_id")): item
            for item in parsed.get("interpretations", [])
        }
        interpretations: list[EnrichedInterpretation] = []
        for idx, segment in enumerate(segments, start=1):
            raw = raw_interps.get(segment.segment_id)
            if raw is None:
                interpretations.append(
                    EnrichedInterpretation(
                        interpretation_id=f"interp_{idx:03d}",
                        spoken_segment_id=segment.segment_id,
                        start_time=segment.start_time,
                        end_time=segment.end_time,
                        original_text=segment.text,
                        enriched_text=segment.text,
                        context_added=False,
                        visual_evidence=[],
                        confidence=0.3,
                        uncertainty="Bedrock response omitted this segment; literal speech preserved.",
                    )
                )
                continue

            evidence = [
                VisualEvidence.model_validate(ev)
                for ev in raw.get("visual_evidence", [])
            ]
            context_added = bool(raw.get("context_added", False))
            enriched_text = str(raw.get("enriched_text") or segment.text)
            if not context_added:
                enriched_text = segment.text

            interpretations.append(
                EnrichedInterpretation(
                    interpretation_id=f"interp_{idx:03d}",
                    spoken_segment_id=segment.segment_id,
                    start_time=segment.start_time,
                    end_time=segment.end_time,
                    # Enforce verbatim original speech regardless of LLM output
                    original_text=segment.text,
                    enriched_text=enriched_text,
                    context_added=context_added,
                    visual_evidence=evidence,
                    confidence=float(raw.get("confidence", 0.5)),
                    uncertainty=raw.get("uncertainty"),
                )
            )

        return frame_analyses, interpretations

"""Typed data models and shared JSON output contract validation."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .exceptions import ValidationError

VALID_PIPELINE_STATUSES = {"completed", "incomplete", "failed"}

_REQUIRED_SEGMENT_KEYS = {
    "timestamp_start",
    "timestamp_end",
    "original_speech",
    "detected_action",
    "referenced_object",
    "enriched_interpretation",
    "visual_evidence",
    "confidence",
    "uncertainty",
}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


@dataclass(frozen=True)
class TranscriptSegment:
    """Immutable timestamped speech segment returned by a transcription adapter."""

    timestamp_start: float | None
    timestamp_end: float | None
    text: str
    confidence: float | None = None
    speaker_label: str | None = None
    is_mock: bool = False

    def validate(self) -> None:
        if not isinstance(self.text, str):
            raise ValidationError("TranscriptSegment.text must be a string.")
        if self.timestamp_start is not None and self.timestamp_start < 0:
            raise ValidationError("timestamp_start cannot be negative.")
        if self.timestamp_end is not None and self.timestamp_end < 0:
            raise ValidationError("timestamp_end cannot be negative.")
        if (
            self.timestamp_start is not None
            and self.timestamp_end is not None
            and self.timestamp_end < self.timestamp_start
        ):
            raise ValidationError("timestamp_end cannot be earlier than timestamp_start.")
        if self.confidence is not None and not 0.0 <= self.confidence <= 1.0:
            raise ValidationError("TranscriptSegment.confidence must be between 0.0 and 1.0.")


@dataclass(frozen=True)
class SampledFrame:
    """Sampled video frame passed in from the backend video processing stage."""

    frame_reference: str
    timestamp: float
    image_path: str | None = None
    image_bytes: bytes | None = None
    media_type: str = "image/jpeg"

    def validate(self) -> None:
        if not self.frame_reference or not isinstance(self.frame_reference, str):
            raise ValidationError("SampledFrame.frame_reference must be a non-empty string.")
        if not _is_number(self.timestamp) or self.timestamp < 0:
            raise ValidationError("SampledFrame.timestamp must be a non-negative number.")


@dataclass(frozen=True)
class VisualObservation:
    """Factual visual observation extracted from a single sampled frame."""

    timestamp: float
    frame_reference: str
    action: str | None = None
    objects: list[str] = field(default_factory=list)
    gestures: list[str] = field(default_factory=list)
    raw_observation: str | None = None
    confidence: float | None = None
    is_ambiguous: bool = False
    uncertainty_note: str | None = None
    is_mock: bool = False

    def to_contract_dict(self) -> dict[str, Any]:
        """Return compact dictionary representation matching vision module format."""
        return {
            "timestamp": float(self.timestamp),
            "action": self.action,
            "objects": list(self.objects),
            "frame_reference": self.frame_reference,
        }

    def validate(self) -> None:
        if not self.frame_reference:
            raise ValidationError("VisualObservation.frame_reference must be non-empty.")
        if not _is_number(self.timestamp) or self.timestamp < 0:
            raise ValidationError("VisualObservation.timestamp must be a non-negative number.")
        if self.confidence is not None and not 0.0 <= self.confidence <= 1.0:
            raise ValidationError("VisualObservation.confidence must be between 0.0 and 1.0.")


@dataclass(frozen=True)
class AlignedVisualMatch:
    """A single visual observation paired with a speech segment and relevance score."""

    observation: VisualObservation
    temporal_relation: str  # "overlap" | "immediate_before" | "immediate_after" | "nearby"
    overlap_seconds: float
    gap_seconds: float
    relevance_score: float
    relevance_reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class AlignedSegment:
    """Speech segment paired with all relevant visual observations (if any)."""

    segment: TranscriptSegment
    matches: list[AlignedVisualMatch] = field(default_factory=list)
    primary_match: AlignedVisualMatch | None = None
    candidate_objects: list[str] = field(default_factory=list)
    is_ambiguous: bool = False
    alignment_uncertainty: str | None = None


@dataclass(frozen=True)
class VisualEvidenceOutput:
    """Shared contract shape for visual_evidence."""

    timestamp: float
    frame_reference: str


@dataclass(frozen=True)
class OutputSegment:
    """Shared contract shape for each item in segments."""

    timestamp_start: float | None
    timestamp_end: float | None
    original_speech: str
    detected_action: str | None
    referenced_object: str | None
    enriched_interpretation: str | None
    visual_evidence: VisualEvidenceOutput | None
    confidence: float | None
    uncertainty: str | None


@dataclass(frozen=True)
class PipelineOutput:
    """Top-level shared output contract returned by the AI pipeline."""

    video_id: str
    status: str
    segments: list[OutputSegment]

    def to_dict(self) -> dict[str, Any]:
        """Serialize strictly to the agreed shared JSON contract keys."""
        return asdict(self)


def validate_output_contract(payload: dict[str, Any]) -> list[str]:
    """Validate a dict against the agreed shared JSON output contract.

    Returns a list of human-readable error strings (empty when valid).
    """
    errors: list[str] = []

    if not isinstance(payload, dict):
        return ["Payload must be a JSON object."]

    for key in ("video_id", "status", "segments"):
        if key not in payload:
            errors.append(f"Missing required top-level key: {key!r}.")

    if "video_id" in payload and (not isinstance(payload["video_id"], str) or not payload["video_id"].strip()):
        errors.append("video_id must be a non-empty string.")

    if "status" in payload and payload["status"] not in VALID_PIPELINE_STATUSES:
        errors.append(
            f"status must be one of {sorted(VALID_PIPELINE_STATUSES)}, got {payload['status']!r}."
        )

    segments = payload.get("segments")
    if not isinstance(segments, list):
        errors.append("segments must be a list.")
        return errors

    for idx, seg in enumerate(segments):
        prefix = f"segments[{idx}]"
        if not isinstance(seg, dict):
            errors.append(f"{prefix} must be an object.")
            continue

        missing = _REQUIRED_SEGMENT_KEYS - set(seg.keys())
        if missing:
            errors.append(f"{prefix} missing required keys: {sorted(missing)}.")

        start = seg.get("timestamp_start")
        end = seg.get("timestamp_end")
        if start is not None and (not _is_number(start) or start < 0):
            errors.append(f"{prefix}.timestamp_start must be a non-negative number or null.")
        if end is not None and (not _is_number(end) or end < 0):
            errors.append(f"{prefix}.timestamp_end must be a non-negative number or null.")
        if _is_number(start) and _is_number(end) and end < start:
            errors.append(f"{prefix}.timestamp_end must be >= timestamp_start.")

        if not isinstance(seg.get("original_speech"), str):
            errors.append(f"{prefix}.original_speech must be a string.")

        for nullable_str in (
            "detected_action",
            "referenced_object",
            "enriched_interpretation",
            "uncertainty",
        ):
            val = seg.get(nullable_str)
            if val is not None and not isinstance(val, str):
                errors.append(f"{prefix}.{nullable_str} must be a string or null.")

        evidence = seg.get("visual_evidence")
        if evidence is not None:
            if not isinstance(evidence, dict):
                errors.append(f"{prefix}.visual_evidence must be an object or null.")
            else:
                ts = evidence.get("timestamp")
                ref = evidence.get("frame_reference")
                if not _is_number(ts) or ts < 0:
                    errors.append(f"{prefix}.visual_evidence.timestamp must be a non-negative number.")
                if not isinstance(ref, str) or not ref.strip():
                    errors.append(f"{prefix}.visual_evidence.frame_reference must be a non-empty string.")

        conf = seg.get("confidence")
        if conf is not None and (not _is_number(conf) or not 0.0 <= float(conf) <= 1.0):
            errors.append(f"{prefix}.confidence must be between 0.0 and 1.0 or null.")

    return errors

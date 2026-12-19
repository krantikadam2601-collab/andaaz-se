"""Environment-driven configuration for the Andaaz Se AI pipeline.

All AWS settings are loaded from environment variables and remain unused
when running in local mock mode. Never hardcode credentials here.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from .exceptions import ConfigurationError

_VALID_TRANSCRIBE_PROVIDERS = {"mock", "aws", "amazon_transcribe"}
_VALID_VISION_PROVIDERS = {"mock", "aws", "bedrock"}
_VALID_INTERPRETATION_PROVIDERS = {"mock", "rule_based", "aws", "bedrock"}


def _parse_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw.strip())
    except ValueError as exc:
        raise ConfigurationError(f"Environment variable {name} must be a number, got {raw!r}.") from exc


def _parse_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ConfigurationError(f"Environment variable {name} must be an integer, got {raw!r}.") from exc


@dataclass(frozen=True)
class PipelineConfig:
    """Configuration values controlling providers, alignment, and AWS options."""

    transcribe_provider: str = "mock"
    vision_provider: str = "mock"
    interpretation_provider: str = "rule_based"

    # Speech transcription options
    language_code: str = "en-US"
    transcribe_poll_interval_seconds: float = 2.0
    transcribe_timeout_seconds: float = 120.0

    # Vision sampling options
    vision_sample_interval_seconds: float = 2.0
    max_frames_for_vision: int = 8

    # Cross-modal alignment thresholds
    alignment_overlap_buffer_seconds: float = 0.5
    alignment_max_gap_seconds: float = 2.0
    alignment_min_relevance_score: float = 0.40

    # Optional AWS settings (aligned with backend env naming)
    aws_region: str = "us-east-1"
    s3_bucket_name: str | None = None
    s3_input_prefix: str = "andaaz-se/audio"
    bedrock_model_id: str | None = None

    def __post_init__(self) -> None:
        if self.transcribe_provider not in _VALID_TRANSCRIBE_PROVIDERS:
            raise ConfigurationError(
                f"Invalid transcribe_provider: {self.transcribe_provider!r}. "
                f"Expected one of {sorted(_VALID_TRANSCRIBE_PROVIDERS)}."
            )
        if self.vision_provider not in _VALID_VISION_PROVIDERS:
            raise ConfigurationError(
                f"Invalid vision_provider: {self.vision_provider!r}. "
                f"Expected one of {sorted(_VALID_VISION_PROVIDERS)}."
            )
        if self.interpretation_provider not in _VALID_INTERPRETATION_PROVIDERS:
            raise ConfigurationError(
                f"Invalid interpretation_provider: {self.interpretation_provider!r}. "
                f"Expected one of {sorted(_VALID_INTERPRETATION_PROVIDERS)}."
            )
        if self.vision_sample_interval_seconds < 0:
            raise ConfigurationError("vision_sample_interval_seconds must be non-negative.")
        if self.max_frames_for_vision < 1:
            raise ConfigurationError("max_frames_for_vision must be at least 1.")
        if self.alignment_max_gap_seconds < 0:
            raise ConfigurationError("alignment_max_gap_seconds must be non-negative.")
        if not 0.0 <= self.alignment_min_relevance_score <= 1.0:
            raise ConfigurationError("alignment_min_relevance_score must be between 0.0 and 1.0.")

    @property
    def uses_aws(self) -> bool:
        """Return True if any configured stage calls an AWS service."""
        return (
            self.transcribe_provider in {"aws", "amazon_transcribe"}
            or self.vision_provider in {"aws", "bedrock"}
            or self.interpretation_provider in {"aws", "bedrock"}
        )

    @classmethod
    def from_env(cls) -> "PipelineConfig":
        """Build configuration from environment variables with safe mock defaults."""
        transcribe_raw = (
            os.getenv("TRANSCRIBE_BACKEND")
            or os.getenv("ANDAAZ_TRANSCRIBE_PROVIDER")
            or "mock"
        ).strip().lower()
        vision_raw = (
            os.getenv("BEDROCK_BACKEND")
            or os.getenv("ANDAAZ_VISION_PROVIDER")
            or "mock"
        ).strip().lower()
        interp_raw = (
            os.getenv("ANDAAZ_INTERPRETATION_PROVIDER")
            or ("bedrock" if vision_raw in {"aws", "bedrock"} else "rule_based")
        ).strip().lower()

        bucket = os.getenv("S3_BUCKET_NAME", "").strip() or None
        model_id = os.getenv("BEDROCK_MODEL_ID", "").strip() or None

        return cls(
            transcribe_provider=transcribe_raw,
            vision_provider=vision_raw,
            interpretation_provider=interp_raw,
            language_code=os.getenv("TRANSCRIBE_LANGUAGE_CODE", "en-US").strip() or "en-US",
            transcribe_poll_interval_seconds=_parse_float(
                "TRANSCRIBE_POLL_INTERVAL_SECONDS", 2.0
            ),
            transcribe_timeout_seconds=_parse_float(
                "TRANSCRIBE_TIMEOUT_SECONDS", 120.0
            ),
            vision_sample_interval_seconds=_parse_float(
                "FRAME_SAMPLE_INTERVAL_SECONDS", 2.0
            ),
            max_frames_for_vision=_parse_int("MAX_FRAMES_FOR_BEDROCK", 8),
            alignment_overlap_buffer_seconds=_parse_float(
                "ALIGNMENT_OVERLAP_BUFFER_SECONDS", 0.5
            ),
            alignment_max_gap_seconds=_parse_float(
                "FRAME_ALIGNMENT_WINDOW_SECONDS", 2.0
            ),
            alignment_min_relevance_score=_parse_float(
                "ALIGNMENT_MIN_RELEVANCE_SCORE", 0.40
            ),
            aws_region=os.getenv("AWS_REGION", "us-east-1").strip() or "us-east-1",
            s3_bucket_name=bucket,
            s3_input_prefix=os.getenv("S3_INPUT_PREFIX", "andaaz-se/audio").strip()
            or "andaaz-se/audio",
            bedrock_model_id=model_id,
        )

    @classmethod
    def mock(cls) -> "PipelineConfig":
        """Convenience factory for local credential-free execution."""
        return cls(
            transcribe_provider="mock",
            vision_provider="mock",
            interpretation_provider="rule_based",
        )

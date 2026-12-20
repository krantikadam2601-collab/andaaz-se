"""Environment-driven configuration for the Andaaz Se AI pipeline."""

from __future__ import annotations

from dataclasses import dataclass
import os
from typing import TYPE_CHECKING

from .exceptions import ConfigurationError

if TYPE_CHECKING:
    from app.core.config import Settings

_VALID_AI_MODES = {"mock", "aws"}
_VALID_TRANSCRIBE_PROVIDERS = {"mock", "aws", "amazon_transcribe", "faster_whisper"}
_VALID_VISION_PROVIDERS = {"mock", "aws", "bedrock"}
_VALID_INTERPRETATION_PROVIDERS = {"rule_based", "aws", "bedrock"}
_VALID_WHISPER_MODEL_SIZES = {
    "tiny",
    "tiny.en",
    "base",
    "base.en",
    "small",
    "small.en",
    "medium",
    "medium.en",
}

DEFAULT_WHISPER_MODEL_SIZE = "base"
DEFAULT_WHISPER_DEVICE = "cpu"
DEFAULT_WHISPER_COMPUTE_TYPE = "int8"

DEFAULT_BEDROCK_MODEL_ID = "amazon.nova-lite-v1:0"


def _parse_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigurationError(f"Environment variable {name} must be a float, got {raw!r}.") from exc


def _parse_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigurationError(f"Environment variable {name} must be an integer, got {raw!r}.") from exc


def _parse_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    lowered = raw.strip().lower()
    if lowered in {"1", "true", "yes", "on"}:
        return True
    if lowered in {"0", "false", "no", "off"}:
        return False
    raise ConfigurationError(f"Environment variable {name} must be a boolean, got {raw!r}.")


@dataclass(frozen=True)
class PipelineConfig:
    """Configuration for transcription, vision, alignment, and interpretation."""

    # Provider selection (mock / local rule-based defaults require zero credentials)
    transcribe_provider: str = "mock"
    vision_provider: str = "mock"
    interpretation_provider: str = "rule_based"

    # Speech transcription options
    language_code: str = "en-US"
    transcribe_poll_interval_seconds: float = 2.0
    transcribe_timeout_seconds: float = 120.0
    # Local faster-whisper options (used when transcribe_provider == "faster_whisper")
    whisper_model_size: str = DEFAULT_WHISPER_MODEL_SIZE
    whisper_device: str = DEFAULT_WHISPER_DEVICE
    whisper_compute_type: str = DEFAULT_WHISPER_COMPUTE_TYPE
    whisper_allow_download: bool = False
    whisper_download_root: str | None = None

    # Vision sampling options
    vision_sample_interval_seconds: float = 2.0
    max_frames_for_vision: int = 8

    # Cross-modal alignment thresholds
    alignment_overlap_buffer_seconds: float = 0.5
    alignment_max_gap_seconds: float = 2.0
    alignment_min_relevance_score: float = 0.40

    # Optional AWS settings (aligned with backend env naming)
    aws_region: str = "us-east-1"
    bedrock_region: str | None = None
    s3_bucket_name: str | None = None
    s3_input_prefix: str = "andaaz-se/audio"
    bedrock_model_id: str | None = DEFAULT_BEDROCK_MODEL_ID

    def __post_init__(self) -> None:
        if self.transcribe_provider not in _VALID_TRANSCRIBE_PROVIDERS:
            raise ConfigurationError(
                f"Invalid transcribe_provider: {self.transcribe_provider!r}. "
                f"Expected one of {sorted(_VALID_TRANSCRIBE_PROVIDERS)}."
            )
        if self.whisper_model_size not in _VALID_WHISPER_MODEL_SIZES:
            raise ConfigurationError(
                f"Invalid whisper_model_size: {self.whisper_model_size!r}. "
                f"Expected one of {sorted(_VALID_WHISPER_MODEL_SIZES)}."
            )
        if not self.whisper_device.strip():
            raise ConfigurationError("whisper_device must be non-empty (e.g. 'cpu').")
        if not self.whisper_compute_type.strip():
            raise ConfigurationError("whisper_compute_type must be non-empty (e.g. 'int8').")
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
        uses_bedrock = (
            self.vision_provider in {"aws", "bedrock"}
            or self.interpretation_provider in {"aws", "bedrock"}
        )
        if uses_bedrock and not (self.bedrock_model_id or "").strip():
            raise ConfigurationError(
                "BEDROCK_MODEL_ID must be non-empty when AWS Bedrock vision or interpretation is enabled."
            )
        resolved_bedrock_region = (self.bedrock_region or "").strip() or self.aws_region
        object.__setattr__(self, "bedrock_region", resolved_bedrock_region)

    @property
    def uses_aws(self) -> bool:
        """Return True if any configured stage calls an AWS service."""
        return (
            self.transcribe_provider in {"aws", "amazon_transcribe"}
            or self.vision_provider in {"aws", "bedrock"}
            or self.interpretation_provider in {"aws", "bedrock"}
        )

    @property
    def uses_mock(self) -> bool:
        """Return True if transcription or vision uses local mock adapters."""
        return self.transcribe_provider == "mock" or self.vision_provider == "mock"

    @classmethod
    def from_settings(cls, settings: Settings, *, language_code: str | None = None) -> PipelineConfig:
        """Build PipelineConfig from backend Pydantic Settings."""
        interp = settings.interpretation_provider or (
            "bedrock" if settings.bedrock_backend == "aws" else "rule_based"
        )
        return cls(
            transcribe_provider=settings.transcribe_backend,
            vision_provider=settings.bedrock_backend,
            interpretation_provider=interp,
            language_code=(language_code or settings.transcribe_language_code).strip() or "en-US",
            transcribe_poll_interval_seconds=settings.transcribe_poll_interval_seconds,
            transcribe_timeout_seconds=settings.transcribe_timeout_seconds,
            whisper_model_size=settings.whisper_model_size.strip().lower() or DEFAULT_WHISPER_MODEL_SIZE,
            whisper_device=settings.whisper_device.strip().lower() or DEFAULT_WHISPER_DEVICE,
            whisper_compute_type=settings.whisper_compute_type.strip().lower() or DEFAULT_WHISPER_COMPUTE_TYPE,
            whisper_allow_download=settings.whisper_allow_download,
            whisper_download_root=settings.whisper_download_root.strip() or None,
            vision_sample_interval_seconds=settings.frame_sample_interval_seconds,
            max_frames_for_vision=settings.max_frames_for_bedrock,
            alignment_overlap_buffer_seconds=settings.alignment_overlap_buffer_seconds,
            alignment_max_gap_seconds=settings.frame_alignment_window_seconds,
            alignment_min_relevance_score=settings.alignment_min_relevance_score,
            aws_region=settings.aws_region,
            bedrock_region=settings.bedrock_region.strip() or settings.aws_region,
            s3_bucket_name=settings.s3_bucket_name.strip() or None,
            s3_input_prefix=settings.s3_input_prefix,
            bedrock_model_id=settings.bedrock_model_id.strip() or None,
        )

    @classmethod
    def from_env(cls) -> PipelineConfig:
        """Build configuration from environment variables with strict AI_MODE validation."""
        ai_mode_raw = os.getenv("AI_MODE")
        ai_mode = ai_mode_raw.strip().lower() if ai_mode_raw is not None else ""
        if ai_mode and ai_mode not in _VALID_AI_MODES:
            raise ConfigurationError(
                f"Invalid AI_MODE: {ai_mode_raw!r}. Expected one of {sorted(_VALID_AI_MODES)}."
            )

        explicit_interp = os.getenv("INTERPRETATION_PROVIDER", "").strip().lower()
        if ai_mode == "aws":
            transcribe_raw = "aws"
            vision_raw = "bedrock"
            interp_raw = explicit_interp or "bedrock"
        elif ai_mode == "mock":
            transcribe_raw = "mock"
            vision_raw = "mock"
            interp_raw = "rule_based"
        else:
            transcribe_raw = (os.getenv("TRANSCRIBE_BACKEND") or "mock").strip().lower()
            vision_raw = (os.getenv("BEDROCK_BACKEND") or "mock").strip().lower()
            interp_raw = explicit_interp or (
                "bedrock" if vision_raw in {"aws", "bedrock"} else "rule_based"
            )

        bucket = os.getenv("S3_BUCKET_NAME", "").strip() or None
        if "BEDROCK_MODEL_ID" in os.environ:
            model_id = os.environ["BEDROCK_MODEL_ID"].strip() or None
        else:
            model_id = DEFAULT_BEDROCK_MODEL_ID

        aws_region = os.getenv("AWS_REGION", "us-east-1").strip() or "us-east-1"
        bedrock_region = os.getenv("BEDROCK_REGION", "").strip() or aws_region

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
            whisper_model_size=(
                os.getenv("WHISPER_MODEL_SIZE", DEFAULT_WHISPER_MODEL_SIZE).strip().lower()
                or DEFAULT_WHISPER_MODEL_SIZE
            ),
            whisper_device=(
                os.getenv("WHISPER_DEVICE", DEFAULT_WHISPER_DEVICE).strip().lower()
                or DEFAULT_WHISPER_DEVICE
            ),
            whisper_compute_type=(
                os.getenv("WHISPER_COMPUTE_TYPE", DEFAULT_WHISPER_COMPUTE_TYPE).strip().lower()
                or DEFAULT_WHISPER_COMPUTE_TYPE
            ),
            whisper_allow_download=_parse_bool("WHISPER_ALLOW_DOWNLOAD", False),
            whisper_download_root=os.getenv("WHISPER_DOWNLOAD_ROOT", "").strip() or None,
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
            aws_region=aws_region,
            bedrock_region=bedrock_region,
            s3_bucket_name=bucket,
            s3_input_prefix=os.getenv("S3_INPUT_PREFIX", "andaaz-se/audio").strip()
            or "andaaz-se/audio",
            bedrock_model_id=model_id,
        )

    @classmethod
    def mock(cls) -> PipelineConfig:
        """Convenience factory for local credential-free execution."""
        return cls(
            transcribe_provider="mock",
            vision_provider="mock",
            interpretation_provider="rule_based",
        )

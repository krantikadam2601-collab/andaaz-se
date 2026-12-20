from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Andaaz Se Backend"
    app_version: str = "0.1.0"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = True

    # CORS settings (comma-separated origins in env or JSON array)
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    )

    # Explicit AI mode toggle: "mock" (default local) or "aws" (real Transcribe + Bedrock)
    ai_mode: Literal["mock", "aws"] | None = None

    # Granular adapter toggles (derived from ai_mode when ai_mode is set)
    storage_backend: Literal["local", "s3"] = "local"
    repo_backend: Literal["local", "dynamodb"] = "local"
    transcribe_backend: Literal["mock", "aws", "faster_whisper"] = "mock"
    bedrock_backend: Literal["mock", "aws"] = "mock"

    # Local storage & upload validation
    local_data_dir: Path = Path("./data")
    max_upload_mb: int = 100
    allowed_video_extensions: list[str] = Field(
        default_factory=lambda: [".mp4", ".mov", ".webm", ".mkv", ".avi"]
    )

    # Local video processing settings
    frame_sample_interval_seconds: float = 2.0
    audio_sample_rate: int = 16000
    audio_channels: int = 1
    ffmpeg_path: str | None = None

    # AI pipeline settings
    transcribe_language_code: str = "en-US"
    # Local faster-whisper settings (CPU + int8 defaults; explicit opt-in model download)
    whisper_model_size: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_allow_download: bool = False
    whisper_download_root: str = ""
    interpretation_provider: Literal["rule_based", "aws", "bedrock"] | None = None
    frame_alignment_window_seconds: float = 2.0
    alignment_overlap_buffer_seconds: float = 0.5
    alignment_min_relevance_score: float = 0.40
    max_frames_for_bedrock: int = 8
    transcribe_poll_interval_seconds: float = 2.0
    transcribe_timeout_seconds: float = 120.0

    # AWS configuration (required when ai_mode="aws" or individual AWS backends are enabled)
    aws_region: str = "us-east-1"
    bedrock_region: str = ""
    s3_bucket_name: str = ""
    s3_input_prefix: str = "andaaz-se/audio"
    dynamodb_table_name: str = ""
    bedrock_model_id: str = "amazon.nova-lite-v1:0"

    @model_validator(mode="after")
    def _apply_explicit_ai_mode(self) -> "Settings":
        if self.ai_mode == "aws":
            self.transcribe_backend = "aws"
            self.bedrock_backend = "aws"
            if self.interpretation_provider is None:
                self.interpretation_provider = "bedrock"
        elif self.ai_mode == "mock":
            self.transcribe_backend = "mock"
            self.bedrock_backend = "mock"
            self.interpretation_provider = "rule_based"
        if not self.bedrock_region.strip():
            self.bedrock_region = self.aws_region
        return self

    @property
    def is_aws_ai_mode(self) -> bool:
        return self.transcribe_backend == "aws" and self.bedrock_backend == "aws"

    @property
    def uses_mock_ai(self) -> bool:
        return self.transcribe_backend == "mock" or self.bedrock_backend == "mock"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def uploads_dir(self) -> Path:
        return self.local_data_dir / "uploads"

    @property
    def state_dir(self) -> Path:
        return self.local_data_dir / "state"

    @property
    def processed_dir(self) -> Path:
        return self.local_data_dir / "processed"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()

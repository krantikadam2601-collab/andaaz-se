from pathlib import Path

from app.core.config import Settings
from app.models.common import VideoMetadata, VideoProcessingResult
from app.video.audio_extractor import extract_wav_audio
from app.video.frame_sampler import sample_video_frames


class LocalVideoProcessor:
    """Orchestrates local FFmpeg audio extraction and OpenCV frame sampling per video."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def process(
        self,
        *,
        video_id: str,
        video_path: Path,
        interval_seconds: float | None = None,
    ) -> VideoProcessingResult:
        """Process a local video and store all artifacts inside a per-video directory."""
        interval = (
            interval_seconds
            if interval_seconds is not None
            else self._settings.frame_sample_interval_seconds
        )

        video_output_dir = self._settings.processed_dir / video_id
        frames_dir = video_output_dir / "frames"
        audio_path = video_output_dir / "audio.wav"
        metadata_path = video_output_dir / "metadata.json"

        video_output_dir.mkdir(parents=True, exist_ok=True)

        raw_meta, sampled_frames = sample_video_frames(
            video_path,
            frames_dir,
            interval_seconds=interval,
        )

        has_audio = extract_wav_audio(
            video_path,
            audio_path,
            sample_rate=self._settings.audio_sample_rate,
            channels=self._settings.audio_channels,
            ffmpeg_bin=self._settings.ffmpeg_path,
        )

        metadata = VideoMetadata(
            duration_seconds=raw_meta["duration_seconds"],
            fps=raw_meta["fps"],
            width=raw_meta["width"],
            height=raw_meta["height"],
            frame_count=raw_meta["frame_count"],
            has_audio=has_audio,
            audio_path=str(audio_path) if has_audio else None,
            audio_sample_rate=self._settings.audio_sample_rate if has_audio else None,
        )

        result = VideoProcessingResult(
            video_id=video_id,
            output_dir=str(video_output_dir),
            metadata=metadata,
            frames=sampled_frames,
        )

        metadata_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        return result

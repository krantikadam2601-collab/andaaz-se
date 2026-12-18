from pathlib import Path
import shutil
import subprocess

from app.video.exceptions import FFmpegNotFoundError, VideoProcessingError


def resolve_ffmpeg_executable(configured_path: str | None = None) -> str:
    """Resolve an FFmpeg executable from config, PATH, or bundled imageio-ffmpeg."""
    if configured_path:
        candidate = Path(configured_path)
        if candidate.is_file():
            return str(candidate)
        which_configured = shutil.which(configured_path)
        if which_configured:
            return which_configured
        raise FFmpegNotFoundError(
            f"Configured FFmpeg executable not found: '{configured_path}'."
        )

    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg

    try:
        import imageio_ffmpeg

        bundled = imageio_ffmpeg.get_ffmpeg_exe()
        if bundled and Path(bundled).is_file():
            return bundled
    except Exception:
        pass

    raise FFmpegNotFoundError(
        "FFmpeg executable not found on PATH and imageio-ffmpeg fallback is unavailable."
    )


def extract_wav_audio(
    video_path: Path,
    output_wav_path: Path,
    *,
    sample_rate: int = 16000,
    channels: int = 1,
    ffmpeg_bin: str | None = None,
) -> bool:
    """Extract mono PCM WAV audio from video using FFmpeg.

    Returns True if an audio stream was extracted, or False if the video has no audio stream.
    Raises VideoProcessingError on FFmpeg execution errors.
    """
    if not video_path.is_file():
        raise VideoProcessingError(f"Source video file not found: '{video_path}'.")

    ffmpeg_exe = resolve_ffmpeg_executable(ffmpeg_bin)
    output_wav_path.parent.mkdir(parents=True, exist_ok=True)

    command = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        str(sample_rate),
        "-ac",
        str(channels),
        str(output_wav_path),
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        no_audio_markers = (
            "does not contain any stream",
            "matches no streams",
            "Output file is empty, nothing was encoded",
        )
        if any(marker.lower() in stderr.lower() for marker in no_audio_markers):
            if output_wav_path.exists():
                output_wav_path.unlink(missing_ok=True)
            return False

        tail = "\n".join(stderr.splitlines()[-5:]) if stderr else "Unknown FFmpeg error."
        raise VideoProcessingError(f"FFmpeg audio extraction failed: {tail}")

    if not output_wav_path.exists() or output_wav_path.stat().st_size <= 44:
        if output_wav_path.exists():
            output_wav_path.unlink(missing_ok=True)
        return False

    return True

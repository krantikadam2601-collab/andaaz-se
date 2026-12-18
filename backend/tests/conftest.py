import math
from pathlib import Path
import struct
import subprocess
import wave

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app
from app.video.audio_extractor import resolve_ffmpeg_executable


def generate_sample_video(
    output_path: Path,
    *,
    width: int = 320,
    height: int = 240,
    fps: float = 10.0,
    duration_seconds: float = 2.0,
    with_audio: bool = True,
) -> Path:
    """Generate a deterministic sample MP4 video (optionally muxed with WAV audio)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    raw_video_path = output_path.with_name(f"{output_path.stem}_silent.mp4")

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(raw_video_path), fourcc, fps, (width, height))
    assert writer.isOpened(), "OpenCV VideoWriter failed to open."

    total_frames = int(round(fps * duration_seconds))
    try:
        for idx in range(total_frames):
            frame = np.zeros((height, width, 3), dtype=np.uint8)
            frame[:, :, 0] = (idx * 12) % 255
            frame[:, :, 1] = 120
            frame[:, :, 2] = 60
            cv2.putText(
                frame,
                f"f={idx}",
                (20, height // 2),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (255, 255, 255),
                2,
            )
            writer.write(frame)
    finally:
        writer.release()

    if not with_audio:
        raw_video_path.replace(output_path)
        return output_path

    raw_wav_path = output_path.with_name(f"{output_path.stem}_tone.wav")
    sample_rate = 16000
    num_samples = int(sample_rate * duration_seconds)
    with wave.open(str(raw_wav_path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        frames_bytes = bytearray()
        for i in range(num_samples):
            val = int(16000 * math.sin(2.0 * math.pi * 440.0 * i / sample_rate))
            frames_bytes.extend(struct.pack("<h", val))
        wav_file.writeframes(bytes(frames_bytes))

    ffmpeg_exe = resolve_ffmpeg_executable()
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(raw_video_path),
        "-i",
        str(raw_wav_path),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-shortest",
        str(output_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    raw_video_path.unlink(missing_ok=True)
    raw_wav_path.unlink(missing_ok=True)
    assert res.returncode == 0, f"FFmpeg muxing failed: {res.stderr}"
    return output_path


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    """Provide isolated Settings backed by a temporary directory."""
    return Settings(
        local_data_dir=tmp_path / "data",
        max_upload_mb=5,
        cors_origins=["http://localhost:5173"],
        frame_sample_interval_seconds=1.0,
    )


@pytest.fixture()
def client(test_settings: Settings) -> TestClient:
    """Create a FastAPI TestClient wired with isolated test settings."""
    app = create_app(test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def sample_video_path(tmp_path: Path) -> Path:
    """Create a 2-second 320x240 10fps sample MP4 with an audio track."""
    return generate_sample_video(tmp_path / "sample_with_audio.mp4", with_audio=True)


@pytest.fixture()
def silent_video_path(tmp_path: Path) -> Path:
    """Create a 2-second 320x240 10fps sample MP4 without an audio track."""
    return generate_sample_video(tmp_path / "sample_silent.mp4", with_audio=False)

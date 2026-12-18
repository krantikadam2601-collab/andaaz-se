from pathlib import Path
import wave

import cv2
import pytest

from app.core.config import Settings
from app.video.exceptions import CorruptVideoError
from app.video.pipeline import LocalVideoProcessor


def test_local_video_processor_extracts_audio_frames_and_metadata(
    test_settings: Settings,
    sample_video_path: Path,
) -> None:
    processor = LocalVideoProcessor(test_settings)
    result = processor.process(
        video_id="vid_test_audio",
        video_path=sample_video_path,
        interval_seconds=0.5,
    )

    output_dir = Path(result.output_dir)
    assert output_dir == test_settings.processed_dir / "vid_test_audio"
    assert (output_dir / "metadata.json").is_file()

    # Verify technical metadata
    assert result.metadata.width == 320
    assert result.metadata.height == 240
    assert result.metadata.fps == pytest.approx(10.0, rel=0.05)
    assert result.metadata.duration_seconds == pytest.approx(2.0, abs=0.2)
    assert result.metadata.frame_count == 20
    assert result.metadata.has_audio is True
    assert result.metadata.audio_path is not None

    # Verify WAV audio properties
    wav_path = Path(result.metadata.audio_path)
    assert wav_path.is_file()
    with wave.open(str(wav_path), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getframerate() == 16000
        assert wav_file.getnframes() > 16000

    # Verify frames sampled at 0.5s intervals over 2.0s (t = 0.0, 0.5, 1.0, 1.5)
    timestamps = [frame.timestamp for frame in result.frames]
    assert timestamps == [0.0, 0.5, 1.0, 1.5]
    for frame in result.frames:
        frame_file = Path(frame.file_path)
        assert frame_file.is_file()
        decoded = cv2.imread(str(frame_file))
        assert decoded is not None
        assert decoded.shape[:2] == (240, 320)


def test_local_video_processor_handles_video_without_audio(
    test_settings: Settings,
    silent_video_path: Path,
) -> None:
    processor = LocalVideoProcessor(test_settings)
    result = processor.process(
        video_id="vid_test_silent",
        video_path=silent_video_path,
        interval_seconds=1.0,
    )

    assert result.metadata.has_audio is False
    assert result.metadata.audio_path is None
    assert result.metadata.audio_sample_rate is None
    assert [frame.timestamp for frame in result.frames] == [0.0, 1.0]


def test_local_video_processor_raises_on_corrupt_video(
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    corrupt_file = tmp_path / "corrupt.mp4"
    corrupt_file.write_bytes(b"not-a-valid-video-stream")

    processor = LocalVideoProcessor(test_settings)
    with pytest.raises(CorruptVideoError):
        processor.process(video_id="vid_corrupt", video_path=corrupt_file)

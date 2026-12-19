from pathlib import Path
from typing import Any

import cv2

from app.models.common import SampledFrame
from app.video.exceptions import CorruptVideoError, VideoProcessingError


def sample_video_frames(
    video_path: Path,
    frames_dir: Path,
    *,
    interval_seconds: float = 2.0,
) -> tuple[dict[str, Any], list[SampledFrame]]:
    """Sample JPEG frames at configurable time intervals and extract video metadata."""
    if interval_seconds <= 0:
        raise ValueError("interval_seconds must be greater than 0.")

    if not video_path.is_file():
        raise CorruptVideoError(f"Source video file not found: '{video_path}'.")

    frames_dir.mkdir(parents=True, exist_ok=True)

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        capture.release()
        raise CorruptVideoError(f"OpenCV could not open video file '{video_path.name}'.")

    try:
        fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

        sampled_frames: list[SampledFrame] = []
        frame_idx = 0
        next_sample_time = 0.0
        last_timestamp = 0.0

        while True:
            ok, frame = capture.read()
            if not ok or frame is None:
                break

            if width <= 0 or height <= 0:
                height, width = frame.shape[:2]

            if fps > 0:
                timestamp = round(frame_idx / fps, 3)
            else:
                pos_msec = float(capture.get(cv2.CAP_PROP_POS_MSEC) or 0.0)
                timestamp = round(max(0.0, pos_msec / 1000.0), 3)

            last_timestamp = timestamp

            if frame_idx == 0 or timestamp >= next_sample_time - 1e-6:
                sample_num = len(sampled_frames)
                frame_id = f"frame_{sample_num:04d}"
                frame_path = frames_dir / f"{frame_id}.jpg"
                written = cv2.imwrite(str(frame_path), frame)
                if not written:
                    raise VideoProcessingError(
                        f"Failed to write sampled frame to '{frame_path}'."
                    )

                sampled_frames.append(
                    SampledFrame(
                        frame_id=frame_id,
                        frame_index=frame_idx,
                        timestamp=timestamp,
                        file_path=str(frame_path),
                    )
                )

                while next_sample_time <= timestamp + 1e-6:
                    next_sample_time += interval_seconds

            frame_idx += 1

        if frame_idx == 0 or width <= 0 or height <= 0:
            raise CorruptVideoError(
                f"Video '{video_path.name}' contains no decodable frames."
            )

        effective_fps = fps if fps > 0 else (
            round(frame_idx / last_timestamp, 3) if last_timestamp > 0 else 1.0
        )
        duration_seconds = round(frame_idx / effective_fps, 3)

        metadata = {
            "duration_seconds": duration_seconds,
            "fps": round(effective_fps, 3),
            "width": width,
            "height": height,
            "frame_count": frame_idx,
        }
        return metadata, sampled_frames
    finally:
        capture.release()

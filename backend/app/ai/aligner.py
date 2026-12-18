from app.ai.interfaces import AlignedSegmentWindow
from app.models.common import SampledFrame
from app.models.transcript import SpokenSegment


def align_frames_to_segments(
    segments: list[SpokenSegment],
    frames: list[SampledFrame],
    *,
    window_seconds: float = 2.0,
) -> list[AlignedSegmentWindow]:
    """Pair each spoken segment with sampled frames falling within +-window_seconds."""
    if window_seconds < 0:
        raise ValueError("window_seconds must be non-negative.")

    windows: list[AlignedSegmentWindow] = []
    for segment in segments:
        window_start = max(0.0, segment.start_time - window_seconds)
        window_end = segment.end_time + window_seconds
        matched = [
            frame
            for frame in frames
            if window_start - 1e-6 <= frame.timestamp <= window_end + 1e-6
        ]
        windows.append(
            AlignedSegmentWindow(
                segment=segment,
                aligned_frames=matched,
            )
        )
    return windows

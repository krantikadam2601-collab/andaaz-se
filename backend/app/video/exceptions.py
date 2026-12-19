class VideoProcessingError(RuntimeError):
    """Base error raised when local video or audio processing fails."""


class FFmpegNotFoundError(VideoProcessingError):
    """Raised when no usable FFmpeg binary can be located."""


class CorruptVideoError(VideoProcessingError):
    """Raised when a video file cannot be opened or contains no valid frames."""

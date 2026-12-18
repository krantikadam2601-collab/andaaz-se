class AIPipelineError(RuntimeError):
    """Base error raised by the speech transcription or multimodal reasoning pipeline."""


class AIConfigurationError(AIPipelineError):
    """Raised when an AWS AI adapter is enabled without required configuration."""


class TranscriptionError(AIPipelineError):
    """Raised when speech transcription fails."""


class VisionReasoningError(AIPipelineError):
    """Raised when multimodal frame analysis or reasoning fails."""

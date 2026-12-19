"""Custom exceptions for the Andaaz Se AI pipeline."""


class PipelineError(Exception):
    """Base error for all AI pipeline failures."""


class ConfigurationError(PipelineError):
    """Raised when required provider or AWS configuration is missing or invalid."""


class TranscriptionError(PipelineError):
    """Raised when audio transcription fails or receives invalid input."""


class VisionAnalysisError(PipelineError):
    """Raised when frame vision analysis fails or returns malformed output."""


class ValidationError(PipelineError):
    """Raised when pipeline input or output violates the agreed data contract."""


# Aliases for backend service compatibility
AIPipelineError = PipelineError
AIConfigurationError = ConfigurationError
VisionReasoningError = VisionAnalysisError

"""Andaaz Se multimodal AI pipeline package."""

from .alignment import align_segments_with_observations
from .configuration import PipelineConfig
from .exceptions import (
    AIConfigurationError,
    AIPipelineError,
    ConfigurationError,
    PipelineError,
    TranscriptionError,
    ValidationError,
    VisionAnalysisError,
    VisionReasoningError,
)
from .factory import (
    build_ai_pipeline,
    build_pipeline_config,
    run_video_ai_analysis,
    to_pipeline_frames,
    to_transcript_response,
)
from .interpretation import (
    BedrockInterpreter,
    InterpretationAdapter,
    RuleBasedInterpreter,
    create_interpreter,
)
from .pipeline import AndaazSePipeline, DetailedPipelineResult
from .schemas import (
    AlignedSegment,
    AlignedVisualMatch,
    OutputSegment,
    PipelineOutput,
    SampledFrame,
    TranscriptSegment,
    VisualEvidenceOutput,
    VisualObservation,
    validate_output_contract,
)
from .transcription_adapter import (
    AmazonTranscribeAdapter,
    MockTranscriptionAdapter,
    TranscriptionAdapter,
    create_transcription_adapter,
)
from .vision_adapter import (
    BedrockVisionAdapter,
    MockVisionAdapter,
    VisionAdapter,
    create_vision_adapter,
    select_meaningful_frames,
)

__all__ = [
    "AIConfigurationError",
    "AIPipelineError",
    "AlignedSegment",
    "AlignedVisualMatch",
    "AmazonTranscribeAdapter",
    "AndaazSePipeline",
    "BedrockInterpreter",
    "BedrockVisionAdapter",
    "ConfigurationError",
    "DetailedPipelineResult",
    "InterpretationAdapter",
    "MockTranscriptionAdapter",
    "MockVisionAdapter",
    "OutputSegment",
    "PipelineConfig",
    "PipelineError",
    "PipelineOutput",
    "RuleBasedInterpreter",
    "SampledFrame",
    "TranscriptSegment",
    "TranscriptionAdapter",
    "TranscriptionError",
    "ValidationError",
    "VisionAdapter",
    "VisionAnalysisError",
    "VisionReasoningError",
    "VisualEvidenceOutput",
    "VisualObservation",
    "align_segments_with_observations",
    "build_ai_pipeline",
    "build_pipeline_config",
    "create_interpreter",
    "create_transcription_adapter",
    "create_vision_adapter",
    "run_video_ai_analysis",
    "select_meaningful_frames",
    "to_pipeline_frames",
    "to_transcript_response",
    "validate_output_contract",
]

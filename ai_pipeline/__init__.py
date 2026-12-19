"""Andaaz Se multimodal AI pipeline package.

Keep original speech verbatim, align speech with visual observations using
temporal and semantic relevance, and surface uncertainty honestly.
"""

from .alignment import align_segments_with_observations
from .configuration import PipelineConfig
from .exceptions import (
    ConfigurationError,
    PipelineError,
    TranscriptionError,
    ValidationError,
    VisionAnalysisError,
)
from .pipeline import AndaazSePipeline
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

__all__ = [
    "AndaazSePipeline",
    "PipelineConfig",
    "PipelineError",
    "ConfigurationError",
    "TranscriptionError",
    "VisionAnalysisError",
    "ValidationError",
    "TranscriptSegment",
    "SampledFrame",
    "VisualObservation",
    "AlignedVisualMatch",
    "AlignedSegment",
    "VisualEvidenceOutput",
    "OutputSegment",
    "PipelineOutput",
    "align_segments_with_observations",
    "validate_output_contract",
]

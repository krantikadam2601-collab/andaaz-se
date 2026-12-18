from app.ai.bedrock import AmazonBedrockVisionAdapter, MockBedrockVisionAdapter
from app.ai.interfaces import Transcriber, VisionReasoner
from app.ai.orchestrator import AIAnalysisPipeline
from app.ai.transcribe import AmazonTranscribeAdapter, MockTranscribeAdapter
from app.core.config import Settings


def build_transcriber(settings: Settings) -> Transcriber:
    """Select speech transcription adapter from settings (mock by default)."""
    if settings.transcribe_backend == "aws":
        return AmazonTranscribeAdapter(settings)
    return MockTranscribeAdapter()


def build_vision_reasoner(settings: Settings) -> VisionReasoner:
    """Select multimodal vision adapter from settings (mock by default)."""
    if settings.bedrock_backend == "aws":
        return AmazonBedrockVisionAdapter(settings)
    return MockBedrockVisionAdapter()


def build_ai_pipeline(settings: Settings) -> AIAnalysisPipeline:
    """Build configured AIAnalysisPipeline from environment settings."""
    is_mock = (
        settings.transcribe_backend == "mock"
        or settings.bedrock_backend == "mock"
    )
    return AIAnalysisPipeline(
        transcriber=build_transcriber(settings),
        vision_reasoner=build_vision_reasoner(settings),
        alignment_window_seconds=settings.frame_alignment_window_seconds,
        is_placeholder=is_mock,
    )

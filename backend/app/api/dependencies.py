from fastapi import Depends

from app.ai.factory import build_ai_pipeline
from app.ai.orchestrator import AIAnalysisPipeline
from app.core.config import Settings, get_settings
from app.services.processing_service import ProcessingService
from app.services.state_service import LocalStateService, StateService
from app.services.storage_service import LocalStorageService, StorageService
from app.video.pipeline import LocalVideoProcessor


def get_storage_service(
    settings: Settings = Depends(get_settings),
) -> StorageService:
    """Provide configured StorageService (defaults to local filesystem)."""
    return LocalStorageService(settings)


def get_state_service(
    settings: Settings = Depends(get_settings),
) -> StateService:
    """Provide configured StateService (defaults to local JSON store)."""
    return LocalStateService(settings)


def get_video_processor(
    settings: Settings = Depends(get_settings),
) -> LocalVideoProcessor:
    """Provide LocalVideoProcessor configured with Settings."""
    return LocalVideoProcessor(settings)


def get_ai_pipeline(
    settings: Settings = Depends(get_settings),
) -> AIAnalysisPipeline:
    """Provide AIAnalysisPipeline configured from environment adapter flags."""
    return build_ai_pipeline(settings)


def get_processing_service(
    settings: Settings = Depends(get_settings),
    state_service: StateService = Depends(get_state_service),
    video_processor: LocalVideoProcessor = Depends(get_video_processor),
    ai_pipeline: AIAnalysisPipeline = Depends(get_ai_pipeline),
) -> ProcessingService:
    """Provide ProcessingService wired with state, video processor, and AI pipeline."""
    return ProcessingService(state_service, video_processor, ai_pipeline, settings)

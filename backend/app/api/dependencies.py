from fastapi import Depends

from app.ai.exceptions import ConfigurationError
from app.ai.factory import build_ai_pipeline
from app.ai.pipeline import AndaazSePipeline
from app.core.config import Settings, get_settings
from app.services.processing_service import ProcessingService
from app.services.state_service import DynamoStateService, LocalStateService, StateService
from app.services.storage_service import LocalStorageService, S3StorageService, StorageService
from app.video.pipeline import LocalVideoProcessor


def get_storage_service(
    settings: Settings = Depends(get_settings),
) -> StorageService:
    """Provide configured StorageService (local filesystem by default, optional S3)."""
    if settings.storage_backend == "s3":
        return S3StorageService(settings)
    return LocalStorageService(settings)


def get_state_service(
    settings: Settings = Depends(get_settings),
) -> StateService:
    """Provide configured StateService (local JSON store by default, optional DynamoDB)."""
    if settings.repo_backend == "dynamodb":
        return DynamoStateService(settings)
    return LocalStateService(settings)


def get_video_processor(
    settings: Settings = Depends(get_settings),
) -> LocalVideoProcessor:
    """Provide LocalVideoProcessor configured with Settings."""
    return LocalVideoProcessor(settings)


def get_ai_pipeline(
    settings: Settings = Depends(get_settings),
) -> AndaazSePipeline | None:
    """Provide AndaazSePipeline, or defer ConfigurationError to ProcessingService for clean 503s."""
    try:
        return build_ai_pipeline(settings)
    except ConfigurationError:
        return None


def get_processing_service(
    settings: Settings = Depends(get_settings),
    state_service: StateService = Depends(get_state_service),
    storage_service: StorageService = Depends(get_storage_service),
    video_processor: LocalVideoProcessor = Depends(get_video_processor),
    ai_pipeline: AndaazSePipeline | None = Depends(get_ai_pipeline),
) -> ProcessingService:
    """Provide ProcessingService wired with state, storage, video processor, and AI pipeline."""
    return ProcessingService(
        state_service=state_service,
        storage_service=storage_service,
        video_processor=video_processor,
        settings=settings,
        ai_pipeline=ai_pipeline,
    )

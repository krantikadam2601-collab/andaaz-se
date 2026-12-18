from fastapi import Depends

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


def get_processing_service(
    state_service: StateService = Depends(get_state_service),
    video_processor: LocalVideoProcessor = Depends(get_video_processor),
) -> ProcessingService:
    """Provide ProcessingService wired with configured state and video processor."""
    return ProcessingService(state_service, video_processor)

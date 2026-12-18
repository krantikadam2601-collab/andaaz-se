from fastapi import Depends

from app.core.config import Settings, get_settings
from app.services.processing_service import ProcessingService
from app.services.state_service import LocalStateService, StateService
from app.services.storage_service import LocalStorageService, StorageService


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


def get_processing_service(
    state_service: StateService = Depends(get_state_service),
) -> ProcessingService:
    """Provide ProcessingService wired with configured StateService."""
    return ProcessingService(state_service)

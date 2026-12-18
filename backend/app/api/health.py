from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.models.common import AdapterStatus, HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service health and active adapter configuration."""
    is_local_only = (
        settings.storage_backend == "local"
        and settings.repo_backend == "local"
        and settings.transcribe_backend == "mock"
        and settings.bedrock_backend == "mock"
    )
    return HealthResponse(
        status="ok",
        service="andaaz-se-backend",
        version=settings.app_version,
        environment=settings.environment,
        mode="local-mock" if is_local_only else "hybrid-aws",
        adapters=AdapterStatus(
            storage=settings.storage_backend,
            repository=settings.repo_backend,
            transcribe=settings.transcribe_backend,
            bedrock=settings.bedrock_backend,
        ),
    )

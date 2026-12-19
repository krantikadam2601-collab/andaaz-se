from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, UploadFile, status

from app.api.dependencies import (
    get_processing_service,
    get_state_service,
    get_storage_service,
)
from app.core.config import Settings, get_settings
from app.models.transcript import TranscriptResponse
from app.models.video import ProcessResponse, StatusResponse, UploadResponse
from app.services.processing_service import ProcessingService
from app.services.state_service import StateService
from app.services.storage_service import StorageService

router = APIRouter(tags=["videos"])


@router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_video(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    language_code: str | None = Form(default=None),
    settings: Settings = Depends(get_settings),
    storage_service: StorageService = Depends(get_storage_service),
    state_service: StateService = Depends(get_state_service),
) -> UploadResponse:
    """Validate and store a video locally (or in S3 when STORAGE_BACKEND=s3)."""
    stored = await storage_service.save_upload(file)
    resolved_title = (title or "").strip() or Path(str(stored["filename"])).stem
    resolved_language = (language_code or "").strip() or settings.transcribe_language_code

    record = state_service.create_record(
        video_id=str(stored["video_id"]),
        filename=str(stored["filename"]),
        title=resolved_title,
        content_type=str(stored["content_type"]),
        size_bytes=int(stored["size_bytes"]),
        language_code=resolved_language,
        storage_path=str(stored["storage_path"]),
    )

    return UploadResponse(
        video_id=record["video_id"],
        filename=record["filename"],
        title=record["title"],
        content_type=record["content_type"],
        size_bytes=record["size_bytes"],
        language_code=record["language_code"],
        status=record["status"],
        created_at=record["created_at"],
    )


@router.post(
    "/process/{video_id}",
    response_model=ProcessResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def process_video(
    video_id: str,
    background_tasks: BackgroundTasks,
    interval_seconds: float | None = Query(
        default=None,
        gt=0.0,
        le=60.0,
        description="Optional frame sampling interval in seconds.",
    ),
    background: bool = Query(
        default=True,
        description="Run processing in the background (default) or synchronously.",
    ),
    processing_service: ProcessingService = Depends(get_processing_service),
) -> ProcessResponse:
    """Trigger local video processing and multimodal AI pipeline for an uploaded video."""
    if background:
        return processing_service.enqueue_processing(
            video_id,
            background_tasks,
            interval_seconds=interval_seconds,
        )
    return processing_service.process_video(
        video_id,
        interval_seconds=interval_seconds,
    )


@router.get("/status/{video_id}", response_model=StatusResponse)
def get_video_status(
    video_id: str,
    processing_service: ProcessingService = Depends(get_processing_service),
) -> StatusResponse:
    """Fetch processing status and metadata for a video."""
    return processing_service.get_status(video_id)


@router.get("/transcript/{video_id}", response_model=TranscriptResponse)
def get_video_transcript(
    video_id: str,
    processing_service: ProcessingService = Depends(get_processing_service),
) -> TranscriptResponse:
    """Fetch verbatim spoken transcript and separate context-enriched interpretation."""
    return processing_service.get_transcript(video_id)

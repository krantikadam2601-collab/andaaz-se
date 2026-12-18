from pathlib import Path

from fastapi import HTTPException, status

from app.ai.exceptions import AIConfigurationError, AIPipelineError
from app.ai.orchestrator import AIAnalysisPipeline
from app.core.config import Settings
from app.models.common import (
    AdapterStatus,
    SampledFrame,
    VideoMetadata,
    VideoStatus,
)
from app.models.transcript import TranscriptResponse
from app.models.video import ProcessResponse, StatusResponse
from app.services.state_service import StateService, utc_now
from app.video.exceptions import FFmpegNotFoundError, VideoProcessingError
from app.video.pipeline import LocalVideoProcessor


class ProcessingService:
    """Coordinates local video processing, speech transcription, and vision reasoning."""

    def __init__(
        self,
        state_service: StateService,
        video_processor: LocalVideoProcessor,
        ai_pipeline: AIAnalysisPipeline,
        settings: Settings,
    ) -> None:
        self._state = state_service
        self._video_processor = video_processor
        self._ai_pipeline = ai_pipeline
        self._settings = settings

    def process_video(
        self,
        video_id: str,
        *,
        interval_seconds: float | None = None,
    ) -> ProcessResponse:
        """Run FFmpeg/OpenCV extraction followed by Transcribe + Bedrock vision reasoning."""
        record = self._state.get_record(video_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Video '{video_id}' not found.",
            )

        storage_path = Path(str(record["storage_path"]))
        if not storage_path.is_file():
            error_msg = f"Uploaded video file missing at '{storage_path}'."
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="source_file_missing",
                error=error_msg,
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error_msg,
            )

        self._state.update_status(
            video_id,
            status=VideoStatus.PROCESSING,
            progress_stage="extracting_media",
            error=None,
        )

        try:
            processing_result = self._video_processor.process(
                video_id=video_id,
                video_path=storage_path,
                interval_seconds=interval_seconds,
            )
        except FFmpegNotFoundError as exc:
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="video_processing_failed",
                error=str(exc),
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(exc),
            ) from exc
        except (VideoProcessingError, ValueError) as exc:
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="video_processing_failed",
                error=str(exc),
            )
            raise HTTPException(
                status_code=getattr(
                    status,
                    "HTTP_422_UNPROCESSABLE_CONTENT",
                    422,
                ),
                detail=str(exc),
            ) from exc
        except Exception as exc:
            error_msg = f"Unexpected video processing error: {exc}"
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="video_processing_failed",
                error=error_msg,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=error_msg,
            ) from exc

        self._state.save_processing_result(video_id, processing_result)

        audio_path = (
            Path(processing_result.metadata.audio_path)
            if processing_result.metadata.audio_path
            else None
        )

        try:
            self._state.update_status(
                video_id,
                status=VideoStatus.PROCESSING,
                progress_stage="transcribing_audio",
            )
            spoken_transcript = self._ai_pipeline.transcribe(
                audio_path,
                video_id=video_id,
                language_code=str(record["language_code"]),
                duration_seconds=processing_result.metadata.duration_seconds,
            )

            self._state.update_status(
                video_id,
                status=VideoStatus.PROCESSING,
                progress_stage="analyzing_frames_and_reasoning",
            )
            ai_result = self._ai_pipeline.reason(
                spoken_transcript=spoken_transcript,
                frames=processing_result.frames,
            )
        except AIConfigurationError as exc:
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="ai_configuration_error",
                error=str(exc),
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
        except AIPipelineError as exc:
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="ai_pipeline_failed",
                error=str(exc),
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from exc
        except Exception as exc:
            error_msg = f"Unexpected AI pipeline error: {exc}"
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="ai_pipeline_failed",
                error=error_msg,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=error_msg,
            ) from exc

        transcript = TranscriptResponse(
            video_id=record["video_id"],
            title=record["title"],
            status=VideoStatus.COMPLETED,
            is_placeholder=ai_result.is_placeholder,
            language_code=record["language_code"],
            generated_at=utc_now(),
            adapters=AdapterStatus(
                storage=self._settings.storage_backend,
                repository=self._settings.repo_backend,
                transcribe=self._settings.transcribe_backend,
                bedrock=self._settings.bedrock_backend,
            ),
            frame_analyses=ai_result.frame_analyses,
            spoken_transcript=ai_result.spoken_transcript,
            enriched_interpretations=ai_result.enriched_interpretations,
        )
        self._state.save_transcript(video_id, transcript)

        updated = self._state.update_status(
            video_id,
            status=VideoStatus.COMPLETED,
            progress_stage="completed",
            is_placeholder=ai_result.is_placeholder,
        )

        adapter_note = (
            "mock Transcribe + Bedrock vision adapters"
            if ai_result.is_placeholder
            else "Amazon Transcribe + Amazon Bedrock adapters"
        )
        return ProcessResponse(
            video_id=video_id,
            status=VideoStatus(updated["status"]),
            progress_stage=updated["progress_stage"],
            is_placeholder=ai_result.is_placeholder,
            message=f"Video processing and multimodal analysis completed using {adapter_note}.",
            output_dir=processing_result.output_dir,
            metadata=processing_result.metadata,
            frame_count_sampled=len(processing_result.frames),
            updated_at=updated["updated_at"],
        )

    def get_status(self, video_id: str) -> StatusResponse:
        """Return current processing status and extracted media metadata for a video."""
        record = self._state.get_record(video_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Video '{video_id}' not found.",
            )

        raw_metadata = record.get("metadata")
        raw_frames = record.get("sampled_frames", [])

        return StatusResponse(
            video_id=record["video_id"],
            title=record["title"],
            filename=record["filename"],
            status=VideoStatus(record["status"]),
            progress_stage=record["progress_stage"],
            is_placeholder=record.get("is_placeholder", True),
            error=record.get("error"),
            output_dir=record.get("output_dir"),
            metadata=VideoMetadata.model_validate(raw_metadata) if raw_metadata else None,
            sampled_frames=[SampledFrame.model_validate(frame) for frame in raw_frames],
            created_at=record["created_at"],
            updated_at=record["updated_at"],
        )

    def get_transcript(self, video_id: str) -> TranscriptResponse:
        """Return verbatim spoken transcript and separate context-enriched interpretation."""
        record = self._state.get_record(video_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Video '{video_id}' not found.",
            )

        current_status = VideoStatus(record["status"])
        if current_status != VideoStatus.COMPLETED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Transcript is not ready (current status: '{current_status.value}'). Call POST /process/{video_id} first.",
            )

        transcript = self._state.get_transcript(video_id)
        if transcript is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transcript data missing for video '{video_id}'.",
            )
        return transcript

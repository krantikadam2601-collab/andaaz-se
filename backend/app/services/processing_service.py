import logging
from pathlib import Path

from fastapi import BackgroundTasks, HTTPException, status

from app.ai.exceptions import ConfigurationError, PipelineError
from app.ai.factory import (
    build_ai_pipeline,
    run_video_ai_analysis,
    to_transcript_response,
)
from app.ai.pipeline import AndaazSePipeline
from app.core.config import Settings
from app.models.common import (
    SampledFrame,
    VideoMetadata,
    VideoStatus,
)
from app.models.transcript import TranscriptResponse
from app.models.video import ProcessResponse, StatusResponse
from app.services.state_service import StateService, utc_now
from app.services.storage_service import StorageService
from app.video.exceptions import FFmpegNotFoundError, VideoProcessingError
from app.video.pipeline import LocalVideoProcessor

logger = logging.getLogger(__name__)


class ProcessingService:
    """Coordinates background video processing, AI transcription/vision, and status tracking."""

    def __init__(
        self,
        state_service: StateService,
        storage_service: StorageService,
        video_processor: LocalVideoProcessor,
        settings: Settings,
        ai_pipeline: AndaazSePipeline | None = None,
    ) -> None:
        self._state = state_service
        self._storage = storage_service
        self._video_processor = video_processor
        self._settings = settings
        self._ai_pipeline = ai_pipeline

    def _validate_aws_ai_config(self) -> None:
        """Fail fast before media extraction or paid AWS calls if config is incomplete."""
        if self._settings.transcribe_backend == "aws" and not self._settings.s3_bucket_name.strip():
            raise ConfigurationError(
                "S3_BUCKET_NAME must be configured when using Amazon Transcribe with local audio."
            )
        uses_bedrock = (
            self._settings.bedrock_backend == "aws"
            or self._settings.interpretation_provider in {"aws", "bedrock"}
        )
        if uses_bedrock and not self._settings.bedrock_model_id.strip():
            raise ConfigurationError(
                "BEDROCK_MODEL_ID must be configured when using Amazon Bedrock vision (e.g. amazon.nova-lite-v1:0)."
            )

    def _is_mock_mode(self) -> bool:
        return self._settings.uses_mock_ai

    def enqueue_processing(
        self,
        video_id: str,
        background_tasks: BackgroundTasks,
        *,
        interval_seconds: float | None = None,
    ) -> ProcessResponse:
        """Validate source video and schedule processing in a FastAPI background task."""
        record = self._state.get_record(video_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Video '{video_id}' not found.",
            )

        try:
            local_path = self._storage.ensure_local_video(
                video_id, str(record["storage_path"])
            )
        except HTTPException:
            raise
        except Exception as exc:
            error_msg = f"Unable to access source video: {exc}"
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="source_file_missing",
                error=error_msg,
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=error_msg,
            ) from exc

        if not local_path.is_file():
            error_msg = f"Uploaded video file missing at '{local_path}'."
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

        updated = self._state.update_status(
            video_id,
            status=VideoStatus.QUEUED,
            progress_stage="queued",
            error=None,
            is_placeholder=self._is_mock_mode(),
        )

        background_tasks.add_task(
            self.run_processing_job,
            video_id,
            interval_seconds=interval_seconds,
            raise_on_error=False,
        )

        return ProcessResponse(
            video_id=video_id,
            status=VideoStatus(updated["status"]),
            progress_stage=updated["progress_stage"],
            is_placeholder=self._is_mock_mode(),
            message="Video processing queued in background. Poll GET /status/{video_id} for updates.",
            updated_at=updated["updated_at"],
        )

    def process_video(
        self,
        video_id: str,
        *,
        interval_seconds: float | None = None,
    ) -> ProcessResponse:
        """Run video processing and AI pipeline synchronously."""
        return self.run_processing_job(
            video_id,
            interval_seconds=interval_seconds,
            raise_on_error=True,
        )

    def run_processing_job(
        self,
        video_id: str,
        *,
        interval_seconds: float | None = None,
        raise_on_error: bool = False,
    ) -> ProcessResponse:
        """Execute FFmpeg/OpenCV extraction + multimodal AI pipeline for a video."""
        record = self._state.get_record(video_id)
        if record is None:
            if raise_on_error:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Video '{video_id}' not found.",
                )
            return ProcessResponse(
                video_id=video_id,
                status=VideoStatus.FAILED,
                progress_stage="record_missing",
                is_placeholder=self._is_mock_mode(),
                message=f"Video '{video_id}' not found.",
                updated_at=utc_now(),
            )

        try:
            storage_path = self._storage.ensure_local_video(
                video_id, str(record["storage_path"])
            )
        except Exception as exc:
            error_msg = f"Failed to retrieve source video: {exc}"
            updated = self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="source_file_missing",
                error=error_msg,
            )
            if raise_on_error:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=error_msg,
                ) from exc
            return ProcessResponse(
                video_id=video_id,
                status=VideoStatus.FAILED,
                progress_stage=updated["progress_stage"],
                is_placeholder=self._is_mock_mode(),
                message=error_msg,
                updated_at=updated["updated_at"],
            )

        if not storage_path.is_file():
            error_msg = f"Uploaded video file missing at '{storage_path}'."
            updated = self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="source_file_missing",
                error=error_msg,
            )
            if raise_on_error:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=error_msg,
                )
            return ProcessResponse(
                video_id=video_id,
                status=VideoStatus.FAILED,
                progress_stage=updated["progress_stage"],
                is_placeholder=self._is_mock_mode(),
                message=error_msg,
                updated_at=updated["updated_at"],
            )

        try:
            self._validate_aws_ai_config()
        except ConfigurationError as exc:
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="ai_configuration_error",
                error=str(exc),
                is_placeholder=self._is_mock_mode(),
            )
            if raise_on_error:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=str(exc),
                ) from exc
            logger.warning("AI configuration error for %s: %s", video_id, exc)
            return self._failed_process_response(video_id, "ai_configuration_error", str(exc))

        self._state.update_status(
            video_id,
            status=VideoStatus.PROCESSING,
            progress_stage="extracting_media",
            error=None,
            is_placeholder=self._is_mock_mode(),
        )

        try:
            processing_result = self._video_processor.process(
                video_id=video_id,
                video_path=storage_path,
                interval_seconds=interval_seconds,
            )
            synced_uris = self._storage.sync_processed_dir(
                video_id, Path(processing_result.output_dir)
            )
        except FFmpegNotFoundError as exc:
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="video_processing_failed",
                error=str(exc),
            )
            if raise_on_error:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=str(exc),
                ) from exc
            logger.exception("FFmpeg missing during processing for %s", video_id)
            return self._failed_process_response(video_id, "video_processing_failed", str(exc))
        except (VideoProcessingError, ValueError) as exc:
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="video_processing_failed",
                error=str(exc),
            )
            if raise_on_error:
                raise HTTPException(
                    status_code=getattr(
                        status,
                        "HTTP_422_UNPROCESSABLE_CONTENT",
                        422,
                    ),
                    detail=str(exc),
                ) from exc
            logger.warning("Video processing failed for %s: %s", video_id, exc)
            return self._failed_process_response(video_id, "video_processing_failed", str(exc))
        except Exception as exc:
            error_msg = f"Unexpected video processing error: {exc}"
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="video_processing_failed",
                error=error_msg,
            )
            if raise_on_error:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=error_msg,
                ) from exc
            logger.exception("Unexpected video processing error for %s", video_id)
            return self._failed_process_response(video_id, "video_processing_failed", error_msg)

        self._state.save_processing_result(video_id, processing_result)

        def _on_stage(stage: str) -> None:
            self._state.update_status(
                video_id,
                status=VideoStatus.PROCESSING,
                progress_stage=stage,
            )

        try:
            pipeline = self._ai_pipeline or build_ai_pipeline(
                self._settings,
                language_code=str(record["language_code"]),
            )
            detailed = run_video_ai_analysis(
                pipeline=pipeline,
                video_id=video_id,
                video_result=processing_result,
                language_code=str(record["language_code"]),
                audio_uri=(synced_uris or {}).get("audio.wav"),
                frame_sample_interval_seconds=interval_seconds,
                stage_callback=_on_stage,
            )
        except ConfigurationError as exc:
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="ai_configuration_error",
                error=str(exc),
            )
            if raise_on_error:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=str(exc),
                ) from exc
            logger.warning("AI configuration error for %s: %s", video_id, exc)
            return self._failed_process_response(video_id, "ai_configuration_error", str(exc))
        except PipelineError as exc:
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="ai_pipeline_failed",
                error=str(exc),
            )
            if raise_on_error:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=str(exc),
                ) from exc
            logger.warning("AI pipeline error for %s: %s", video_id, exc)
            return self._failed_process_response(video_id, "ai_pipeline_failed", str(exc))
        except Exception as exc:
            error_msg = f"Unexpected AI pipeline error: {exc}"
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="ai_pipeline_failed",
                error=error_msg,
            )
            if raise_on_error:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=error_msg,
                ) from exc
            logger.exception("Unexpected AI error for %s", video_id)
            return self._failed_process_response(video_id, "ai_pipeline_failed", error_msg)

        if detailed.output.status == "failed":
            error_msg = "Speech transcription produced no usable segments."
            self._state.update_status(
                video_id,
                status=VideoStatus.FAILED,
                progress_stage="ai_pipeline_failed",
                error=error_msg,
            )
            if raise_on_error:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=error_msg,
                )
            return self._failed_process_response(video_id, "ai_pipeline_failed", error_msg)

        transcript = to_transcript_response(
            video_id=record["video_id"],
            title=record["title"],
            language_code=record["language_code"],
            generated_at=utc_now(),
            settings=self._settings,
            detailed=detailed,
        )
        self._state.save_transcript(video_id, transcript)

        is_incomplete = detailed.output.status == "incomplete"
        incomplete_error = None
        if is_incomplete:
            notes = [
                seg.uncertainty
                for seg in transcript.enriched_interpretations
                if seg.uncertainty and "Visual analysis unavailable" in seg.uncertainty
            ]
            incomplete_error = (
                notes[0]
                if notes
                else "Visual analysis failed; only verbatim speech transcription is available."
            )

        final_status = VideoStatus.INCOMPLETE if is_incomplete else VideoStatus.COMPLETED
        final_stage = "incomplete_vision" if is_incomplete else "completed"
        updated = self._state.update_status(
            video_id,
            status=final_status,
            progress_stage=final_stage,
            error=incomplete_error,
            is_placeholder=transcript.is_placeholder,
        )

        adapter_note = (
            "mock Transcribe + Vision adapters (no real video/audio analysis)"
            if transcript.is_placeholder
            else "Amazon Transcribe + Amazon Bedrock adapters"
        )
        message = (
            f"Transcription preserved, but visual analysis failed: {incomplete_error}"
            if is_incomplete
            else f"Video processing and multimodal analysis completed using {adapter_note}."
        )
        return ProcessResponse(
            video_id=video_id,
            status=VideoStatus(updated["status"]),
            progress_stage=updated["progress_stage"],
            is_placeholder=transcript.is_placeholder,
            message=message,
            output_dir=processing_result.output_dir,
            metadata=processing_result.metadata,
            frame_count_sampled=len(processing_result.frames),
            updated_at=updated["updated_at"],
        )

    def _failed_process_response(
        self,
        video_id: str,
        stage: str,
        message: str,
    ) -> ProcessResponse:
        return ProcessResponse(
            video_id=video_id,
            status=VideoStatus.FAILED,
            progress_stage=stage,
            is_placeholder=self._is_mock_mode(),
            message=message,
            updated_at=utc_now(),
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
        if current_status not in {VideoStatus.COMPLETED, VideoStatus.INCOMPLETE}:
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

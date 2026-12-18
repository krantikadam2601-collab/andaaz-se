from pathlib import Path

from fastapi import HTTPException, status

from app.models.common import (
    SampledFrame,
    VideoMetadata,
    VideoProcessingResult,
    VideoStatus,
    VisualEvidence,
)
from app.models.transcript import (
    EnrichedInterpretation,
    SpokenSegment,
    SpokenTranscript,
    TranscriptResponse,
)
from app.models.video import ProcessResponse, StatusResponse
from app.services.state_service import StateService, utc_now
from app.video.exceptions import FFmpegNotFoundError, VideoProcessingError
from app.video.pipeline import LocalVideoProcessor


class ProcessingService:
    """Coordinates local video processing and placeholder transcript generation."""

    def __init__(
        self,
        state_service: StateService,
        video_processor: LocalVideoProcessor,
    ) -> None:
        self._state = state_service
        self._video_processor = video_processor

    def process_video(
        self,
        video_id: str,
        *,
        interval_seconds: float | None = None,
    ) -> ProcessResponse:
        """Run FFmpeg/OpenCV extraction and generate placeholder transcript output."""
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

        self._state.update_status(
            video_id,
            status=VideoStatus.PROCESSING,
            progress_stage="generating_placeholder_transcript",
        )

        transcript = self._build_placeholder_transcript(record, processing_result)
        self._state.save_transcript(video_id, transcript)

        updated = self._state.update_status(
            video_id,
            status=VideoStatus.COMPLETED,
            progress_stage="video_processed_placeholder_transcript",
        )

        return ProcessResponse(
            video_id=video_id,
            status=VideoStatus(updated["status"]),
            progress_stage=updated["progress_stage"],
            is_placeholder=True,
            message=(
                "Local video processing completed (FFmpeg audio + OpenCV frames). "
                "Transcript uses placeholder AI output until the AI pipeline is wired."
            ),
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

    def _build_placeholder_transcript(
        self,
        record: dict,
        processing_result: VideoProcessingResult,
    ) -> TranscriptResponse:
        frames = processing_result.frames
        first_frame = frames[0] if frames else None
        second_frame = frames[1] if len(frames) > 1 else first_frame

        duration = processing_result.metadata.duration_seconds
        seg1_end = min(3.1, max(0.5, round(duration * 0.5, 2))) if duration > 0 else 3.1
        seg2_start = min(seg1_end + 0.2, duration) if duration > 0 else 4.5
        seg2_end = max(seg2_start, round(duration, 2)) if duration > 0 else 6.4

        segments = [
            SpokenSegment(
                segment_id="seg_001",
                start_time=0.0 if duration <= 3.1 else 1.2,
                end_time=seg1_end,
                text="Add a little more.",
                speaker_label="spk_0",
                confidence=0.96,
            ),
            SpokenSegment(
                segment_id="seg_002",
                start_time=seg2_start,
                end_time=seg2_end,
                text="Put that over there.",
                speaker_label="spk_0",
                confidence=0.93,
            ),
        ]

        enriched = [
            EnrichedInterpretation(
                interpretation_id="interp_001",
                spoken_segment_id="seg_001",
                start_time=segments[0].start_time,
                end_time=segments[0].end_time,
                original_text=segments[0].text,
                enriched_text="Add a little more sugar to the mixing bowl.",
                context_added=True,
                visual_evidence=[
                    VisualEvidence(
                        timestamp=first_frame.timestamp if first_frame else 0.0,
                        frame_id=first_frame.frame_id if first_frame else "placeholder_frame_0001",
                        category="action",
                        observation="[Placeholder] Person spooning white granular sugar into a mixing bowl.",
                    )
                ],
                confidence=0.89,
                uncertainty=None,
            ),
            EnrichedInterpretation(
                interpretation_id="interp_002",
                spoken_segment_id="seg_002",
                start_time=segments[1].start_time,
                end_time=segments[1].end_time,
                original_text=segments[1].text,
                enriched_text="Put that over there.",
                context_added=False,
                visual_evidence=[
                    VisualEvidence(
                        timestamp=second_frame.timestamp if second_frame else seg2_start,
                        frame_id=second_frame.frame_id if second_frame else "placeholder_frame_0002",
                        category="gesture",
                        observation="[Placeholder] Hand pointing off-camera; target surface is not visible.",
                    )
                ],
                confidence=0.42,
                uncertainty="Target object and destination are outside the visible frame; literal spoken wording preserved.",
            ),
        ]

        return TranscriptResponse(
            video_id=record["video_id"],
            title=record["title"],
            status=VideoStatus.COMPLETED,
            is_placeholder=True,
            language_code=record["language_code"],
            generated_at=utc_now(),
            spoken_transcript=SpokenTranscript(
                language_code=record["language_code"],
                full_text=" ".join(segment.text for segment in segments),
                segments=segments,
            ),
            enriched_interpretations=enriched,
        )

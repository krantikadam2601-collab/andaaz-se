from fastapi import HTTPException, status

from app.models.common import VideoStatus, VisualEvidence
from app.models.transcript import (
    EnrichedInterpretation,
    SpokenSegment,
    SpokenTranscript,
    TranscriptResponse,
)
from app.models.video import ProcessResponse, StatusResponse
from app.services.state_service import StateService, utc_now


class ProcessingService:
    """Placeholder processing orchestrator until the real AI/video pipeline is integrated."""

    def __init__(self, state_service: StateService) -> None:
        self._state = state_service

    def process_video(self, video_id: str) -> ProcessResponse:
        """Simulate processing and generate deterministic placeholder transcript output."""
        record = self._state.get_record(video_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Video '{video_id}' not found.",
            )

        self._state.update_status(
            video_id,
            status=VideoStatus.PROCESSING,
            progress_stage="placeholder_pipeline",
        )

        transcript = self._build_placeholder_transcript(record)
        self._state.save_transcript(video_id, transcript)

        updated = self._state.update_status(
            video_id,
            status=VideoStatus.COMPLETED,
            progress_stage="placeholder_completed",
        )

        return ProcessResponse(
            video_id=video_id,
            status=VideoStatus(updated["status"]),
            progress_stage=updated["progress_stage"],
            is_placeholder=True,
            message="Placeholder processing completed. Real FFmpeg/OpenCV/Transcribe/Bedrock pipeline not yet wired.",
            updated_at=updated["updated_at"],
        )

    def get_status(self, video_id: str) -> StatusResponse:
        """Return current processing status for an uploaded video."""
        record = self._state.get_record(video_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Video '{video_id}' not found.",
            )

        return StatusResponse(
            video_id=record["video_id"],
            title=record["title"],
            filename=record["filename"],
            status=VideoStatus(record["status"]),
            progress_stage=record["progress_stage"],
            is_placeholder=record.get("is_placeholder", True),
            error=record.get("error"),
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

    def _build_placeholder_transcript(self, record: dict) -> TranscriptResponse:
        segments = [
            SpokenSegment(
                segment_id="seg_001",
                start_time=1.2,
                end_time=3.1,
                text="Add a little more.",
                speaker_label="spk_0",
                confidence=0.96,
            ),
            SpokenSegment(
                segment_id="seg_002",
                start_time=4.5,
                end_time=6.4,
                text="Put that over there.",
                speaker_label="spk_0",
                confidence=0.93,
            ),
        ]

        enriched = [
            EnrichedInterpretation(
                interpretation_id="interp_001",
                spoken_segment_id="seg_001",
                start_time=1.2,
                end_time=3.1,
                original_text=segments[0].text,
                enriched_text="Add a little more sugar to the mixing bowl.",
                context_added=True,
                visual_evidence=[
                    VisualEvidence(
                        timestamp=2.0,
                        frame_id="placeholder_frame_0001",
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
                start_time=4.5,
                end_time=6.4,
                original_text=segments[1].text,
                enriched_text="Put that over there.",
                context_added=False,
                visual_evidence=[
                    VisualEvidence(
                        timestamp=5.2,
                        frame_id="placeholder_frame_0002",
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

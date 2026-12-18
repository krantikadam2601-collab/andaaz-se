import json
from pathlib import Path
import time
from typing import Any
from uuid import uuid4

import httpx

from app.ai.exceptions import AIConfigurationError, TranscriptionError
from app.core.config import Settings
from app.models.transcript import SpokenSegment, SpokenTranscript


class MockTranscribeAdapter:
    """Deterministic local speech-to-text mock (zero AWS credentials required)."""

    def transcribe(
        self,
        audio_path: Path | None,
        *,
        video_id: str,
        language_code: str,
        duration_seconds: float,
    ) -> SpokenTranscript:
        if audio_path is None:
            return SpokenTranscript(
                language_code=language_code,
                full_text="",
                segments=[],
            )

        if not audio_path.is_file():
            raise TranscriptionError(f"Extracted audio file missing at '{audio_path}'.")

        duration = max(0.0, round(duration_seconds, 2))
        seg1_start = 0.0 if duration <= 3.1 else 1.2
        seg1_end = min(3.1, max(0.5, round(duration * 0.5, 2))) if duration > 0 else 3.1
        seg2_start = min(round(seg1_end + 0.2, 2), duration) if duration > 0 else 4.5
        seg2_end = max(seg2_start, duration) if duration > 0 else 6.4

        segments = [
            SpokenSegment(
                segment_id="seg_001",
                start_time=seg1_start,
                end_time=seg1_end,
                text="Add a little more.",
                speaker_label="spk_0",
                confidence=0.96,
            ),
            SpokenSegment(
                segment_id="seg_002",
                start_time=seg2_start,
                end_time=seg2_end if duration < 6.0 else round(min(duration - 0.5, seg2_start + 1.9), 2),
                text="Put that over there.",
                speaker_label="spk_0",
                confidence=0.93,
            ),
        ]

        if duration >= 6.0:
            seg3_start = round(segments[1].end_time + 0.3, 2)
            if seg3_start < duration:
                segments.append(
                    SpokenSegment(
                        segment_id="seg_003",
                        start_time=seg3_start,
                        end_time=duration,
                        text="Stir it gently until combined.",
                        speaker_label="spk_0",
                        confidence=0.95,
                    )
                )

        return SpokenTranscript(
            language_code=language_code,
            full_text=" ".join(segment.text for segment in segments),
            segments=segments,
        )


def _parse_transcribe_payload(
    payload: dict[str, Any],
    language_code: str,
) -> SpokenTranscript:
    """Parse Amazon Transcribe JSON output into immutable SpokenSegment objects."""
    results = payload.get("results", {})
    audio_segments = results.get("audio_segments") or []
    items = results.get("items") or []

    item_confidences: list[float] = []
    for item in items:
        alts = item.get("alternatives") or []
        if alts and "confidence" in alts[0]:
            try:
                item_confidences.append(float(alts[0]["confidence"]))
            except (TypeError, ValueError):
                pass
    default_conf = (
        round(sum(item_confidences) / len(item_confidences), 3)
        if item_confidences
        else 0.9
    )

    segments: list[SpokenSegment] = []
    if audio_segments:
        for idx, raw_seg in enumerate(audio_segments, start=1):
            text = str(raw_seg.get("transcript", "")).strip()
            if not text:
                continue
            start_time = float(raw_seg.get("start_time", 0.0))
            end_time = max(start_time, float(raw_seg.get("end_time", start_time)))
            segments.append(
                SpokenSegment(
                    segment_id=f"seg_{idx:03d}",
                    start_time=round(start_time, 3),
                    end_time=round(end_time, 3),
                    text=text,
                    speaker_label=raw_seg.get("speaker_label"),
                    confidence=default_conf,
                )
            )
    else:
        transcripts = results.get("transcripts") or []
        full_text = str(transcripts[0].get("transcript", "")).strip() if transcripts else ""
        if full_text:
            timed_items = [
                item for item in items if item.get("type") == "pronunciation"
            ]
            start_time = (
                float(timed_items[0].get("start_time", 0.0)) if timed_items else 0.0
            )
            end_time = (
                float(timed_items[-1].get("end_time", start_time))
                if timed_items
                else start_time
            )
            segments.append(
                SpokenSegment(
                    segment_id="seg_001",
                    start_time=round(start_time, 3),
                    end_time=round(max(start_time, end_time), 3),
                    text=full_text,
                    speaker_label=None,
                    confidence=default_conf,
                )
            )

    return SpokenTranscript(
        language_code=language_code,
        full_text=" ".join(seg.text for seg in segments),
        segments=segments,
    )


class AmazonTranscribeAdapter:
    """Optional Amazon Transcribe speech-to-text adapter using boto3."""

    def __init__(
        self,
        settings: Settings,
        *,
        s3_client: Any = None,
        transcribe_client: Any = None,
    ) -> None:
        self._settings = settings
        self._s3_client = s3_client
        self._transcribe_client = transcribe_client

    def _get_clients(self) -> tuple[Any, Any]:
        if self._s3_client is not None and self._transcribe_client is not None:
            return self._s3_client, self._transcribe_client

        try:
            import boto3
        except ImportError as exc:
            raise AIConfigurationError(
                "boto3 is required when TRANSCRIBE_BACKEND=aws."
            ) from exc

        s3 = self._s3_client or boto3.client("s3", region_name=self._settings.aws_region)
        transcribe = self._transcribe_client or boto3.client(
            "transcribe", region_name=self._settings.aws_region
        )
        return s3, transcribe

    def transcribe(
        self,
        audio_path: Path | None,
        *,
        video_id: str,
        language_code: str,
        duration_seconds: float,
    ) -> SpokenTranscript:
        if audio_path is None:
            return SpokenTranscript(
                language_code=language_code,
                full_text="",
                segments=[],
            )

        if not self._settings.s3_bucket_name:
            raise AIConfigurationError(
                "S3_BUCKET_NAME must be configured when TRANSCRIBE_BACKEND=aws."
            )
        if not audio_path.is_file():
            raise TranscriptionError(f"Extracted audio file missing at '{audio_path}'.")

        s3_client, transcribe_client = self._get_clients()
        s3_key = f"transcribe-inputs/{video_id}/{audio_path.name}"
        media_uri = f"s3://{self._settings.s3_bucket_name}/{s3_key}"
        job_name = f"andaaz-se-{video_id}-{uuid4().hex[:8]}"

        try:
            s3_client.upload_file(
                str(audio_path),
                self._settings.s3_bucket_name,
                s3_key,
            )
            transcribe_client.start_transcription_job(
                TranscriptionJobName=job_name,
                Media={"MediaFileUri": media_uri},
                MediaFormat="wav",
                LanguageCode=language_code,
                Settings={"ShowSpeakerLabels": True, "MaxSpeakerLabels": 4},
            )

            deadline = time.monotonic() + self._settings.transcribe_timeout_seconds
            while True:
                job_resp = transcribe_client.get_transcription_job(
                    TranscriptionJobName=job_name
                )
                job = job_resp["TranscriptionJob"]
                status_val = job["TranscriptionJobStatus"]
                if status_val == "COMPLETED":
                    transcript_uri = job["Transcript"]["TranscriptFileUri"]
                    break
                if status_val == "FAILED":
                    reason = job.get("FailureReason", "Unknown Transcribe failure.")
                    raise TranscriptionError(f"Amazon Transcribe job failed: {reason}")
                if time.monotonic() >= deadline:
                    raise TranscriptionError(
                        f"Amazon Transcribe job '{job_name}' timed out."
                    )
                time.sleep(self._settings.transcribe_poll_interval_seconds)

            response = httpx.get(transcript_uri, timeout=30.0)
            response.raise_for_status()
            payload = response.json()
            return _parse_transcribe_payload(payload, language_code)
        except (AIConfigurationError, TranscriptionError):
            raise
        except Exception as exc:
            raise TranscriptionError(f"Amazon Transcribe error: {exc}") from exc

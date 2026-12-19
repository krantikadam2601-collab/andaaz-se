"""Speech transcription adapters (local mock and Amazon Transcribe).

All adapters preserve exact spoken words verbatim and return timestamped
TranscriptSegment objects without inventing text from visual observations.
"""

from __future__ import annotations

import json
from pathlib import Path
import time
from typing import Any, Protocol
import urllib.request

from .configuration import PipelineConfig
from .exceptions import ConfigurationError, TranscriptionError
from .schemas import TranscriptSegment


class TranscriptionAdapter(Protocol):
    """Provider-agnostic interface for timestamped speech transcription."""

    provider_name: str

    def transcribe(
        self,
        audio_path: str | Path | None,
        *,
        video_id: str,
        language_code: str | None = None,
        duration_seconds: float | None = None,
    ) -> list[TranscriptSegment]:
        """Return immutable verbatim timestamped segments for the given audio."""
        ...


class MockTranscriptionAdapter:
    """Credential-free mock transcription adapter for cooking demonstrations.

    All emitted segments are flagged with is_mock=True so mock output is
    always distinguishable from live cloud transcription.
    """

    provider_name = "mock"

    def __init__(self, segments: list[TranscriptSegment] | None = None) -> None:
        self._custom_segments = segments

    def transcribe(
        self,
        audio_path: str | Path | None,
        *,
        video_id: str,
        language_code: str | None = None,
        duration_seconds: float | None = None,
    ) -> list[TranscriptSegment]:
        _ = (audio_path, video_id, language_code)

        if self._custom_segments is not None:
            for seg in self._custom_segments:
                seg.validate()
            return list(self._custom_segments)

        # When running against a real short uploaded video (< 46s), place mock
        # segments cleanly inside the video's actual duration with separation so
        # sampled OpenCV frames align deterministically.
        if duration_seconds is not None and duration_seconds > 0 and duration_seconds < 46.0:
            dur = round(duration_seconds, 2)
            seg1_end = round(min(1.5, max(0.3, dur * 0.2)), 2)
            seg2_start = round(min(dur, max(seg1_end + 0.6, dur * 0.5)), 2)
            return [
                TranscriptSegment(
                    timestamp_start=0.0,
                    timestamp_end=seg1_end,
                    text="Add a little more",
                    confidence=None,
                    speaker_label="spk_0",
                    is_mock=True,
                ),
                TranscriptSegment(
                    timestamp_start=seg2_start,
                    timestamp_end=max(seg2_start, dur),
                    text="Just a pinch of this one.",
                    confidence=None,
                    speaker_label="spk_0",
                    is_mock=True,
                ),
            ]

        return [
            TranscriptSegment(
                timestamp_start=2.0,
                timestamp_end=6.0,
                text="Keep it moving slowly so nothing sticks.",
                confidence=None,
                is_mock=True,
            ),
            TranscriptSegment(
                timestamp_start=12.0,
                timestamp_end=15.0,
                text="Add a little more",
                confidence=None,
                is_mock=True,
            ),
            TranscriptSegment(
                timestamp_start=21.0,
                timestamp_end=25.5,
                text="Turn it down right about here.",
                confidence=None,
                is_mock=True,
            ),
            TranscriptSegment(
                timestamp_start=31.0,
                timestamp_end=35.0,
                text="Just a pinch of this one.",
                confidence=None,
                is_mock=True,
            ),
            TranscriptSegment(
                timestamp_start=41.0,
                timestamp_end=46.0,
                text="Let it rest for two minutes before serving.",
                confidence=None,
                is_mock=True,
            ),
        ]


def _parse_transcribe_payload(payload: dict[str, Any]) -> list[TranscriptSegment]:
    """Parse Amazon Transcribe JSON output into verbatim timestamped segments."""
    results = payload.get("results") or {}
    raw_segments = results.get("audio_segments")
    segments: list[TranscriptSegment] = []

    if isinstance(raw_segments, list) and raw_segments:
        items = results.get("items") or []
        item_conf_by_time: list[tuple[float, float, float]] = []
        for item in items:
            if item.get("type") != "pronunciation":
                continue
            start_s = item.get("start_time")
            end_s = item.get("end_time")
            alts = item.get("alternatives") or []
            conf_s = alts[0].get("confidence") if alts else None
            if start_s is not None and end_s is not None and conf_s is not None:
                try:
                    item_conf_by_time.append((float(start_s), float(end_s), float(conf_s)))
                except ValueError:
                    continue

        for raw in raw_segments:
            text = str(raw.get("transcript", "")).strip()
            if not text:
                continue
            start_raw = raw.get("start_time")
            end_raw = raw.get("end_time")
            start = float(start_raw) if start_raw is not None else None
            end = float(end_raw) if end_raw is not None else None

            conf: float | None = None
            if start is not None and end is not None:
                confs = [
                    c for s, e, c in item_conf_by_time if s >= start - 1e-3 and e <= end + 1e-3
                ]
                if confs:
                    conf = round(sum(confs) / len(confs), 4)

            seg = TranscriptSegment(
                timestamp_start=start,
                timestamp_end=end,
                text=text,
                confidence=conf,
                speaker_label=raw.get("speaker_label"),
                is_mock=False,
            )
            seg.validate()
            segments.append(seg)
        return segments

    transcripts = results.get("transcripts") or []
    full_text = str(transcripts[0].get("transcript", "")).strip() if transcripts else ""
    if not full_text:
        return []

    items = [i for i in (results.get("items") or []) if i.get("type") == "pronunciation"]
    start = float(items[0]["start_time"]) if items and "start_time" in items[0] else None
    end = float(items[-1]["end_time"]) if items and "end_time" in items[-1] else None
    confs = []
    for item in items:
        alts = item.get("alternatives") or []
        if alts and "confidence" in alts[0]:
            try:
                confs.append(float(alts[0]["confidence"]))
            except (TypeError, ValueError):
                pass
    avg_conf = round(sum(confs) / len(confs), 4) if confs else None

    seg = TranscriptSegment(
        timestamp_start=start,
        timestamp_end=end,
        text=full_text,
        confidence=avg_conf,
        speaker_label=None,
        is_mock=False,
    )
    seg.validate()
    return [seg]


class AmazonTranscribeAdapter:
    """Amazon Transcribe batch transcription adapter (optional AWS mode)."""

    provider_name = "amazon_transcribe"

    def __init__(
        self,
        config: PipelineConfig,
        *,
        s3_client: Any = None,
        transcribe_client: Any = None,
    ) -> None:
        self._config = config
        self._s3_client = s3_client
        self._transcribe_client = transcribe_client

    @staticmethod
    def _import_boto3() -> Any:
        try:
            import boto3  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ConfigurationError(
                "boto3 is required for Amazon Transcribe mode. "
                "Install it with `pip install boto3` or use mock mode."
            ) from exc
        return boto3

    def _resolve_media_uri(self, audio_path: str | Path, video_id: str) -> tuple[str, str]:
        audio_str = str(audio_path)
        if audio_str.startswith("s3://"):
            suffix = Path(audio_str).suffix.lstrip(".").lower() or "wav"
            return audio_str, suffix

        local_path = Path(audio_str)
        if not local_path.exists() or not local_path.is_file():
            raise TranscriptionError(f"Audio file not found: {local_path}")
        if local_path.stat().st_size == 0:
            raise TranscriptionError(f"Audio file is empty: {local_path}")

        if not self._config.s3_bucket_name:
            raise ConfigurationError(
                "S3_BUCKET_NAME must be set when passing a local audio file to Amazon Transcribe."
            )

        media_format = local_path.suffix.lstrip(".").lower() or "wav"
        object_key = f"{self._config.s3_input_prefix.strip('/')}/{video_id}/{local_path.name}"
        s3 = self._s3_client or self._import_boto3().client(
            "s3", region_name=self._config.aws_region
        )
        try:
            s3.upload_file(str(local_path), self._config.s3_bucket_name, object_key)
        except Exception as exc:
            raise TranscriptionError(f"Failed to upload audio to S3: {exc}") from exc

        return f"s3://{self._config.s3_bucket_name}/{object_key}", media_format

    def transcribe(
        self,
        audio_path: str | Path | None,
        *,
        video_id: str,
        language_code: str | None = None,
        duration_seconds: float | None = None,
    ) -> list[TranscriptSegment]:
        _ = duration_seconds
        if audio_path is None:
            raise TranscriptionError("No audio input provided to Amazon Transcribe adapter.")

        media_uri, media_format = self._resolve_media_uri(audio_path, video_id)
        lang = language_code or self._config.language_code
        job_name = f"andaaz-se-{video_id}-{int(time.time())}"

        transcribe_client = self._transcribe_client or self._import_boto3().client(
            "transcribe", region_name=self._config.aws_region
        )
        try:
            transcribe_client.start_transcription_job(
                TranscriptionJobName=job_name,
                Media={"MediaFileUri": media_uri},
                MediaFormat=media_format,
                LanguageCode=lang,
                Settings={"ShowSpeakerLabels": True, "MaxSpeakerLabels": 4},
            )
        except Exception as exc:
            raise TranscriptionError(f"Failed to start Amazon Transcribe job: {exc}") from exc

        deadline = time.monotonic() + self._config.transcribe_timeout_seconds
        transcript_uri: str | None = None
        while time.monotonic() <= deadline:
            try:
                response = transcribe_client.get_transcription_job(TranscriptionJobName=job_name)
                job = response["TranscriptionJob"]
                status = job["TranscriptionJobStatus"]
            except Exception as exc:
                raise TranscriptionError(f"Error polling transcription job {job_name}: {exc}") from exc

            if status == "COMPLETED":
                transcript_uri = job.get("Transcript", {}).get("TranscriptFileUri")
                break
            if status == "FAILED":
                reason = job.get("FailureReason", "Unknown Amazon Transcribe failure")
                raise TranscriptionError(f"Amazon Transcribe job failed: {reason}")
            time.sleep(self._config.transcribe_poll_interval_seconds)

        if not transcript_uri:
            raise TranscriptionError(
                f"Amazon Transcribe job {job_name} timed out after "
                f"{self._config.transcribe_timeout_seconds}s."
            )

        try:
            with urllib.request.urlopen(transcript_uri, timeout=30) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            raise TranscriptionError(f"Failed to fetch transcript JSON from AWS: {exc}") from exc

        segments = _parse_transcribe_payload(payload)
        if not segments:
            raise TranscriptionError("Amazon Transcribe returned an empty transcript.")
        return segments


def create_transcription_adapter(config: PipelineConfig) -> TranscriptionAdapter:
    """Instantiate the configured transcription adapter."""
    if config.transcribe_provider == "mock":
        return MockTranscriptionAdapter()
    return AmazonTranscribeAdapter(config)

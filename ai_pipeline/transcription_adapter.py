"""Speech transcription adapters (local mock and Amazon Transcribe).

All adapters preserve exact spoken words verbatim and return timestamped
TranscriptSegment objects without inventing text from visual observations.
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path
from typing import Any, Protocol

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
    ) -> list[TranscriptSegment]:
        _ = (audio_path, video_id, language_code)

        if self._custom_segments is not None:
            for seg in self._custom_segments:
                seg.validate()
            return list(self._custom_segments)

        # Realistic cooking demonstration transcript (verbatim speech only)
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

            # Calculate real average word confidence from provider items when available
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

    # Fallback: build phrase segments from word-level pronunciation/punctuation items
    items = results.get("items") or []
    if not items:
        transcripts = results.get("transcripts") or []
        full = transcripts[0].get("transcript", "").strip() if transcripts else ""
        if full:
            return [TranscriptSegment(timestamp_start=None, timestamp_end=None, text=full)]
        return []

    current_words: list[str] = []
    current_confs: list[float] = []
    seg_start: float | None = None
    seg_end: float | None = None

    def flush() -> None:
        nonlocal current_words, current_confs, seg_start, seg_end
        if not current_words:
            return
        text = "".join(current_words).strip()
        if text:
            conf = (
                round(sum(current_confs) / len(current_confs), 4)
                if current_confs
                else None
            )
            segments.append(
                TranscriptSegment(
                    timestamp_start=seg_start,
                    timestamp_end=seg_end,
                    text=text,
                    confidence=conf,
                    is_mock=False,
                )
            )
        current_words = []
        current_confs = []
        seg_start = None
        seg_end = None

    for item in items:
        alts = item.get("alternatives") or []
        if not alts:
            continue
        content = str(alts[0].get("content", ""))
        item_type = item.get("type")

        if item_type == "punctuation":
            current_words.append(content)
            if content in {".", "?", "!"}:
                flush()
            continue

        if current_words:
            current_words.append(" ")
        current_words.append(content)

        if item.get("start_time") is not None:
            t_start = float(item["start_time"])
            if seg_start is None:
                seg_start = t_start
        if item.get("end_time") is not None:
            seg_end = float(item["end_time"])

        conf_raw = alts[0].get("confidence")
        if conf_raw is not None:
            try:
                current_confs.append(float(conf_raw))
            except ValueError:
                pass

    flush()
    return segments


class AmazonTranscribeAdapter:
    """Real Amazon Transcribe adapter powered by boto3.

    Requires AWS credentials in the standard boto3 credential chain and an
    S3 bucket (S3_BUCKET_NAME) when uploading local audio files.
    """

    provider_name = "amazon_transcribe"

    def __init__(self, config: PipelineConfig) -> None:
        self._config = config

    def _import_boto3(self) -> Any:
        try:
            import boto3  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ConfigurationError(
                "boto3 is required for Amazon Transcribe mode. "
                "Install it with `pip install boto3` or use mock mode."
            ) from exc
        return boto3

    def _resolve_media_uri(self, audio_path: str | Path, video_id: str, boto3_mod: Any) -> tuple[str, str]:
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
        s3 = boto3_mod.client("s3", region_name=self._config.aws_region)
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
    ) -> list[TranscriptSegment]:
        if audio_path is None:
            raise TranscriptionError("No audio input provided to Amazon Transcribe adapter.")

        boto3_mod = self._import_boto3()
        media_uri, media_format = self._resolve_media_uri(audio_path, video_id, boto3_mod)
        lang = language_code or self._config.language_code
        job_name = f"andaaz-se-{video_id}-{int(time.time())}"

        transcribe_client = boto3_mod.client("transcribe", region_name=self._config.aws_region)
        try:
            transcribe_client.start_transcription_job(
                TranscriptionJobName=job_name,
                Media={"MediaFileUri": media_uri},
                MediaFormat=media_format,
                LanguageCode=lang,
            )
        except Exception as exc:
            raise TranscriptionError(f"Failed to start Amazon Transcribe job: {exc}") from exc

        deadline = time.monotonic() + self._config.transcribe_timeout_seconds
        transcript_uri: str | None = None
        while time.monotonic() < deadline:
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

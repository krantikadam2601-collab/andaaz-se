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
from uuid import uuid4

from .configuration import PipelineConfig
from .exceptions import ConfigurationError, TranscriptionError, classify_aws_exception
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
    """Credential-free mock transcription adapter.

    Never fabricates domain-specific dialogue (e.g. cooking lines). All emitted
    segments are clearly labeled as mock placeholders with is_mock=True so mock
    output can never masquerade as real speech recognition.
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
        if self._custom_segments is not None:
            for seg in self._custom_segments:
                seg.validate()
            return list(self._custom_segments)

        lang = (language_code or "en-US").strip() or "en-US"
        end_ts = max(1.0, round(duration_seconds, 2)) if duration_seconds and duration_seconds > 0 else 1.0
        audio_note = (
            f"audio '{Path(str(audio_path)).name}' extracted"
            if audio_path is not None
            else "no audio input"
        )

        return [
            TranscriptSegment(
                timestamp_start=0.0,
                timestamp_end=end_ts,
                text=(
                    f"[MOCK TRANSCRIPT] Speech transcription is disabled in mock mode "
                    f"(video_id={video_id}, language={lang}, {audio_note}). "
                    "Set AI_MODE=aws to transcribe actual audio with Amazon Transcribe."
                ),
                confidence=None,
                speaker_label="mock_placeholder",
                is_mock=True,
            )
        ]


def _extract_speaker_label_lookup(results: dict[str, Any]) -> dict[tuple[str, str], str]:
    """Map (start_time, end_time) pairs from results.speaker_labels to speaker_label."""
    lookup: dict[tuple[str, str], str] = {}
    speaker_labels = results.get("speaker_labels") or {}
    for seg in speaker_labels.get("segments") or []:
        seg_label = seg.get("speaker_label")
        for item in seg.get("items") or []:
            start_s = item.get("start_time")
            end_s = item.get("end_time")
            label = item.get("speaker_label") or seg_label
            if start_s is not None and end_s is not None and label:
                lookup[(str(start_s), str(end_s))] = str(label)
    return lookup


def _build_segments_from_items(
    items: list[dict[str, Any]],
    *,
    speaker_lookup: dict[tuple[str, str], str] | None = None,
) -> list[TranscriptSegment]:
    """Group Amazon Transcribe word items into timestamped segments when audio_segments is absent."""
    segments: list[TranscriptSegment] = []
    words: list[str] = []
    confs: list[float] = []
    seg_start: float | None = None
    seg_end: float | None = None
    last_speaker: str | None = None

    def _flush() -> None:
        nonlocal words, confs, seg_start, seg_end
        text = "".join(words).strip()
        if text:
            avg_conf = round(sum(confs) / len(confs), 4) if confs else None
            seg = TranscriptSegment(
                timestamp_start=seg_start,
                timestamp_end=seg_end,
                text=text,
                confidence=avg_conf,
                speaker_label=last_speaker,
                is_mock=False,
            )
            seg.validate()
            segments.append(seg)
        words = []
        confs = []
        seg_start = None
        seg_end = None

    for item in items:
        item_type = item.get("type")
        alts = item.get("alternatives") or []
        content = str(alts[0].get("content", "")) if alts else ""
        if not content:
            continue

        if item_type == "punctuation":
            words.append(content)
            if content in {".", "!", "?", "।"}:
                _flush()
            continue

        if item_type == "pronunciation":
            start_raw = item.get("start_time")
            end_raw = item.get("end_time")
            start_val = float(start_raw) if start_raw is not None else None
            end_val = float(end_raw) if end_raw is not None else start_val
            speaker = item.get("speaker_label")
            if not speaker and speaker_lookup and start_raw is not None and end_raw is not None:
                speaker = speaker_lookup.get((str(start_raw), str(end_raw)))

            if (
                words
                and (
                    (speaker and last_speaker and str(speaker) != last_speaker)
                    or (seg_end is not None and start_val is not None and start_val - seg_end > 1.5)
                )
            ):
                _flush()

            if seg_start is None:
                seg_start = start_val
            if end_val is not None:
                seg_end = end_val
            if speaker:
                last_speaker = str(speaker)

            if words:
                words.append(f" {content}")
            else:
                words.append(content)

            conf_raw = alts[0].get("confidence") if alts else None
            if conf_raw is not None:
                try:
                    confs.append(float(conf_raw))
                except (TypeError, ValueError):
                    pass

    _flush()
    return segments


def _parse_transcribe_payload(payload: dict[str, Any]) -> list[TranscriptSegment]:
    """Parse Amazon Transcribe JSON output into verbatim timestamped segments."""
    results = payload.get("results") or {}
    raw_segments = results.get("audio_segments")
    items = results.get("items") or []
    segments: list[TranscriptSegment] = []

    if isinstance(raw_segments, list) and raw_segments:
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

    if items:
        speaker_lookup = _extract_speaker_label_lookup(results)
        item_segments = _build_segments_from_items(items, speaker_lookup=speaker_lookup)
        if item_segments:
            return item_segments

    transcripts = results.get("transcripts") or []
    full_text = str(transcripts[0].get("transcript", "")).strip() if transcripts else ""
    if not full_text:
        return []

    seg = TranscriptSegment(
        timestamp_start=None,
        timestamp_end=None,
        text=full_text,
        confidence=None,
        speaker_label=None,
        is_mock=False,
    )
    seg.validate()
    return [seg]


class AmazonTranscribeAdapter:
    """Amazon Transcribe batch transcription adapter (explicit AWS mode)."""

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
                "Install it with `pip install boto3` or use AI_MODE=mock."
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
                "S3_BUCKET_NAME must be configured when using Amazon Transcribe with local audio."
            )

        media_format = local_path.suffix.lstrip(".").lower() or "wav"
        object_key = f"{self._config.s3_input_prefix.strip('/')}/{video_id}/{local_path.name}"
        if self._s3_client is not None:
            s3 = self._s3_client
        else:
            boto3_mod = self._import_boto3()
            try:
                s3 = boto3_mod.client("s3", region_name=self._config.aws_region)
            except Exception as exc:
                raise classify_aws_exception(
                    exc,
                    service="Amazon S3 (client init)",
                    runtime_error_cls=TranscriptionError,
                ) from exc
        try:
            s3.upload_file(str(local_path), self._config.s3_bucket_name, object_key)
        except Exception as exc:
            raise classify_aws_exception(
                exc,
                service="Amazon S3 (Transcribe input upload)",
                runtime_error_cls=TranscriptionError,
            ) from exc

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
            raise TranscriptionError(
                "No audio stream was extracted from this video; Amazon Transcribe requires an audio track."
            )

        media_uri, media_format = self._resolve_media_uri(audio_path, video_id)
        lang = (language_code or self._config.language_code).strip()
        if not lang:
            raise ConfigurationError("A valid language_code (e.g. en-US, en-IN, hi-IN) is required.")

        job_name = f"andaaz-se-{video_id}-{uuid4().hex[:8]}"
        if self._transcribe_client is not None:
            transcribe_client = self._transcribe_client
        else:
            boto3_mod = self._import_boto3()
            try:
                transcribe_client = boto3_mod.client(
                    "transcribe", region_name=self._config.aws_region
                )
            except Exception as exc:
                raise classify_aws_exception(
                    exc,
                    service="Amazon Transcribe (client init)",
                    runtime_error_cls=TranscriptionError,
                ) from exc

        try:
            transcribe_client.start_transcription_job(
                TranscriptionJobName=job_name,
                Media={"MediaFileUri": media_uri},
                MediaFormat=media_format,
                LanguageCode=lang,
                Settings={"ShowSpeakerLabels": True, "MaxSpeakerLabels": 4},
            )
        except Exception as exc:
            raise classify_aws_exception(
                exc,
                service="Amazon Transcribe",
                runtime_error_cls=TranscriptionError,
            ) from exc

        deadline = time.monotonic() + self._config.transcribe_timeout_seconds
        transcript_uri: str | None = None
        while True:
            try:
                response = transcribe_client.get_transcription_job(TranscriptionJobName=job_name)
                job = response["TranscriptionJob"]
                status = job["TranscriptionJobStatus"]
            except Exception as exc:
                raise classify_aws_exception(
                    exc,
                    service="Amazon Transcribe",
                    runtime_error_cls=TranscriptionError,
                ) from exc

            if status == "COMPLETED":
                transcript_uri = job.get("Transcript", {}).get("TranscriptFileUri")
                break
            if status == "FAILED":
                reason = job.get("FailureReason", "Unknown Amazon Transcribe failure")
                raise TranscriptionError(f"Amazon Transcribe job failed ({lang}): {reason}")

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(self._config.transcribe_poll_interval_seconds, remaining))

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
            raise TranscriptionError(
                f"Amazon Transcribe returned no spoken segments for language '{lang}'."
            )
        return segments


_WHISPER_SIZE_HINTS: dict[str, str] = {
    "tiny": "~75 MB",
    "tiny.en": "~75 MB",
    "base": "~145 MB",
    "base.en": "~145 MB",
    "small": "~480 MB",
    "small.en": "~480 MB",
    "medium": "~1.5 GB",
    "medium.en": "~1.5 GB",
}


def _normalize_whisper_language(language_code: str | None) -> str | None:
    """Map BCP-47 language codes to Whisper ISO-639-1 codes, or None for auto-detect."""
    if language_code is None:
        return None
    cleaned = language_code.strip().lower()
    if not cleaned or cleaned == "auto":
        return None
    return cleaned.replace("_", "-").split("-", 1)[0] or None


class FasterWhisperTranscriptionAdapter:
    """Local CPU transcription adapter powered by faster-whisper.

    Uses the WAV audio already extracted by FFmpeg, preserves verbatim text
    with start/end timestamps, supports automatic language detection, and keeps
    model downloads explicit (local_files_only=True by default).
    """

    provider_name = "faster_whisper"

    def __init__(
        self,
        config: PipelineConfig,
        *,
        model: Any = None,
    ) -> None:
        self._config = config
        self._model = model
        self.last_detected_language: str | None = None
        self.last_language_probability: float | None = None

    @staticmethod
    def _import_whisper_model() -> Any:
        try:
            from faster_whisper import WhisperModel  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ConfigurationError(
                "faster-whisper is required when TRANSCRIBE_BACKEND=faster_whisper. "
                "Install it with `pip install faster-whisper` or use TRANSCRIBE_BACKEND=mock."
            ) from exc
        return WhisperModel

    def _get_model(self) -> Any:
        if self._model is not None:
            return self._model

        whisper_model_cls = self._import_whisper_model()
        size = self._config.whisper_model_size
        kwargs: dict[str, Any] = {
            "device": self._config.whisper_device,
            "compute_type": self._config.whisper_compute_type,
            "local_files_only": not self._config.whisper_allow_download,
        }
        if self._config.whisper_download_root:
            kwargs["download_root"] = self._config.whisper_download_root

        try:
            self._model = whisper_model_cls(size, **kwargs)
        except Exception as exc:
            if not self._config.whisper_allow_download:
                size_hint = _WHISPER_SIZE_HINTS.get(size, "varies by model size")
                raise ConfigurationError(
                    f"faster-whisper model '{size}' ({size_hint}) is not cached locally and "
                    "automatic downloads are disabled (WHISPER_ALLOW_DOWNLOAD=false). "
                    f"Download the model explicitly or set WHISPER_ALLOW_DOWNLOAD=true. Details: {exc}"
                ) from exc
            raise TranscriptionError(
                f"Failed to load faster-whisper model '{size}' "
                f"(device={self._config.whisper_device}, compute_type={self._config.whisper_compute_type}): {exc}"
            ) from exc

        return self._model

    def transcribe(
        self,
        audio_path: str | Path | None,
        *,
        video_id: str,
        language_code: str | None = None,
        duration_seconds: float | None = None,
    ) -> list[TranscriptSegment]:
        _ = (video_id, duration_seconds)
        if audio_path is None:
            raise TranscriptionError(
                "No audio stream was extracted from this video; faster-whisper requires an audio file."
            )

        audio_str = str(audio_path)
        if audio_str.startswith("s3://"):
            raise TranscriptionError(
                "faster-whisper requires a local audio file path, not an S3 URI."
            )

        local_path = Path(audio_str)
        if not local_path.exists() or not local_path.is_file():
            raise TranscriptionError(f"Audio file not found: {local_path}")
        if local_path.stat().st_size == 0:
            raise TranscriptionError(f"Audio file is empty: {local_path}")

        model = self._get_model()
        whisper_lang = _normalize_whisper_language(language_code)

        try:
            raw_segments, info = model.transcribe(
                str(local_path),
                language=whisper_lang,
                beam_size=5,
                vad_filter=False,
            )
            materialized = list(raw_segments)
        except Exception as exc:
            raise TranscriptionError(f"faster-whisper transcription failed: {exc}") from exc

        detected_lang = getattr(info, "language", None)
        lang_prob = getattr(info, "language_probability", None)
        self.last_detected_language = str(detected_lang) if detected_lang else None
        self.last_language_probability = (
            float(lang_prob) if isinstance(lang_prob, (int, float)) else None
        )

        segments: list[TranscriptSegment] = []
        for raw in materialized:
            text = str(getattr(raw, "text", "") or "").strip()
            if not text:
                continue
            start_val = max(0.0, round(float(getattr(raw, "start", 0.0)), 3))
            end_val = max(start_val, round(float(getattr(raw, "end", start_val)), 3))
            seg = TranscriptSegment(
                timestamp_start=start_val,
                timestamp_end=end_val,
                text=text,
                # Do not convert Whisper avg_logprob into a fake calibrated probability.
                confidence=None,
                speaker_label=None,
                is_mock=False,
            )
            seg.validate()
            segments.append(seg)

        if not segments:
            raise TranscriptionError("faster-whisper produced no spoken segments.")
        return segments


def create_transcription_adapter(config: PipelineConfig) -> TranscriptionAdapter:
    """Instantiate the configured transcription adapter."""
    if config.transcribe_provider == "mock":
        return MockTranscriptionAdapter()
    if config.transcribe_provider == "faster_whisper":
        return FasterWhisperTranscriptionAdapter(config)
    return AmazonTranscribeAdapter(config)

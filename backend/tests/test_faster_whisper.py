"""Unit tests for local faster-whisper transcription adapter and configuration.

All tests run completely offline without installing faster-whisper, downloading
models, or making AWS calls.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys
import types
from unittest.mock import MagicMock

import pytest

from app.ai.configuration import PipelineConfig
from app.ai.exceptions import ConfigurationError, TranscriptionError
from app.ai.pipeline import AndaazSePipeline
from app.ai.schemas import VisualObservation, validate_output_contract
from app.ai.transcription_adapter import (
    AmazonTranscribeAdapter,
    FasterWhisperTranscriptionAdapter,
    MockTranscriptionAdapter,
    _normalize_whisper_language,
    create_transcription_adapter,
)
from app.ai.vision_adapter import MockVisionAdapter
from app.core.config import Settings


@dataclass
class _FakeWhisperSegment:
    start: float
    end: float
    text: str
    avg_logprob: float = -0.25


@dataclass
class _FakeWhisperInfo:
    language: str
    language_probability: float


def _make_audio_file(tmp_path: Path, content: bytes = b"RIFF0000WAVEfmt ") -> Path:
    audio = tmp_path / "audio.wav"
    audio.write_bytes(content)
    return audio


def test_whisper_defaults_keep_mock_mode_and_cpu_int8() -> None:
    settings = Settings()
    assert settings.ai_mode is None
    assert settings.transcribe_backend == "mock"
    assert settings.whisper_model_size == "base"
    assert settings.whisper_device == "cpu"
    assert settings.whisper_compute_type == "int8"
    assert settings.whisper_allow_download is False

    cfg = PipelineConfig.from_settings(settings)
    assert cfg.transcribe_provider == "mock"
    assert cfg.whisper_model_size == "base"
    assert cfg.whisper_device == "cpu"
    assert cfg.whisper_compute_type == "int8"
    assert cfg.whisper_allow_download is False


def test_config_from_env_selects_faster_whisper_without_touching_bedrock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("AI_MODE", raising=False)
    monkeypatch.setenv("TRANSCRIBE_BACKEND", "faster_whisper")
    monkeypatch.setenv("BEDROCK_BACKEND", "mock")
    monkeypatch.setenv("WHISPER_MODEL_SIZE", "tiny")
    monkeypatch.setenv("WHISPER_DEVICE", "cpu")
    monkeypatch.setenv("WHISPER_COMPUTE_TYPE", "int8")
    monkeypatch.setenv("WHISPER_ALLOW_DOWNLOAD", "false")

    cfg = PipelineConfig.from_env()
    assert cfg.transcribe_provider == "faster_whisper"
    assert cfg.vision_provider == "mock"
    assert cfg.whisper_model_size == "tiny"
    assert cfg.whisper_device == "cpu"
    assert cfg.whisper_compute_type == "int8"
    assert cfg.whisper_allow_download is False
    assert isinstance(create_transcription_adapter(cfg), FasterWhisperTranscriptionAdapter)


def test_invalid_whisper_configuration_rejected() -> None:
    with pytest.raises(ConfigurationError, match="whisper_model_size"):
        PipelineConfig(transcribe_provider="faster_whisper", whisper_model_size="huge-v99")

    with pytest.raises(ConfigurationError, match="whisper_device"):
        PipelineConfig(transcribe_provider="faster_whisper", whisper_device=" ")

    with pytest.raises(ConfigurationError, match="whisper_compute_type"):
        PipelineConfig(transcribe_provider="faster_whisper", whisper_compute_type="")


def test_factory_preserves_mock_and_amazon_transcribe_adapters() -> None:
    assert isinstance(
        create_transcription_adapter(PipelineConfig(transcribe_provider="mock")),
        MockTranscriptionAdapter,
    )
    assert isinstance(
        create_transcription_adapter(PipelineConfig(transcribe_provider="aws")),
        AmazonTranscribeAdapter,
    )
    assert isinstance(
        create_transcription_adapter(PipelineConfig(transcribe_provider="faster_whisper")),
        FasterWhisperTranscriptionAdapter,
    )


def test_normalize_whisper_language_codes() -> None:
    assert _normalize_whisper_language(None) is None
    assert _normalize_whisper_language("") is None
    assert _normalize_whisper_language("auto") is None
    assert _normalize_whisper_language("AUTO") is None
    assert _normalize_whisper_language("en-IN") == "en"
    assert _normalize_whisper_language("hi_IN") == "hi"
    assert _normalize_whisper_language("en") == "en"


def test_faster_whisper_extracts_timestamps_verbatim_text_and_auto_detects_language(
    tmp_path: Path,
) -> None:
    audio = _make_audio_file(tmp_path)
    fake_model = MagicMock()
    fake_model.transcribe.return_value = (
        iter(
            [
                _FakeWhisperSegment(start=1.2342, end=3.8768, text=" Add a little more "),
                _FakeWhisperSegment(start=4.0, end=4.2, text="   "),
                _FakeWhisperSegment(start=5.5, end=8.25, text="Keep stirring gently."),
            ]
        ),
        _FakeWhisperInfo(language="hi", language_probability=0.92),
    )

    cfg = PipelineConfig(transcribe_provider="faster_whisper", language_code="auto")
    adapter = FasterWhisperTranscriptionAdapter(cfg, model=fake_model)
    segments = adapter.transcribe(audio, video_id="vid_001", language_code="auto")

    fake_model.transcribe.assert_called_once_with(
        str(audio),
        language=None,
        beam_size=5,
        vad_filter=True,
    )
    assert adapter.last_detected_language == "hi"
    assert adapter.last_language_probability == pytest.approx(0.92)
    assert len(segments) == 2

    assert segments[0].timestamp_start == 1.234
    assert segments[0].timestamp_end == 3.877
    assert segments[0].text == "Add a little more"
    assert segments[0].confidence is None
    assert segments[0].is_mock is False

    assert segments[1].timestamp_start == 5.5
    assert segments[1].timestamp_end == 8.25
    assert segments[1].text == "Keep stirring gently."


def test_faster_whisper_normalizes_regional_language_hint(tmp_path: Path) -> None:
    audio = _make_audio_file(tmp_path)
    fake_model = MagicMock()
    fake_model.transcribe.return_value = (
        iter([_FakeWhisperSegment(start=0.0, end=2.0, text="Hello")]),
        _FakeWhisperInfo(language="en", language_probability=0.99),
    )
    adapter = FasterWhisperTranscriptionAdapter(
        PipelineConfig(transcribe_provider="faster_whisper"),
        model=fake_model,
    )
    adapter.transcribe(audio, video_id="vid_002", language_code="en-IN")
    assert fake_model.transcribe.call_args.kwargs["language"] == "en"


def test_faster_whisper_missing_dependency_raises_configuration_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    audio = _make_audio_file(tmp_path)
    monkeypatch.setitem(sys.modules, "faster_whisper", None)  # type: ignore[arg-type]

    adapter = FasterWhisperTranscriptionAdapter(
        PipelineConfig(transcribe_provider="faster_whisper")
    )
    with pytest.raises(ConfigurationError, match="pip install faster-whisper"):
        adapter.transcribe(audio, video_id="vid_003")


def test_faster_whisper_missing_local_model_refuses_implicit_download(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    audio = _make_audio_file(tmp_path)
    fake_cls = MagicMock(side_effect=OSError("Model not found in local cache"))
    fake_mod = types.ModuleType("faster_whisper")
    fake_mod.WhisperModel = fake_cls  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_mod)

    cfg = PipelineConfig(
        transcribe_provider="faster_whisper",
        whisper_model_size="base",
        whisper_device="cpu",
        whisper_compute_type="int8",
        whisper_allow_download=False,
    )
    adapter = FasterWhisperTranscriptionAdapter(cfg)
    with pytest.raises(ConfigurationError, match="WHISPER_ALLOW_DOWNLOAD=false"):
        adapter.transcribe(audio, video_id="vid_004")

    fake_cls.assert_called_once_with(
        "base",
        device="cpu",
        compute_type="int8",
        local_files_only=True,
    )


def test_faster_whisper_explicit_download_passes_local_files_only_false(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    audio = _make_audio_file(tmp_path)
    fake_model = MagicMock()
    fake_model.transcribe.return_value = (
        iter([_FakeWhisperSegment(start=0.0, end=1.5, text="Test line")]),
        _FakeWhisperInfo(language="en", language_probability=0.95),
    )
    fake_cls = MagicMock(return_value=fake_model)
    fake_mod = types.ModuleType("faster_whisper")
    fake_mod.WhisperModel = fake_cls  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_mod)

    cache_dir = str(tmp_path / "whisper-cache")
    cfg = PipelineConfig(
        transcribe_provider="faster_whisper",
        whisper_model_size="tiny",
        whisper_allow_download=True,
        whisper_download_root=cache_dir,
    )
    adapter = FasterWhisperTranscriptionAdapter(cfg)
    segments = adapter.transcribe(audio, video_id="vid_005")

    assert len(segments) == 1
    fake_cls.assert_called_once_with(
        "tiny",
        device="cpu",
        compute_type="int8",
        local_files_only=False,
        download_root=cache_dir,
    )


def test_faster_whisper_error_handling_for_audio_empty_and_inference_failure(
    tmp_path: Path,
) -> None:
    fake_model = MagicMock()
    adapter = FasterWhisperTranscriptionAdapter(
        PipelineConfig(transcribe_provider="faster_whisper"),
        model=fake_model,
    )

    with pytest.raises(TranscriptionError, match="No audio stream"):
        adapter.transcribe(None, video_id="vid_006")

    with pytest.raises(TranscriptionError, match="local audio file"):
        adapter.transcribe("s3://bucket/audio.wav", video_id="vid_006")

    with pytest.raises(TranscriptionError, match="not found"):
        adapter.transcribe(tmp_path / "missing.wav", video_id="vid_006")

    empty_wav = _make_audio_file(tmp_path, content=b"")
    with pytest.raises(TranscriptionError, match="empty"):
        adapter.transcribe(empty_wav, video_id="vid_006")

    valid_wav = tmp_path / "valid.wav"
    valid_wav.write_bytes(b"RIFF0000WAVEfmt ")

    fake_model.transcribe.return_value = (iter([]), _FakeWhisperInfo("en", 0.5))
    with pytest.raises(TranscriptionError, match="no spoken segments"):
        adapter.transcribe(valid_wav, video_id="vid_006")

    fake_model.transcribe.side_effect = RuntimeError("decoder crashed")
    with pytest.raises(TranscriptionError, match="transcription failed"):
        adapter.transcribe(valid_wav, video_id="vid_006")


def test_pipeline_with_mocked_faster_whisper_produces_valid_contract(
    tmp_path: Path,
) -> None:
    audio = _make_audio_file(tmp_path)
    fake_model = MagicMock()
    fake_model.transcribe.return_value = (
        iter([_FakeWhisperSegment(start=12.0, end=15.0, text="Add a little more")]),
        _FakeWhisperInfo(language="en", language_probability=0.98),
    )

    whisper_adapter = FasterWhisperTranscriptionAdapter(
        PipelineConfig(transcribe_provider="faster_whisper"),
        model=fake_model,
    )
    mock_vision = MockVisionAdapter(
        observations=[
            VisualObservation(
                timestamp=12.5,
                frame_reference="frame_001",
                action="Person adds sugar to a bowl",
                objects=["sugar", "bowl"],
                is_mock=True,
            )
        ]
    )

    pipeline = AndaazSePipeline(
        config=PipelineConfig.mock(),
        transcription_adapter=whisper_adapter,
        vision_adapter=mock_vision,
    )
    output = pipeline.run_as_dict(video_id="vid_whisper_01", audio_path=audio)
    assert validate_output_contract(output) == []
    assert output["status"] == "completed"
    seg = output["segments"][0]
    assert seg["original_speech"] == "Add a little more"
    assert seg["timestamp_start"] == 12.0
    assert seg["timestamp_end"] == 15.0
    assert seg["referenced_object"] == "Sugar"
    assert seg["enriched_interpretation"] == "Add a little more sugar to the mixture"

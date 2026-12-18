import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.ai.aligner import align_frames_to_segments
from app.ai.bedrock import AmazonBedrockVisionAdapter, MockBedrockVisionAdapter
from app.ai.exceptions import AIConfigurationError
from app.ai.factory import build_ai_pipeline
from app.ai.transcribe import AmazonTranscribeAdapter, MockTranscribeAdapter
from app.core.config import Settings
from app.models.common import SampledFrame
from app.models.transcript import SpokenSegment
from app.video.pipeline import LocalVideoProcessor


def test_factory_defaults_to_mock_adapters() -> None:
    settings = Settings()
    pipeline = build_ai_pipeline(settings)
    assert isinstance(pipeline._transcriber, MockTranscribeAdapter)
    assert isinstance(pipeline._vision_reasoner, MockBedrockVisionAdapter)
    assert pipeline._is_placeholder is True


def test_factory_selects_aws_adapters_when_configured() -> None:
    settings = Settings(
        transcribe_backend="aws",
        bedrock_backend="aws",
        s3_bucket_name="my-bucket",
    )
    pipeline = build_ai_pipeline(settings)
    assert isinstance(pipeline._transcriber, AmazonTranscribeAdapter)
    assert isinstance(pipeline._vision_reasoner, AmazonBedrockVisionAdapter)
    assert pipeline._is_placeholder is False


def test_mock_transcribe_handles_silent_video() -> None:
    adapter = MockTranscribeAdapter()
    transcript = adapter.transcribe(
        None,
        video_id="vid_silent",
        language_code="en-US",
        duration_seconds=2.0,
    )
    assert transcript.full_text == ""
    assert transcript.segments == []


def test_align_frames_to_segments_respects_window() -> None:
    segments = [
        SpokenSegment(segment_id="seg_001", start_time=1.0, end_time=2.0, text="Hello.", confidence=0.95),
        SpokenSegment(segment_id="seg_002", start_time=10.0, end_time=11.0, text="Later.", confidence=0.95),
    ]
    frames = [
        SampledFrame(frame_id="frame_0000", frame_index=0, timestamp=0.0, file_path="f0.jpg"),
        SampledFrame(frame_id="frame_0001", frame_index=20, timestamp=2.0, file_path="f1.jpg"),
        SampledFrame(frame_id="frame_0002", frame_index=200, timestamp=20.0, file_path="f2.jpg"),
    ]
    windows = align_frames_to_segments(segments, frames, window_seconds=1.5)
    assert [f.frame_id for f in windows[0].aligned_frames] == ["frame_0000", "frame_0001"]
    assert windows[1].aligned_frames == []


def test_mock_bedrock_analyzes_real_sampled_frames_and_preserves_uncertainty(
    test_settings: Settings,
    sample_video_path: Path,
) -> None:
    processor = LocalVideoProcessor(test_settings)
    video_result = processor.process(
        video_id="vid_ai_mock",
        video_path=sample_video_path,
        interval_seconds=1.0,
    )

    pipeline = build_ai_pipeline(test_settings)
    ai_result = pipeline.run(
        video_id="vid_ai_mock",
        audio_path=Path(video_result.metadata.audio_path),
        language_code="en-US",
        duration_seconds=video_result.metadata.duration_seconds,
        frames=video_result.frames,
    )

    assert len(ai_result.frame_analyses) == len(video_result.frames) == 2
    for analysis in ai_result.frame_analyses:
        assert analysis.objects
        assert analysis.gestures
        assert analysis.actions
        assert "320x240" in analysis.scene_summary

    assert len(ai_result.spoken_transcript.segments) == 2
    assert len(ai_result.enriched_interpretations) == 2
    assert ai_result.enriched_interpretations[0].original_text == "Add a little more."
    assert ai_result.enriched_interpretations[0].context_added is True
    assert ai_result.enriched_interpretations[1].original_text == "Put that over there."
    assert ai_result.enriched_interpretations[1].context_added is False
    assert ai_result.enriched_interpretations[1].uncertainty is not None


def test_amazon_transcribe_adapter_requires_s3_bucket(tmp_path: Path) -> None:
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"RIFF" + b"\x00" * 64)
    adapter = AmazonTranscribeAdapter(Settings(transcribe_backend="aws", s3_bucket_name=""))

    with pytest.raises(AIConfigurationError):
        adapter.transcribe(
            audio_file,
            video_id="vid_aws",
            language_code="en-US",
            duration_seconds=2.0,
        )


def test_amazon_transcribe_adapter_with_mocked_boto3(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"RIFF" + b"\x00" * 64)

    uploaded = {}

    class FakeS3:
        def upload_file(self, filename: str, bucket: str, key: str) -> None:
            uploaded["filename"] = filename
            uploaded["bucket"] = bucket
            uploaded["key"] = key

    class FakeTranscribe:
        def start_transcription_job(self, **kwargs) -> dict:
            uploaded["job_name"] = kwargs["TranscriptionJobName"]
            return {}

        def get_transcription_job(self, TranscriptionJobName: str) -> dict:
            return {
                "TranscriptionJob": {
                    "TranscriptionJobStatus": "COMPLETED",
                    "Transcript": {
                        "TranscriptFileUri": "https://example.test/transcript.json"
                    },
                }
            }

    payload = {
        "results": {
            "audio_segments": [
                {
                    "start_time": "0.5",
                    "end_time": "2.1",
                    "transcript": "Add a little more.",
                    "speaker_label": "spk_0",
                }
            ],
            "items": [
                {"type": "pronunciation", "alternatives": [{"confidence": "0.98"}]}
            ],
        }
    }
    monkeypatch.setattr(
        "app.ai.transcribe.httpx.get",
        lambda url, timeout: SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: payload,
        ),
    )

    settings = Settings(
        transcribe_backend="aws",
        s3_bucket_name="andaaz-test-bucket",
        transcribe_poll_interval_seconds=0.0,
    )
    adapter = AmazonTranscribeAdapter(
        settings,
        s3_client=FakeS3(),
        transcribe_client=FakeTranscribe(),
    )
    transcript = adapter.transcribe(
        audio_file,
        video_id="vid_aws",
        language_code="en-US",
        duration_seconds=2.5,
    )

    assert uploaded["bucket"] == "andaaz-test-bucket"
    assert uploaded["key"] == "transcribe-inputs/vid_aws/audio.wav"
    assert transcript.full_text == "Add a little more."
    assert len(transcript.segments) == 1
    assert transcript.segments[0].speaker_label == "spk_0"
    assert transcript.segments[0].confidence == 0.98


def test_amazon_bedrock_adapter_with_mocked_client_enforces_verbatim(
    test_settings: Settings,
    sample_video_path: Path,
) -> None:
    processor = LocalVideoProcessor(test_settings)
    video_result = processor.process(
        video_id="vid_bedrock",
        video_path=sample_video_path,
        interval_seconds=1.0,
    )

    bedrock_json = {
        "frame_analyses": [
            {
                "frame_id": "frame_0000",
                "timestamp": 0.0,
                "objects": ["jar", "bowl"],
                "gestures": ["pouring"],
                "actions": ["adding sugar"],
                "scene_summary": "Person adds sugar to a bowl.",
                "confidence": 0.91,
            }
        ],
        "interpretations": [
            {
                "spoken_segment_id": "seg_001",
                "original_text": "Altered by LLM should be ignored",
                "enriched_text": "Add a little more sugar to the bowl.",
                "context_added": True,
                "visual_evidence": [
                    {
                        "timestamp": 0.0,
                        "frame_id": "frame_0000",
                        "category": "action",
                        "observation": "Person pouring sugar into a bowl.",
                    }
                ],
                "confidence": 0.91,
                "uncertainty": None,
            },
            {
                "spoken_segment_id": "seg_002",
                "enriched_text": "Should revert when context_added is false",
                "context_added": False,
                "visual_evidence": [],
                "confidence": 0.4,
                "uncertainty": "Destination is out of frame.",
            },
        ],
    }

    captured_request = {}

    class FakeBedrock:
        def converse(self, **kwargs) -> dict:
            captured_request.update(kwargs)
            return {
                "output": {
                    "message": {
                        "content": [{"text": f"```json\n{json.dumps(bedrock_json)}\n```"}]
                    }
                }
            }

    segments = [
        SpokenSegment(segment_id="seg_001", start_time=0.0, end_time=1.0, text="Add a little more.", confidence=0.96),
        SpokenSegment(segment_id="seg_002", start_time=1.2, end_time=2.0, text="Put that over there.", confidence=0.93),
    ]
    windows = align_frames_to_segments(segments, video_result.frames, window_seconds=2.0)

    adapter = AmazonBedrockVisionAdapter(
        Settings(bedrock_backend="aws"),
        bedrock_client=FakeBedrock(),
    )
    frame_analyses, interpretations = adapter.analyze_and_enrich(
        frames=video_result.frames,
        aligned_windows=windows,
    )

    # Confirm JPEG bytes were attached to Bedrock converse request
    user_content = captured_request["messages"][0]["content"]
    assert any("image" in block for block in user_content)

    assert len(frame_analyses) == 1
    assert frame_analyses[0].objects == ["jar", "bowl"]
    assert interpretations[0].original_text == "Add a little more."
    assert interpretations[0].enriched_text == "Add a little more sugar to the bowl."
    assert interpretations[1].original_text == "Put that over there."
    assert interpretations[1].enriched_text == "Put that over there."
    assert interpretations[1].uncertainty == "Destination is out of frame."

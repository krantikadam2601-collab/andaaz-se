"""Unit and integration tests for honest mock mode and AWS Transcribe/Bedrock adapters."""

from __future__ import annotations

import json
from pathlib import Path
import unittest
from typing import Any

from botocore.exceptions import ClientError, NoCredentialsError, NoRegionError
from pydantic import ValidationError as PydanticValidationError
import pytest

from app.ai.alignment import align_segments_with_observations, has_deictic_cue
from app.ai.configuration import DEFAULT_BEDROCK_MODEL_ID, PipelineConfig
from app.ai.exceptions import ConfigurationError, TranscriptionError, VisionAnalysisError
from app.ai.factory import build_ai_pipeline, run_video_ai_analysis, to_transcript_response
from app.ai.interpretation import (
    BedrockInterpreter,
    RuleBasedInterpreter,
    build_interpretation_prompt,
)
from app.ai.pipeline import AndaazSePipeline
from app.ai.schemas import (
    SampledFrame,
    TranscriptSegment,
    VisualObservation,
    validate_output_contract,
)
from app.ai.transcription_adapter import (
    AmazonTranscribeAdapter,
    MockTranscriptionAdapter,
    _parse_transcribe_payload,
)
from app.ai.vision_adapter import (
    BedrockVisionAdapter,
    MockVisionAdapter,
    select_meaningful_frames,
)
from app.core.config import Settings
from app.services.state_service import utc_now
from app.video.pipeline import LocalVideoProcessor


class _FailingTranscriptionAdapter:
    provider_name = "failing_mock"

    def transcribe(
        self,
        audio_path: Any,
        *,
        video_id: str,
        language_code: str | None = None,
    ) -> list[TranscriptSegment]:
        raise TranscriptionError("Simulated missing audio stream")


class _FailingVisionAdapter:
    provider_name = "failing_mock"

    def analyze_frames(
        self,
        frames: list[SampledFrame],
        *,
        video_id: str,
    ) -> list[VisualObservation]:
        raise VisionAnalysisError("Simulated Bedrock timeout")


def _sample_scripted_segments() -> list[TranscriptSegment]:
    return [
        TranscriptSegment(2.0, 6.0, "Keep it moving slowly so nothing sticks.", is_mock=True),
        TranscriptSegment(12.0, 15.0, "Add a little more", is_mock=True),
        TranscriptSegment(21.0, 25.5, "Turn it down right about here.", is_mock=True),
        TranscriptSegment(31.0, 35.0, "Just a pinch of this one.", is_mock=True),
        TranscriptSegment(41.0, 46.0, "Let it rest for two minutes before serving.", is_mock=True),
    ]


def _sample_scripted_observations() -> list[VisualObservation]:
    return [
        VisualObservation(
            timestamp=3.4,
            frame_reference="frame_002",
            action="Person stirs batter clockwise with a wooden spoon",
            objects=["wooden spoon", "bowl", "batter"],
            gestures=["circular stirring motion"],
            is_mock=True,
        ),
        VisualObservation(
            timestamp=12.5,
            frame_reference="frame_001",
            action="Person adds sugar to a bowl",
            objects=["sugar", "bowl", "spoon"],
            gestures=["pouring motion"],
            is_mock=True,
        ),
        VisualObservation(
            timestamp=22.8,
            frame_reference="frame_003",
            action="Person turns the stovetop dial toward the low flame position",
            objects=["stovetop dial", "burner"],
            gestures=["turning dial counter-clockwise"],
            is_mock=True,
        ),
        VisualObservation(
            timestamp=32.6,
            frame_reference="frame_004",
            action="Person reaches toward a small jar partially obscured by steam",
            objects=[],
            gestures=["reaching toward jar"],
            is_ambiguous=True,
            uncertainty_note="Steam occludes the container label.",
            is_mock=True,
        ),
    ]


class TranscriptionTests(unittest.TestCase):
    def test_default_mock_transcription_is_explicit_and_never_fabricates_cooking_speech(self) -> None:
        adapter = MockTranscriptionAdapter()
        segments = adapter.transcribe(None, video_id="french_toast_01", language_code="en-IN")
        self.assertEqual(len(segments), 1)
        seg = segments[0]
        self.assertTrue(seg.is_mock)
        self.assertIsNone(seg.confidence)
        self.assertEqual(seg.speaker_label, "mock_placeholder")
        self.assertIn("[MOCK TRANSCRIPT]", seg.text)
        self.assertIn("en-IN", seg.text)
        for forbidden in ("sugar", "batter", "Add a little more", "pinch of this"):
            self.assertNotIn(forbidden.lower(), seg.text.lower())

    def test_parse_amazon_transcribe_audio_segments_preserves_provider_confidence(self) -> None:
        payload = {
            "results": {
                "audio_segments": [
                    {
                        "start_time": "12.0",
                        "end_time": "15.0",
                        "transcript": "Add a little more",
                        "speaker_label": "spk_0",
                    }
                ],
                "items": [
                    {"type": "pronunciation", "start_time": "12.0", "end_time": "12.4", "alternatives": [{"content": "Add", "confidence": "0.98"}]},
                    {"type": "pronunciation", "start_time": "12.5", "end_time": "12.6", "alternatives": [{"content": "a", "confidence": "0.94"}]},
                    {"type": "pronunciation", "start_time": "12.7", "end_time": "13.1", "alternatives": [{"content": "little", "confidence": "0.90"}]},
                    {"type": "pronunciation", "start_time": "13.2", "end_time": "13.8", "alternatives": [{"content": "more", "confidence": "0.96"}]},
                ],
            }
        }
        segments = _parse_transcribe_payload(payload)
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0].text, "Add a little more")
        self.assertEqual(segments[0].timestamp_start, 12.0)
        self.assertEqual(segments[0].timestamp_end, 15.0)
        self.assertEqual(segments[0].speaker_label, "spk_0")
        self.assertAlmostEqual(segments[0].confidence or 0.0, 0.945, places=3)
        self.assertFalse(segments[0].is_mock)

    def test_parse_amazon_transcribe_item_fallback_supports_hindi_punctuation(self) -> None:
        payload = {
            "results": {
                "items": [
                    {"type": "pronunciation", "start_time": "0.4", "end_time": "0.8", "speaker_label": "spk_0", "alternatives": [{"content": "इसमें", "confidence": "0.91"}]},
                    {"type": "pronunciation", "start_time": "0.9", "end_time": "1.2", "speaker_label": "spk_0", "alternatives": [{"content": "थोड़ा", "confidence": "0.95"}]},
                    {"type": "punctuation", "alternatives": [{"content": "।"}]},
                ]
            }
        }
        segments = _parse_transcribe_payload(payload)
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0].text, "इसमें थोड़ा।")
        self.assertEqual(segments[0].timestamp_start, 0.4)
        self.assertEqual(segments[0].timestamp_end, 1.2)
        self.assertAlmostEqual(segments[0].confidence or 0.0, 0.93, places=2)
        self.assertFalse(segments[0].is_mock)

    def test_parse_transcribe_empty_payload_returns_empty_list(self) -> None:
        self.assertEqual(_parse_transcribe_payload({"results": {}}), [])


class VisionTests(unittest.TestCase):
    def test_default_mock_vision_never_fabricates_objects_or_cooking_actions(self) -> None:
        adapter = MockVisionAdapter()
        frames = [
            SampledFrame(frame_reference="frame_0000", timestamp=0.0),
            SampledFrame(frame_reference="frame_0001", timestamp=2.0),
        ]
        observations = adapter.analyze_frames(frames, video_id="french_toast_01")
        self.assertEqual(len(observations), 2)
        for obs in observations:
            self.assertTrue(obs.is_mock)
            self.assertTrue(obs.is_ambiguous)
            self.assertIsNone(obs.action)
            self.assertIsNone(obs.confidence)
            self.assertEqual(obs.objects, [])
            self.assertEqual(obs.gestures, [])
            self.assertIn("[MOCK VISION]", obs.raw_observation or "")
            self.assertNotIn("sugar", (obs.raw_observation or "").lower())
            self.assertNotIn("batter", (obs.raw_observation or "").lower())

    def test_visual_observation_contract_formatting(self) -> None:
        sugar_obs = _sample_scripted_observations()[1]
        formatted = sugar_obs.to_contract_dict()
        self.assertEqual(
            set(formatted.keys()),
            {"timestamp", "action", "objects", "frame_reference"},
        )
        self.assertEqual(formatted["timestamp"], 12.5)
        self.assertEqual(formatted["frame_reference"], "frame_001")
        self.assertIn("sugar", formatted["objects"])
        self.assertTrue(sugar_obs.is_mock)

    def test_select_meaningful_frames_respects_interval_and_limit(self) -> None:
        frames = [SampledFrame(frame_reference=f"f{i}", timestamp=float(i) * 0.5) for i in range(20)]
        selected = select_meaningful_frames(frames, min_interval_seconds=2.0, max_frames=4)
        self.assertEqual(len(selected), 4)
        self.assertEqual([f.timestamp for f in selected], [0.0, 2.0, 4.0, 6.0])


class AlignmentTests(unittest.TestCase):
    def test_aligns_overlapping_sugar_action(self) -> None:
        speech = [TranscriptSegment(12.0, 15.0, "Add a little more")]
        obs = [
            VisualObservation(
                timestamp=12.5,
                frame_reference="frame_001",
                action="Person adds sugar to a bowl",
                objects=["sugar", "bowl"],
            ),
            VisualObservation(
                timestamp=40.0,
                frame_reference="frame_far",
                action="Person wipes counter",
                objects=["cloth"],
            ),
        ]
        aligned = align_segments_with_observations(speech, obs)
        self.assertEqual(len(aligned), 1)
        self.assertIsNotNone(aligned[0].primary_match)
        self.assertEqual(aligned[0].primary_match.observation.frame_reference, "frame_001")
        self.assertEqual(aligned[0].primary_match.temporal_relation, "overlap")
        self.assertEqual(len(aligned[0].matches), 1)

    def test_keeps_multiple_continuous_observations(self) -> None:
        speech = [TranscriptSegment(10.0, 15.0, "Add a little more")]
        obs = [
            VisualObservation(
                timestamp=11.0,
                frame_reference="frame_a",
                action="Person scoops sugar with a spoon",
                objects=["sugar", "spoon"],
            ),
            VisualObservation(
                timestamp=12.8,
                frame_reference="frame_b",
                action="Person adds sugar to a bowl",
                objects=["sugar", "bowl"],
            ),
        ]
        aligned = align_segments_with_observations(speech, obs)
        self.assertEqual(len(aligned[0].matches), 2)
        self.assertEqual(
            [m.observation.frame_reference for m in aligned[0].matches],
            ["frame_a", "frame_b"],
        )

    def test_missing_visual_evidence_does_not_force_match(self) -> None:
        speech = [TranscriptSegment(41.0, 46.0, "Let it rest for two minutes before serving.")]
        obs = [
            VisualObservation(
                timestamp=12.5,
                frame_reference="frame_001",
                action="Person adds sugar to a bowl",
                objects=["sugar", "bowl"],
            )
        ]
        aligned = align_segments_with_observations(speech, obs)
        self.assertIsNone(aligned[0].primary_match)
        self.assertEqual(aligned[0].matches, [])

    def test_missing_timestamps_reports_uncertainty_without_matching(self) -> None:
        speech = [TranscriptSegment(None, None, "Put it there.")]
        obs = [
            VisualObservation(
                timestamp=5.0,
                frame_reference="frame_01",
                action="Person places bowl on cooling rack",
                objects=["bowl", "cooling rack"],
            )
        ]
        aligned = align_segments_with_observations(speech, obs)
        self.assertIsNone(aligned[0].primary_match)
        self.assertTrue(aligned[0].is_ambiguous)
        self.assertIsNotNone(aligned[0].alignment_uncertainty)

    def test_ambiguous_multiple_objects_flagged_honestly(self) -> None:
        speech = [TranscriptSegment(10.0, 13.0, "Add a little more of this.")]
        obs = [
            VisualObservation(
                timestamp=11.0,
                frame_reference="frame_multi_1",
                action="Person reaches near a bowl",
                objects=["sugar", "salt", "bowl"],
            ),
            VisualObservation(
                timestamp=12.2,
                frame_reference="frame_multi_2",
                action="Person tilts container toward bowl",
                objects=["salt", "bowl"],
            ),
        ]
        aligned = align_segments_with_observations(speech, obs)
        self.assertTrue(aligned[0].is_ambiguous)
        self.assertIsNotNone(aligned[0].alignment_uncertainty)

    def test_hindi_and_hinglish_deictic_cues_detected(self) -> None:
        self.assertTrue(has_deictic_cue("इसमें थोड़ा और डालो"))
        self.assertTrue(has_deictic_cue("Yeh pan mein daal do"))
        self.assertFalse(has_deictic_cue("Preheat oven"))


class InterpretationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.interpreter = RuleBasedInterpreter()

    def test_enriches_with_sufficient_evidence_and_preserves_original_speech(self) -> None:
        speech = [TranscriptSegment(12.0, 15.0, "Add a little more")]
        obs = [
            VisualObservation(
                timestamp=12.5,
                frame_reference="frame_001",
                action="Person adds sugar to a bowl",
                objects=["sugar", "bowl"],
            )
        ]
        aligned = align_segments_with_observations(speech, obs)
        seg = self.interpreter.interpret(aligned)[0]
        self.assertEqual(seg.original_speech, "Add a little more")
        self.assertEqual(seg.detected_action, "Person adds sugar to a bowl")
        self.assertEqual(seg.referenced_object, "Sugar")
        self.assertEqual(seg.enriched_interpretation, "Add a little more sugar to the mixture")
        self.assertEqual(seg.visual_evidence.frame_reference, "frame_001")
        self.assertEqual(seg.visual_evidence.timestamp, 12.5)
        self.assertIsNone(seg.confidence)
        self.assertIsNone(seg.uncertainty)

    def test_does_not_hallucinate_when_evidence_is_ambiguous_or_missing(self) -> None:
        speech = [TranscriptSegment(31.0, 35.0, "Just a pinch of this one.")]
        obs = [
            VisualObservation(
                timestamp=32.6,
                frame_reference="frame_004",
                action="Person reaches toward an obscured jar",
                objects=[],
                is_ambiguous=True,
                uncertainty_note="Label is hidden by steam.",
            )
        ]
        aligned = align_segments_with_observations(speech, obs)
        seg = self.interpreter.interpret(aligned)[0]
        self.assertEqual(seg.original_speech, "Just a pinch of this one.")
        self.assertIsNone(seg.referenced_object)
        self.assertIsNone(seg.enriched_interpretation)
        self.assertIn("steam", seg.uncertainty or "")

    def test_structured_llm_prompt_is_valid_json(self) -> None:
        speech = [TranscriptSegment(12.0, 15.0, "Add a little more")]
        obs = [
            VisualObservation(
                timestamp=12.5,
                frame_reference="frame_001",
                action="Person adds sugar to a bowl",
                objects=["sugar", "bowl"],
            )
        ]
        aligned = align_segments_with_observations(speech, obs)[0]
        prompt_data = json.loads(build_interpretation_prompt(aligned))
        self.assertEqual(prompt_data["original_speech"], "Add a little more")
        self.assertEqual(prompt_data["visual_observations"][0]["frame_reference"], "frame_001")


class PipelineAndContractTests(unittest.TestCase):
    def test_full_pipeline_matches_shared_json_contract_with_injected_observations(self) -> None:
        pipeline = AndaazSePipeline(
            PipelineConfig.mock(),
            transcription_adapter=MockTranscriptionAdapter(_sample_scripted_segments()),
            vision_adapter=MockVisionAdapter(_sample_scripted_observations()),
        )
        output = pipeline.run_as_dict(video_id="video_001")

        self.assertEqual(validate_output_contract(output), [])
        self.assertEqual(set(output.keys()), {"video_id", "status", "segments"})
        self.assertEqual(output["video_id"], "video_001")
        self.assertEqual(output["status"], "completed")
        self.assertEqual(len(output["segments"]), 5)

        sugar = output["segments"][1]
        self.assertEqual(sugar["original_speech"], "Add a little more")
        self.assertEqual(sugar["referenced_object"], "Sugar")
        self.assertEqual(sugar["enriched_interpretation"], "Add a little more sugar to the mixture")
        self.assertEqual(
            sugar["visual_evidence"],
            {"timestamp": 12.5, "frame_reference": "frame_001"},
        )

        rest = output["segments"][4]
        self.assertEqual(rest["original_speech"], "Let it rest for two minutes before serving.")
        self.assertIsNone(rest["visual_evidence"])
        self.assertIsNone(rest["enriched_interpretation"])

    def test_failed_transcription_returns_failed_valid_contract(self) -> None:
        pipeline = AndaazSePipeline(
            PipelineConfig.mock(),
            transcription_adapter=_FailingTranscriptionAdapter(),
        )
        output = pipeline.run_as_dict(video_id="video_err")
        self.assertEqual(validate_output_contract(output), [])
        self.assertEqual(output["status"], "failed")
        self.assertEqual(output["segments"], [])

    def test_failed_vision_preserves_original_speech_as_incomplete(self) -> None:
        pipeline = AndaazSePipeline(
            PipelineConfig.mock(),
            transcription_adapter=MockTranscriptionAdapter(_sample_scripted_segments()),
            vision_adapter=_FailingVisionAdapter(),
        )
        output = pipeline.run_as_dict(
            video_id="video_inc",
            sampled_frames=[SampledFrame(frame_reference="frame_001", timestamp=12.5)],
        )
        self.assertEqual(validate_output_contract(output), [])
        self.assertEqual(output["status"], "incomplete")
        self.assertEqual(output["segments"][1]["original_speech"], "Add a little more")
        self.assertIsNone(output["segments"][1]["visual_evidence"])
        self.assertIn("Visual analysis unavailable", output["segments"][1]["uncertainty"] or "")

    def test_contract_validator_catches_invalid_fields(self) -> None:
        bad_payload = {
            "video_id": "",
            "status": "unknown",
            "segments": [
                {
                    "timestamp_start": 10.0,
                    "timestamp_end": 5.0,
                    "original_speech": 123,
                    "detected_action": None,
                    "referenced_object": None,
                    "enriched_interpretation": None,
                    "visual_evidence": None,
                    "confidence": 1.5,
                    "uncertainty": None,
                }
            ],
        }
        errors = validate_output_contract(bad_payload)
        self.assertGreaterEqual(len(errors), 5)

    def test_invalid_provider_config_raises_configuration_error(self) -> None:
        with self.assertRaises(ConfigurationError):
            PipelineConfig(transcribe_provider="unsupported")


def test_explicit_ai_mode_settings_and_nova_default() -> None:
    default_settings = Settings()
    assert default_settings.bedrock_model_id == DEFAULT_BEDROCK_MODEL_ID == "amazon.nova-lite-v1:0"
    assert default_settings.uses_mock_ai is True

    aws_settings = Settings(ai_mode="aws", s3_bucket_name="my-bucket")
    assert aws_settings.is_aws_ai_mode is True
    assert aws_settings.uses_mock_ai is False
    assert aws_settings.transcribe_backend == "aws"
    assert aws_settings.bedrock_backend == "aws"
    assert aws_settings.interpretation_provider == "bedrock"

    mock_settings = Settings(ai_mode="mock", transcribe_backend="aws", bedrock_backend="aws")
    assert mock_settings.uses_mock_ai is True
    assert mock_settings.transcribe_backend == "mock"
    assert mock_settings.bedrock_backend == "mock"


def test_factory_defaults_to_mock_and_switches_to_aws() -> None:
    mock_pipeline = build_ai_pipeline(Settings())
    assert isinstance(mock_pipeline.transcription_adapter, MockTranscriptionAdapter)
    assert isinstance(mock_pipeline.vision_adapter, MockVisionAdapter)
    assert isinstance(mock_pipeline.interpreter, RuleBasedInterpreter)

    aws_pipeline = build_ai_pipeline(Settings(ai_mode="aws", s3_bucket_name="my-bucket"))
    assert isinstance(aws_pipeline.transcription_adapter, AmazonTranscribeAdapter)
    assert isinstance(aws_pipeline.vision_adapter, BedrockVisionAdapter)
    assert isinstance(aws_pipeline.interpreter, BedrockInterpreter)


def test_mock_output_cannot_masquerade_as_real_output(
    test_settings: Settings,
    sample_video_path: Path,
) -> None:
    processor = LocalVideoProcessor(test_settings)
    video_result = processor.process(
        video_id="vid_honest_mock",
        video_path=sample_video_path,
        interval_seconds=1.0,
    )

    pipeline = build_ai_pipeline(test_settings)
    detailed = run_video_ai_analysis(
        pipeline=pipeline,
        video_id="vid_honest_mock",
        video_result=video_result,
        language_code="hi-IN",
    )

    # Even if caller passes AWS settings, is_mock=True on output forces is_placeholder=True
    spoofed_settings = Settings(ai_mode="aws", s3_bucket_name="bucket")
    response = to_transcript_response(
        video_id="vid_honest_mock",
        title="French Toast",
        language_code="hi-IN",
        generated_at=utc_now(),
        settings=spoofed_settings,
        detailed=detailed,
    )

    assert response.is_placeholder is True
    assert "[MOCK TRANSCRIPT]" in response.spoken_transcript.full_text
    assert "hi-IN" in response.spoken_transcript.full_text
    for fa in response.frame_analyses:
        assert fa.objects == []
        assert fa.gestures == []
        assert fa.actions == []
        assert "[MOCK VISION]" in fa.scene_summary
    for interp in response.enriched_interpretations:
        assert interp.context_added is False
        assert interp.enriched_text == interp.original_text
        assert interp.confidence is None


@pytest.mark.parametrize("lang_code", ["en-US", "en-IN", "hi-IN"])
def test_amazon_transcribe_uploads_actual_wav_bytes_and_uses_language_code(
    test_settings: Settings,
    sample_video_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    lang_code: str,
) -> None:
    processor = LocalVideoProcessor(test_settings)
    video_result = processor.process(
        video_id=f"vid_tr_{lang_code}",
        video_path=sample_video_path,
        interval_seconds=1.0,
    )
    extracted_wav = Path(video_result.metadata.audio_path)
    expected_wav_bytes = extracted_wav.read_bytes()

    captured: dict[str, Any] = {}

    class FakeS3:
        def upload_file(self, filename: str, bucket: str, key: str) -> None:
            captured["uploaded_bytes"] = Path(filename).read_bytes()
            captured["bucket"] = bucket
            captured["key"] = key

    class FakeTranscribe:
        def start_transcription_job(self, **kwargs) -> dict:
            captured["job_kwargs"] = kwargs
            return {}

        def get_transcription_job(self, TranscriptionJobName: str) -> dict:
            return {
                "TranscriptionJob": {
                    "TranscriptionJobStatus": "COMPLETED",
                    "Transcript": {"TranscriptFileUri": "https://example.test/transcript.json"},
                }
            }

    payload = {
        "results": {
            "audio_segments": [
                {
                    "start_time": "0.2",
                    "end_time": "1.8",
                    "transcript": "Flip the toast now.",
                    "speaker_label": "spk_0",
                }
            ],
            "items": [
                {
                    "type": "pronunciation",
                    "start_time": "0.2",
                    "end_time": "1.8",
                    "alternatives": [{"confidence": "0.97"}],
                }
            ],
        }
    }

    class FakeHTTPResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args) -> bool:
            return False

        def read(self) -> bytes:
            return json.dumps(payload).encode("utf-8")

    monkeypatch.setattr(
        "app.ai.transcription_adapter.urllib.request.urlopen",
        lambda url, timeout=30: FakeHTTPResponse(),
    )

    config = PipelineConfig(
        transcribe_provider="aws",
        s3_bucket_name="andaaz-test-bucket",
        language_code=lang_code,
        transcribe_poll_interval_seconds=0.0,
    )
    adapter = AmazonTranscribeAdapter(
        config,
        s3_client=FakeS3(),
        transcribe_client=FakeTranscribe(),
    )
    segments = adapter.transcribe(
        extracted_wav,
        video_id="vid_ft",
        language_code=lang_code,
    )

    assert captured["uploaded_bytes"] == expected_wav_bytes
    assert captured["bucket"] == "andaaz-test-bucket"
    assert captured["key"] == "andaaz-se/audio/vid_ft/audio.wav"
    assert captured["job_kwargs"]["LanguageCode"] == lang_code
    assert captured["job_kwargs"]["MediaFormat"] == "wav"
    assert captured["job_kwargs"]["Media"]["MediaFileUri"] == (
        "s3://andaaz-test-bucket/andaaz-se/audio/vid_ft/audio.wav"
    )
    assert segments[0].text == "Flip the toast now."
    assert segments[0].is_mock is False


def test_amazon_transcribe_fails_loudly_on_missing_credentials(tmp_path: Path) -> None:
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"RIFF" + b"\x00" * 64)

    class UnauthS3:
        def upload_file(self, filename: str, bucket: str, key: str) -> None:
            raise NoCredentialsError()

    adapter = AmazonTranscribeAdapter(
        PipelineConfig(transcribe_provider="aws", s3_bucket_name="andaaz-bucket"),
        s3_client=UnauthS3(),
    )
    with pytest.raises(ConfigurationError, match="NoCredentialsError"):
        adapter.transcribe(audio_file, video_id="vid_no_creds", language_code="en-US")


def test_amazon_transcribe_fails_loudly_on_silent_video() -> None:
    adapter = AmazonTranscribeAdapter(
        PipelineConfig(transcribe_provider="aws", s3_bucket_name="andaaz-bucket")
    )
    with pytest.raises(TranscriptionError, match="No audio stream"):
        adapter.transcribe(None, video_id="vid_silent", language_code="en-US")


def test_bedrock_nova_receives_actual_frame_bytes_and_never_fabricates_confidence(
    test_settings: Settings,
    sample_video_path: Path,
) -> None:
    processor = LocalVideoProcessor(test_settings)
    video_result = processor.process(
        video_id="vid_nova",
        video_path=sample_video_path,
        interval_seconds=1.0,
    )
    expected_frame_bytes = [Path(f.file_path).read_bytes() for f in video_result.frames]
    received_frame_bytes: list[bytes] = []
    received_models: list[str] = []

    class FakeNovaBedrock:
        def converse(self, **kwargs) -> dict:
            received_models.append(kwargs["modelId"])
            user_content = kwargs["messages"][0]["content"]
            img_blocks = [b for b in user_content if "image" in b]
            if img_blocks:
                received_frame_bytes.append(img_blocks[0]["image"]["source"]["bytes"])
                payload = {
                    "action": "Flipping French toast in a skillet",
                    "actions": ["Flipping French toast", "Holding spatula"],
                    "objects": ["French toast", "skillet", "spatula"],
                    "gestures": ["turning wrist"],
                    "raw_observation": "Hand uses spatula to flip bread slice in pan.",
                    "is_ambiguous": False,
                    "uncertainty_note": None,
                }
            else:
                payload = {
                    "referenced_object": "French toast",
                    "enriched_interpretation": "Flip the French toast slice now.",
                    "uncertainty": None,
                }
            return {
                "output": {
                    "message": {"content": [{"text": json.dumps(payload)}]}
                }
            }

    config = PipelineConfig(
        transcribe_provider="aws",
        vision_provider="bedrock",
        interpretation_provider="bedrock",
        bedrock_model_id=DEFAULT_BEDROCK_MODEL_ID,
        vision_sample_interval_seconds=1.0,
    )
    fake_client = FakeNovaBedrock()

    class FakeTranscribe:
        provider_name = "amazon_transcribe"

        def transcribe(self, audio_path, *, video_id, language_code=None, duration_seconds=None):
            return [
                TranscriptSegment(
                    timestamp_start=0.0,
                    timestamp_end=1.8,
                    text="Flip it now.",
                    confidence=0.96,
                    is_mock=False,
                )
            ]

    pipeline = AndaazSePipeline(
        config=config,
        transcription_adapter=FakeTranscribe(),
        vision_adapter=BedrockVisionAdapter(config, bedrock_client=fake_client),
        interpreter=BedrockInterpreter(config, bedrock_client=fake_client),
    )

    detailed = run_video_ai_analysis(
        pipeline=pipeline,
        video_id="vid_nova",
        video_result=video_result,
        language_code="en-US",
    )

    assert all(m == "amazon.nova-lite-v1:0" for m in received_models)
    assert received_frame_bytes == expected_frame_bytes
    assert all(o.is_mock is False and o.confidence is None for o in detailed.visual_observations)
    assert detailed.visual_observations[0].objects == ["French toast", "skillet", "spatula"]
    assert detailed.visual_observations[0].gestures == ["turning wrist"]
    assert detailed.output.segments[0].original_speech == "Flip it now."
    assert detailed.output.segments[0].enriched_interpretation == "Flip the French toast slice now."


def test_bedrock_fails_loudly_on_access_denied_without_falling_back_to_mock(
    test_settings: Settings,
    sample_video_path: Path,
) -> None:
    processor = LocalVideoProcessor(test_settings)
    video_result = processor.process(
        video_id="vid_denied",
        video_path=sample_video_path,
        interval_seconds=1.0,
    )

    class DeniedBedrock:
        def converse(self, **kwargs) -> dict:
            raise ClientError(
                {
                    "Error": {
                        "Code": "AccessDeniedException",
                        "Message": "You don't have access to the model with the specified model ID.",
                    }
                },
                "Converse",
            )

    config = PipelineConfig(
        vision_provider="bedrock",
        bedrock_model_id="amazon.nova-lite-v1:0",
        vision_sample_interval_seconds=1.0,
    )
    adapter = BedrockVisionAdapter(config, bedrock_client=DeniedBedrock())
    frames = [
        SampledFrame(
            frame_reference=f.frame_id,
            timestamp=f.timestamp,
            image_path=f.file_path,
        )
        for f in video_result.frames
    ]

    with pytest.raises(ConfigurationError, match="AccessDeniedException"):
        adapter.analyze_frames(frames, video_id="vid_denied")


def test_invalid_ai_mode_rejected_and_never_defaults_to_mock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AI_MODE", "invalid_mode")
    with pytest.raises(ConfigurationError, match="Invalid AI_MODE"):
        PipelineConfig.from_env()

    with pytest.raises(PydanticValidationError):
        Settings(ai_mode="invalid_mode")  # type: ignore[arg-type]


def test_interpretation_provider_standardized_and_consistent_precedence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AI_MODE", "aws")
    monkeypatch.setenv("INTERPRETATION_PROVIDER", "rule_based")
    monkeypatch.delenv("ANDAAZ_INTERPRETATION_PROVIDER", raising=False)
    monkeypatch.delenv("BEDROCK_MODEL_ID", raising=False)

    pipe_cfg = PipelineConfig.from_env()
    assert pipe_cfg.transcribe_provider == "aws"
    assert pipe_cfg.vision_provider == "bedrock"
    assert pipe_cfg.interpretation_provider == "rule_based"

    settings = Settings(ai_mode="aws", interpretation_provider="rule_based")
    assert settings.interpretation_provider == "rule_based"
    assert PipelineConfig.from_settings(settings).interpretation_provider == "rule_based"


def test_explicit_empty_bedrock_model_id_rejected_in_aws_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AI_MODE", "aws")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "")
    with pytest.raises(ConfigurationError, match="BEDROCK_MODEL_ID"):
        PipelineConfig.from_env()

    with pytest.raises(ConfigurationError, match="BEDROCK_MODEL_ID"):
        PipelineConfig(vision_provider="bedrock", bedrock_model_id="  ")


def test_bedrock_respects_requested_interval_seconds(tmp_path: Path) -> None:
    frames: list[SampledFrame] = []
    for idx in range(5):
        img_path = tmp_path / f"f{idx}.jpg"
        img_path.write_bytes(b"\xff\xd8\xff\xd9")
        frames.append(
            SampledFrame(
                frame_reference=f"frame_{idx:04d}",
                timestamp=idx * 0.5,
                image_path=str(img_path),
            )
        )

    called_timestamps: list[str] = []

    class FakeBedrock:
        def converse(self, **kwargs) -> dict:
            text_block = next(b["text"] for b in kwargs["messages"][0]["content"] if "text" in b)
            called_timestamps.append(text_block)
            return {
                "output": {
                    "message": {
                        "content": [
                            {
                                "text": json.dumps(
                                    {
                                        "action": "test",
                                        "objects": [],
                                        "gestures": [],
                                        "raw_observation": "test frame",
                                        "is_ambiguous": False,
                                        "uncertainty_note": None,
                                    }
                                )
                            }
                        ]
                    }
                }
            }

    config = PipelineConfig(
        vision_provider="bedrock",
        vision_sample_interval_seconds=2.0,
        max_frames_for_vision=8,
        bedrock_model_id="amazon.nova-lite-v1:0",
    )
    adapter = BedrockVisionAdapter(config, bedrock_client=FakeBedrock())

    # Override interval to 0.5s: all 5 frames must be analyzed instead of dropping to 0.0 and 2.0
    observations = adapter.analyze_frames(frames, video_id="vid_int", min_interval_seconds=0.5)
    assert len(observations) == 5
    assert [o.timestamp for o in observations] == [0.0, 0.5, 1.0, 1.5, 2.0]
    assert len(called_timestamps) == 5


def test_parse_transcribe_speaker_labels_fallback_format() -> None:
    payload = {
        "results": {
            "speaker_labels": {
                "segments": [
                    {
                        "speaker_label": "spk_0",
                        "items": [
                            {"start_time": "0.0", "end_time": "0.4"},
                            {"start_time": "0.5", "end_time": "0.9"},
                        ],
                    },
                    {
                        "speaker_label": "spk_1",
                        "items": [
                            {"start_time": "1.0", "end_time": "1.4"},
                        ],
                    },
                ]
            },
            "items": [
                {"type": "pronunciation", "start_time": "0.0", "end_time": "0.4", "alternatives": [{"content": "Hello", "confidence": "0.95"}]},
                {"type": "pronunciation", "start_time": "0.5", "end_time": "0.9", "alternatives": [{"content": "chef", "confidence": "0.91"}]},
                {"type": "pronunciation", "start_time": "1.0", "end_time": "1.4", "alternatives": [{"content": "Ready", "confidence": "0.99"}]},
            ],
        }
    }
    segments = _parse_transcribe_payload(payload)
    assert len(segments) == 2
    assert segments[0].speaker_label == "spk_0"
    assert segments[0].text == "Hello chef"
    assert segments[1].speaker_label == "spk_1"
    assert segments[1].text == "Ready"


def test_transcribe_polling_clamps_sleep_to_remaining_timeout(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"RIFF" + b"\x00" * 64)

    class FakeS3:
        def upload_file(self, filename: str, bucket: str, key: str) -> None:
            return None

    class InProgressTranscribe:
        def start_transcription_job(self, **kwargs) -> dict:
            return {}

        def get_transcription_job(self, TranscriptionJobName: str) -> dict:
            return {"TranscriptionJob": {"TranscriptionJobStatus": "IN_PROGRESS"}}

    sleep_calls: list[float] = []
    now = {"t": 100.0}

    def fake_monotonic() -> float:
        return now["t"]

    def fake_sleep(seconds: float) -> None:
        sleep_calls.append(seconds)
        now["t"] += seconds

    monkeypatch.setattr("app.ai.transcription_adapter.time.monotonic", fake_monotonic)
    monkeypatch.setattr("app.ai.transcription_adapter.time.sleep", fake_sleep)

    config = PipelineConfig(
        transcribe_provider="aws",
        s3_bucket_name="bucket",
        transcribe_poll_interval_seconds=2.0,
        transcribe_timeout_seconds=3.0,
    )
    adapter = AmazonTranscribeAdapter(
        config,
        s3_client=FakeS3(),
        transcribe_client=InProgressTranscribe(),
    )
    with pytest.raises(TranscriptionError, match="timed out"):
        adapter.transcribe(audio_file, video_id="vid_timeout", language_code="en-US")

    assert sleep_calls == [2.0, 1.0]


def test_transcribe_bad_request_and_no_region_classified_as_config_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"RIFF" + b"\x00" * 64)

    class FakeS3:
        def upload_file(self, filename: str, bucket: str, key: str) -> None:
            return None

    class BadRequestTranscribe:
        def start_transcription_job(self, **kwargs) -> dict:
            raise ClientError(
                {
                    "Error": {
                        "Code": "BadRequestException",
                        "Message": "Language code is not supported.",
                    }
                },
                "StartTranscriptionJob",
            )

    adapter = AmazonTranscribeAdapter(
        PipelineConfig(transcribe_provider="aws", s3_bucket_name="bucket"),
        s3_client=FakeS3(),
        transcribe_client=BadRequestTranscribe(),
    )
    with pytest.raises(ConfigurationError, match="BadRequestException"):
        adapter.transcribe(audio_file, video_id="vid_badreq", language_code="xx-YY")

    class FakeBoto3NoRegion:
        def client(self, service_name: str, region_name: str):
            raise NoRegionError()

    monkeypatch.setattr(AmazonTranscribeAdapter, "_import_boto3", staticmethod(lambda: FakeBoto3NoRegion()))
    adapter_no_region = AmazonTranscribeAdapter(
        PipelineConfig(transcribe_provider="aws", s3_bucket_name="bucket"),
    )
    with pytest.raises(ConfigurationError, match="NoRegionError"):
        adapter_no_region.transcribe(audio_file, video_id="vid_noregion", language_code="en-US")


def test_transcribe_reuses_s3_uri_without_uploading_twice() -> None:
    class FailingUploadS3:
        def upload_file(self, *args, **kwargs) -> None:
            raise AssertionError("upload_file must not be called when reusing an s3:// URI")

    class FakeTranscribe:
        def __init__(self) -> None:
            self.media_uri = None

        def start_transcription_job(self, **kwargs) -> dict:
            self.media_uri = kwargs["Media"]["MediaFileUri"]
            return {}

        def get_transcription_job(self, TranscriptionJobName: str) -> dict:
            return {"TranscriptionJob": {"TranscriptionJobStatus": "FAILED", "FailureReason": "stop"}}

    fake_tr = FakeTranscribe()
    adapter = AmazonTranscribeAdapter(
        PipelineConfig(transcribe_provider="aws", s3_bucket_name="bucket"),
        s3_client=FailingUploadS3(),
        transcribe_client=fake_tr,
    )
    with pytest.raises(TranscriptionError, match="stop"):
        adapter.transcribe(
            "s3://bucket/processed/vid_1/audio.wav",
            video_id="vid_1",
            language_code="en-US",
        )
    assert fake_tr.media_uri == "s3://bucket/processed/vid_1/audio.wav"

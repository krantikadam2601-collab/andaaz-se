"""Comprehensive credential-free unit tests for the Andaaz Se AI pipeline."""

from __future__ import annotations

import json
import unittest
from typing import Any

from ai_pipeline.alignment import align_segments_with_observations
from ai_pipeline.configuration import PipelineConfig
from ai_pipeline.exceptions import ConfigurationError, TranscriptionError, VisionAnalysisError
from ai_pipeline.interpretation import RuleBasedInterpreter, build_interpretation_prompt
from ai_pipeline.pipeline import AndaazSePipeline
from ai_pipeline.schemas import (
    SampledFrame,
    TranscriptSegment,
    VisualObservation,
    validate_output_contract,
)
from ai_pipeline.transcription_adapter import (
    MockTranscriptionAdapter,
    _parse_transcribe_payload,
)
from ai_pipeline.vision_adapter import (
    MockVisionAdapter,
    select_meaningful_frames,
)


class _FailingTranscriptionAdapter:
    provider_name = "failing_mock"

    def transcribe(self, audio_path: Any, *, video_id: str, language_code: str | None = None) -> list[TranscriptSegment]:
        raise TranscriptionError("Simulated missing audio stream")


class _FailingVisionAdapter:
    provider_name = "failing_mock"

    def analyze_frames(self, frames: list[SampledFrame], *, video_id: str) -> list[VisualObservation]:
        raise VisionAnalysisError("Simulated Bedrock timeout")


class TranscriptionTests(unittest.TestCase):
    def test_mock_transcription_returns_verbatim_timestamped_segments(self) -> None:
        adapter = MockTranscriptionAdapter()
        segments = adapter.transcribe(None, video_id="video_001")
        self.assertGreaterEqual(len(segments), 3)
        self.assertTrue(all(seg.is_mock for seg in segments))

        sugar_seg = next(seg for seg in segments if "Add a little more" in seg.text)
        self.assertEqual(sugar_seg.timestamp_start, 12.0)
        self.assertEqual(sugar_seg.timestamp_end, 15.0)
        self.assertEqual(sugar_seg.text, "Add a little more")
        self.assertIsNone(sugar_seg.confidence)

    def test_parse_amazon_transcribe_audio_segments_preserves_provider_confidence(self) -> None:
        payload = {
            "results": {
                "audio_segments": [
                    {"start_time": "12.0", "end_time": "15.0", "transcript": "Add a little more"}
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
        self.assertAlmostEqual(segments[0].confidence or 0.0, 0.945, places=3)
        self.assertFalse(segments[0].is_mock)

    def test_parse_transcribe_empty_payload_returns_empty_list(self) -> None:
        self.assertEqual(_parse_transcribe_payload({"results": {}}), [])


class VisionTests(unittest.TestCase):
    def test_visual_observation_contract_formatting(self) -> None:
        adapter = MockVisionAdapter()
        observations = adapter.analyze_frames([], video_id="video_001")
        sugar_obs = next(o for o in observations if o.frame_reference == "frame_001")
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

    def test_unknown_frame_in_mock_mode_does_not_fabricate_objects(self) -> None:
        adapter = MockVisionAdapter()
        obs_list = adapter.analyze_frames(
            [SampledFrame(frame_reference="frame_unknown", timestamp=9.0)],
            video_id="video_001",
        )
        self.assertEqual(len(obs_list), 1)
        self.assertIsNone(obs_list[0].action)
        self.assertEqual(obs_list[0].objects, [])
        self.assertTrue(obs_list[0].is_ambiguous)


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
        outputs = self.interpreter.interpret(aligned)
        seg = outputs[0]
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
    def test_full_mock_pipeline_matches_shared_json_contract(self) -> None:
        pipeline = AndaazSePipeline(PipelineConfig.mock())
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

        # Segment with no visual frame remains honest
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


if __name__ == "__main__":
    unittest.main()

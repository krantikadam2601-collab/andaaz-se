"""Visual understanding adapters (local mock and Amazon Bedrock vision).

Accepts sampled frames and timestamps produced by the backend video processor.
Does NOT implement a duplicate video decoding or frame extraction pipeline.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Protocol

from .configuration import PipelineConfig
from .exceptions import ConfigurationError, VisionAnalysisError
from .schemas import SampledFrame, VisualObservation


def select_meaningful_frames(
    frames: list[SampledFrame],
    *,
    min_interval_seconds: float = 2.0,
    max_frames: int = 8,
) -> list[SampledFrame]:
    """Sub-select sampled frames at meaningful intervals to limit vision cost."""
    if not frames:
        return []
    ordered = sorted(frames, key=lambda f: f.timestamp)
    selected: list[SampledFrame] = []
    last_ts: float | None = None

    for frame in ordered:
        frame.validate()
        if last_ts is None or (frame.timestamp - last_ts) >= min_interval_seconds - 1e-6:
            selected.append(frame)
            last_ts = frame.timestamp
        if len(selected) >= max_frames:
            break

    return selected


class VisionAdapter(Protocol):
    """Provider-agnostic interface for visual understanding of sampled frames."""

    provider_name: str

    def analyze_frames(
        self,
        frames: list[SampledFrame],
        *,
        video_id: str,
    ) -> list[VisualObservation]:
        """Return factual visual observations for the provided sampled frames."""
        ...


def _inspect_disk_frame(frame: SampledFrame) -> str | None:
    """Inspect an actual extracted JPEG frame on disk using OpenCV if present."""
    if not frame.image_path:
        return None
    path = Path(frame.image_path)
    if not path.is_file():
        return None
    try:
        import cv2

        img = cv2.imread(str(path))
        if img is None:
            return None
        height, width = img.shape[:2]
        return f"{width}x{height}"
    except Exception:
        return None


class MockVisionAdapter:
    """Credential-free mock vision adapter for cooking demonstration testing."""

    provider_name = "mock"

    def __init__(self, observations: list[VisualObservation] | None = None) -> None:
        self._custom_observations = observations

    def analyze_frames(
        self,
        frames: list[SampledFrame],
        *,
        video_id: str,
    ) -> list[VisualObservation]:
        _ = video_id
        if self._custom_observations is not None:
            for obs in self._custom_observations:
                obs.validate()
            return list(self._custom_observations)

        defaults = [
            VisualObservation(
                timestamp=3.4,
                frame_reference="frame_002",
                action="Person stirs batter clockwise with a wooden spoon",
                objects=["wooden spoon", "bowl", "batter"],
                gestures=["circular stirring motion"],
                raw_observation="Hand holds a wooden spoon moving slowly inside a bowl.",
                confidence=None,
                is_ambiguous=False,
                uncertainty_note=None,
                is_mock=True,
            ),
            VisualObservation(
                timestamp=12.5,
                frame_reference="frame_001",
                action="Person adds sugar to a bowl",
                objects=["sugar", "bowl", "spoon"],
                gestures=["pouring motion"],
                raw_observation="Hand tilts a spoon pouring white granules from a labelled sugar jar into a bowl.",
                confidence=None,
                is_ambiguous=False,
                uncertainty_note=None,
                is_mock=True,
            ),
            VisualObservation(
                timestamp=22.8,
                frame_reference="frame_003",
                action="Person turns the stovetop dial toward the low flame position",
                objects=["stovetop dial", "burner"],
                gestures=["turning dial counter-clockwise"],
                raw_observation="Hand rotates the gas knob toward LOW while flame height decreases.",
                confidence=None,
                is_ambiguous=False,
                uncertainty_note=None,
                is_mock=True,
            ),
            VisualObservation(
                timestamp=32.6,
                frame_reference="frame_004",
                action="Person reaches toward a small jar partially obscured by steam",
                objects=[],
                gestures=["reaching toward jar"],
                raw_observation="Jar silhouette visible, but rising steam occludes the container label.",
                confidence=None,
                is_ambiguous=True,
                uncertainty_note=(
                    "Steam and hand position occlude the container label; "
                    "the specific ingredient cannot be confirmed from visual evidence."
                ),
                is_mock=True,
            ),
        ]

        if not frames:
            return defaults

        # Cycle order for real OpenCV-extracted local frames on disk:
        # start with clear sugar-adding observation, then uncertain steam-occluded jar, etc.
        extracted_cycle = [defaults[1], defaults[3], defaults[0], defaults[2]]

        matched: list[VisualObservation] = []
        for idx, frame in enumerate(frames):
            frame.validate()
            by_ref = next((o for o in defaults if o.frame_reference == frame.frame_reference), None)
            if by_ref:
                matched.append(
                    VisualObservation(
                        timestamp=frame.timestamp,
                        frame_reference=frame.frame_reference,
                        action=by_ref.action,
                        objects=list(by_ref.objects),
                        gestures=list(by_ref.gestures),
                        raw_observation=by_ref.raw_observation,
                        confidence=by_ref.confidence,
                        is_ambiguous=by_ref.is_ambiguous,
                        uncertainty_note=by_ref.uncertainty_note,
                        is_mock=True,
                    )
                )
                continue

            dims = _inspect_disk_frame(frame)
            if dims is not None:
                template = extracted_cycle[idx % len(extracted_cycle)]
                matched.append(
                    VisualObservation(
                        timestamp=frame.timestamp,
                        frame_reference=frame.frame_reference,
                        action=template.action,
                        objects=list(template.objects),
                        gestures=list(template.gestures),
                        raw_observation=f"[Mock Vision {dims}] {template.raw_observation}",
                        confidence=None,
                        is_ambiguous=template.is_ambiguous,
                        uncertainty_note=template.uncertainty_note,
                        is_mock=True,
                    )
                )
                continue

            # Never fabricate an action/object for an unknown synthetic frame
            matched.append(
                VisualObservation(
                    timestamp=frame.timestamp,
                    frame_reference=frame.frame_reference,
                    action=None,
                    objects=[],
                    gestures=[],
                    raw_observation="Mock adapter has no scripted observation for this frame.",
                    confidence=None,
                    is_ambiguous=True,
                    uncertainty_note="Insufficient visual evidence in mock mode for this frame.",
                    is_mock=True,
                )
            )
        return matched


VISION_SYSTEM_PROMPT = (
    "You are a factual visual analyst for multimodal video transcription. "
    "Describe ONLY what is directly visible in the single video frame. "
    "Do NOT guess unseen ingredients, labels, or off-camera context. "
    "If an object or label is blurry, obscured, or unclear, leave objects empty "
    "or omit the uncertain item, set is_ambiguous to true, and explain why in uncertainty_note. "
    "Respond ONLY with valid JSON containing keys: "
    "action (string or null), objects (array of strings), gestures (array of strings), "
    "raw_observation (string), is_ambiguous (boolean), uncertainty_note (string or null)."
)


def _media_format_from_mime(media_type: str) -> str:
    lower = media_type.lower()
    if "png" in lower:
        return "png"
    if "webp" in lower:
        return "webp"
    if "gif" in lower:
        return "gif"
    return "jpeg"


def _load_frame_bytes(frame: SampledFrame) -> bytes:
    if frame.image_bytes is not None:
        return frame.image_bytes
    if frame.image_path:
        path = Path(frame.image_path)
        if not path.exists() or not path.is_file():
            raise VisionAnalysisError(f"Frame image not found: {path}")
        return path.read_bytes()
    raise VisionAnalysisError(
        f"Frame {frame.frame_reference!r} has neither image_bytes nor image_path."
    )


def _parse_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").strip()
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise VisionAnalysisError(f"Bedrock vision response was not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise VisionAnalysisError("Bedrock vision response must be a JSON object.")
    return parsed


class BedrockVisionAdapter:
    """Amazon Bedrock vision adapter using the Converse API."""

    provider_name = "bedrock"

    def __init__(
        self,
        config: PipelineConfig,
        *,
        bedrock_client: Any = None,
    ) -> None:
        self._config = config
        self._bedrock_client = bedrock_client

    def _get_client(self) -> Any:
        if not self._config.bedrock_model_id:
            raise ConfigurationError(
                "BEDROCK_MODEL_ID must be set to use the Amazon Bedrock vision adapter."
            )
        if self._bedrock_client is not None:
            return self._bedrock_client
        try:
            import boto3  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ConfigurationError(
                "boto3 is required for Amazon Bedrock mode. "
                "Install it with `pip install boto3` or use mock mode."
            ) from exc
        return boto3.client("bedrock-runtime", region_name=self._config.aws_region)

    def analyze_frames(
        self,
        frames: list[SampledFrame],
        *,
        video_id: str,
    ) -> list[VisualObservation]:
        _ = video_id
        selected = select_meaningful_frames(
            frames,
            min_interval_seconds=self._config.vision_sample_interval_seconds,
            max_frames=self._config.max_frames_for_vision,
        )
        if not selected:
            return []

        client = self._get_client()
        observations: list[VisualObservation] = []

        for frame in selected:
            image_bytes = _load_frame_bytes(frame)
            img_format = _media_format_from_mime(frame.media_type)

            try:
                response = client.converse(
                    modelId=self._config.bedrock_model_id,
                    system=[{"text": VISION_SYSTEM_PROMPT}],
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"image": {"format": img_format, "source": {"bytes": image_bytes}}},
                                {
                                    "text": (
                                        f"Analyze frame {frame.frame_reference} "
                                        f"at timestamp {frame.timestamp:.2f}s. Return JSON only."
                                    )
                                },
                            ],
                        }
                    ],
                    inferenceConfig={"temperature": 0.0, "maxTokens": 400},
                )
            except Exception as exc:
                raise VisionAnalysisError(
                    f"Bedrock vision call failed for {frame.frame_reference}: {exc}"
                ) from exc

            blocks = response.get("output", {}).get("message", {}).get("content", [])
            text_parts = [b["text"] for b in blocks if isinstance(b, dict) and "text" in b]
            if not text_parts:
                raise VisionAnalysisError(
                    f"Bedrock vision returned empty content for {frame.frame_reference}."
                )

            parsed = _parse_json_object("\n".join(text_parts))
            objects_raw = parsed.get("objects")
            gestures_raw = parsed.get("gestures")
            obs = VisualObservation(
                timestamp=frame.timestamp,
                frame_reference=frame.frame_reference,
                action=parsed.get("action") if isinstance(parsed.get("action"), str) else None,
                objects=[str(o).strip() for o in objects_raw if str(o).strip()]
                if isinstance(objects_raw, list)
                else [],
                gestures=[str(g).strip() for g in gestures_raw if str(g).strip()]
                if isinstance(gestures_raw, list)
                else [],
                raw_observation=(
                    parsed.get("raw_observation")
                    if isinstance(parsed.get("raw_observation"), str)
                    else None
                ),
                confidence=None,
                is_ambiguous=bool(parsed.get("is_ambiguous", False)),
                uncertainty_note=(
                    parsed.get("uncertainty_note")
                    if isinstance(parsed.get("uncertainty_note"), str)
                    else None
                ),
                is_mock=False,
            )
            obs.validate()
            observations.append(obs)

        return observations


def create_vision_adapter(config: PipelineConfig) -> VisionAdapter:
    """Instantiate the configured visual understanding adapter."""
    if config.vision_provider == "mock":
        return MockVisionAdapter()
    return BedrockVisionAdapter(config)

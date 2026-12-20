"""Visual understanding adapters (local mock and Amazon Bedrock Nova vision).

Accepts sampled frames and timestamps produced by the backend video processor.
Does NOT implement a duplicate video decoding or frame extraction pipeline.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Protocol

from .configuration import PipelineConfig
from .exceptions import ConfigurationError, VisionAnalysisError, classify_aws_exception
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
        min_interval_seconds: float | None = None,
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
    """Credential-free mock vision adapter.

    Never fabricates objects, gestures, or actions (e.g. sugar/batter/spoons).
    When no custom unit-test observations are injected, emits clearly labeled
    [MOCK VISION] placeholders marked is_mock=True and is_ambiguous=True so
    mock output can never masquerade as real visual analysis.
    """

    provider_name = "mock"

    def __init__(self, observations: list[VisualObservation] | None = None) -> None:
        self._custom_observations = observations

    def analyze_frames(
        self,
        frames: list[SampledFrame],
        *,
        video_id: str,
        min_interval_seconds: float | None = None,
    ) -> list[VisualObservation]:
        _ = (video_id, min_interval_seconds)
        if self._custom_observations is not None:
            for obs in self._custom_observations:
                obs.validate()
            return list(self._custom_observations)

        if not frames:
            return [
                VisualObservation(
                    timestamp=0.0,
                    frame_reference="mock_frame_0000",
                    action=None,
                    objects=[],
                    gestures=[],
                    raw_observation=(
                        "[MOCK VISION] Visual frame analysis is disabled in mock mode; "
                        "no video frames were analyzed."
                    ),
                    confidence=None,
                    is_ambiguous=True,
                    uncertainty_note=(
                        "Mock mode does not inspect video content. "
                        "Set AI_MODE=aws for Amazon Bedrock Nova vision analysis."
                    ),
                    is_mock=True,
                )
            ]

        observations: list[VisualObservation] = []
        for frame in frames:
            frame.validate()
            dims = _inspect_disk_frame(frame)
            dim_note = f" ({dims})" if dims else ""
            observations.append(
                VisualObservation(
                    timestamp=frame.timestamp,
                    frame_reference=frame.frame_reference,
                    action=None,
                    objects=[],
                    gestures=[],
                    raw_observation=(
                        f"[MOCK VISION] Visual analysis disabled in mock mode for "
                        f"{frame.frame_reference}{dim_note} at {frame.timestamp:.2f}s; "
                        "actual frame content was not analyzed."
                    ),
                    confidence=None,
                    is_ambiguous=True,
                    uncertainty_note=(
                        "Mock mode does not inspect video frames. "
                        "Set AI_MODE=aws for Amazon Bedrock Nova vision analysis."
                    ),
                    is_mock=True,
                )
            )
        return observations


VISION_SYSTEM_PROMPT = (
    "You are a factual visual analyst for multimodal video transcription. "
    "Describe ONLY what is directly visible in the single video frame. "
    "Do NOT guess unseen items, ingredients, labels, or off-camera context. "
    "If an object, text, or action is blurry, obscured, or unclear, omit uncertain items, "
    "set is_ambiguous to true, and explain why in uncertainty_note. "
    "Respond ONLY with valid JSON containing keys: "
    "action (string or null), actions (array of strings), objects (array of strings), "
    "gestures (array of strings), raw_observation (string), is_ambiguous (boolean), "
    "uncertainty_note (string or null)."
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
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise VisionAnalysisError(f"Bedrock vision response was not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise VisionAnalysisError("Bedrock vision response must be a JSON object.")
    return parsed


class BedrockVisionAdapter:
    """Amazon Bedrock vision adapter (Amazon Nova multimodal via Converse API)."""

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
                "BEDROCK_MODEL_ID must be set to use Amazon Bedrock vision (e.g. amazon.nova-lite-v1:0)."
            )
        if self._bedrock_client is not None:
            return self._bedrock_client
        try:
            import boto3  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ConfigurationError(
                "boto3 is required for Amazon Bedrock mode. "
                "Install it with `pip install boto3` or use AI_MODE=mock."
            ) from exc
        try:
            return boto3.client("bedrock-runtime", region_name=self._config.bedrock_region)
        except Exception as exc:
            raise classify_aws_exception(
                exc,
                service="Amazon Bedrock Vision (client init)",
                runtime_error_cls=VisionAnalysisError,
            ) from exc

    def analyze_frames(
        self,
        frames: list[SampledFrame],
        *,
        video_id: str,
        min_interval_seconds: float | None = None,
    ) -> list[VisualObservation]:
        _ = video_id
        effective_interval = (
            min_interval_seconds
            if min_interval_seconds is not None
            else self._config.vision_sample_interval_seconds
        )
        selected = select_meaningful_frames(
            frames,
            min_interval_seconds=effective_interval,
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
                    inferenceConfig={"temperature": 0.0, "maxTokens": 450},
                )
            except Exception as exc:
                raise classify_aws_exception(
                    exc,
                    service=f"Amazon Bedrock Vision ({self._config.bedrock_model_id})",
                    runtime_error_cls=VisionAnalysisError,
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
            actions_raw = parsed.get("actions")

            primary_action = (
                parsed.get("action").strip()
                if isinstance(parsed.get("action"), str) and parsed.get("action").strip()
                else None
            )
            if primary_action is None and isinstance(actions_raw, list):
                cleaned_actions = [str(a).strip() for a in actions_raw if str(a).strip()]
                primary_action = "; ".join(cleaned_actions) if cleaned_actions else None

            obs = VisualObservation(
                timestamp=frame.timestamp,
                frame_reference=frame.frame_reference,
                action=primary_action,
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
                # Never fabricate confidence scores when the model does not emit one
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

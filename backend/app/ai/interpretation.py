"""Contextual interpretation module (rule-based local and Amazon Bedrock LLM).

Enriches ambiguous speech ONLY when supported by aligned visual evidence.
Never alters original_speech, never invents objects/ingredients, and never
fabricates confidence scores.
"""

from __future__ import annotations

import json
import re
from typing import Any, Protocol

from .alignment import has_deictic_cue
from .configuration import PipelineConfig
from .exceptions import ConfigurationError, PipelineError, classify_aws_exception
from .schemas import (
    AlignedSegment,
    OutputSegment,
    VisualEvidenceOutput,
)

INTERPRETATION_SYSTEM_PROMPT = (
    "You are a conservative multimodal context interpreter for Andaaz Se. "
    "Given verbatim original speech and aligned factual visual observations, "
    "produce a concise enriched interpretation ONLY if the visual evidence clearly "
    "resolves an ambiguous or deictic phrase in the speech.\n"
    "STRICT RULES:\n"
    "1. Never rewrite, censor, or alter original_speech.\n"
    "2. Never invent ingredients, objects, quantities, or actions not present in the visual evidence.\n"
    "3. If visual evidence is ambiguous, occluded, or shows multiple possible referents, "
    "set referenced_object to null (or state uncertainty) and explain the gap in uncertainty.\n"
    "4. If the speech is already clear without enrichment or no evidence supports enrichment, "
    "set enriched_interpretation to null.\n"
    "5. Respond ONLY with valid JSON containing keys: "
    "referenced_object (string or null), enriched_interpretation (string or null), "
    "uncertainty (string or null)."
)


def _format_object_label(obj: str) -> str:
    cleaned = obj.strip()
    if not cleaned:
        return cleaned
    return cleaned[0].upper() + cleaned[1:]


def _choose_primary_object(aligned: AlignedSegment) -> str | None:
    """Return a single referenced object only when evidence supports one clearly."""
    if aligned.is_ambiguous:
        return None
    if not aligned.candidate_objects:
        return None
    return _format_object_label(aligned.candidate_objects[0])


def _calculate_grounded_confidence(aligned: AlignedSegment) -> float | None:
    """Compute confidence strictly from real provider scores; return None if unavailable."""
    scores: list[float] = []
    if aligned.segment.confidence is not None:
        scores.append(aligned.segment.confidence)
    if aligned.primary_match and aligned.primary_match.observation.confidence is not None:
        scores.append(aligned.primary_match.observation.confidence)
    if not scores:
        return None
    return round(sum(scores) / len(scores), 4)


def _strip_trailing_punct(text: str) -> str:
    return re.sub(r"[.!?]+$", "", text.strip())


def build_interpretation_prompt(aligned: AlignedSegment) -> str:
    """Build a structured JSON prompt for LLM-based contextual interpretation."""
    evidence_lines = []
    for match in aligned.matches:
        obs = match.observation
        evidence_lines.append(
            {
                "timestamp": obs.timestamp,
                "frame_reference": obs.frame_reference,
                "temporal_relation": match.temporal_relation,
                "relevance_score": match.relevance_score,
                "action": obs.action,
                "objects": obs.objects,
                "raw_observation": obs.raw_observation,
                "is_ambiguous": obs.is_ambiguous,
                "uncertainty_note": obs.uncertainty_note,
            }
        )
    payload = {
        "original_speech": aligned.segment.text,
        "timestamp_start": aligned.segment.timestamp_start,
        "timestamp_end": aligned.segment.timestamp_end,
        "visual_observations": evidence_lines,
        "alignment_uncertainty": aligned.alignment_uncertainty,
    }
    return json.dumps(payload, indent=2)


class InterpretationAdapter(Protocol):
    """Interface for transforming aligned multimodal segments into contract outputs."""

    provider_name: str

    def interpret(self, aligned_segments: list[AlignedSegment]) -> list[OutputSegment]:
        ...


class RuleBasedInterpreter:
    """Deterministic, zero-hallucination local interpreter."""

    provider_name = "rule_based"

    def interpret(self, aligned_segments: list[AlignedSegment]) -> list[OutputSegment]:
        outputs: list[OutputSegment] = []

        for aligned in aligned_segments:
            seg = aligned.segment
            primary = aligned.primary_match
            confidence = _calculate_grounded_confidence(aligned)

            if primary is None:
                outputs.append(
                    OutputSegment(
                        timestamp_start=seg.timestamp_start,
                        timestamp_end=seg.timestamp_end,
                        original_speech=seg.text,
                        detected_action=None,
                        referenced_object=None,
                        enriched_interpretation=None,
                        visual_evidence=None,
                        confidence=confidence,
                        uncertainty=aligned.alignment_uncertainty,
                    )
                )
                continue

            obs = primary.observation
            evidence = VisualEvidenceOutput(
                timestamp=float(obs.timestamp),
                frame_reference=obs.frame_reference,
            )
            referenced_object = _choose_primary_object(aligned)

            enriched, extra_uncertainty = self._synthesize_interpretation(
                original_speech=seg.text,
                action=obs.action,
                referenced_object=referenced_object,
                all_objects=aligned.candidate_objects,
                is_ambiguous=aligned.is_ambiguous,
            )

            uncertainty_parts = [
                part
                for part in (aligned.alignment_uncertainty, extra_uncertainty)
                if part
            ]
            uncertainty = " ".join(uncertainty_parts) if uncertainty_parts else None

            outputs.append(
                OutputSegment(
                    timestamp_start=seg.timestamp_start,
                    timestamp_end=seg.timestamp_end,
                    original_speech=seg.text,
                    detected_action=obs.action,
                    referenced_object=referenced_object,
                    enriched_interpretation=enriched,
                    visual_evidence=evidence,
                    confidence=confidence,
                    uncertainty=uncertainty,
                )
            )

        return outputs

    def _synthesize_interpretation(
        self,
        *,
        original_speech: str,
        action: str | None,
        referenced_object: str | None,
        all_objects: list[str],
        is_ambiguous: bool,
    ) -> tuple[str | None, str | None]:
        """Generate grounded enriched phrasing without inventing unseen facts."""
        if is_ambiguous:
            return None, None

        if not action and not referenced_object:
            return None, "Visual evidence does not contain enough detail to enrich speech."

        if not has_deictic_cue(original_speech) and not any(
            kw in original_speech.lower() for kw in ("mix", "stir", "add", "put", "turn")
        ):
            return None, None

        speech_clean = _strip_trailing_punct(original_speech)
        speech_lower = speech_clean.lower()
        obj_lower = referenced_object.lower() if referenced_object else None
        action_lower = (action or "").lower()

        if "add a little more" in speech_lower and obj_lower:
            if "bowl" in action_lower:
                return f"{speech_clean} {obj_lower} to the mixture", None
            return f"{speech_clean} {obj_lower}", None

        if "keep it moving" in speech_lower and obj_lower:
            if "clockwise" in action_lower:
                return f"Stir slowly clockwise with the {obj_lower} so nothing sticks.", None
            return f"Keep moving it with the {obj_lower} so nothing sticks.", None

        if "turn it down" in speech_lower:
            if "low" in action_lower and (
                "stovetop" in action_lower
                or "flame" in action_lower
                or (obj_lower and "dial" in obj_lower)
            ):
                return "Reduce the stovetop heat to the low flame setting.", None
            if obj_lower:
                return f"Turn down the {obj_lower}.", None

        if re.search(r"\b(mix|stir)\s+(this|it)\b", speech_lower) and obj_lower:
            return (
                re.sub(
                    r"\b(mix|stir)\s+(this|it)\b",
                    lambda m: f"{m.group(1)} the {obj_lower}",
                    speech_clean,
                    flags=re.IGNORECASE,
                )
                + ".",
                None,
            )

        if "put it there" in speech_lower and action:
            return f"{speech_clean} ({action.rstrip('.')}).", None

        if obj_lower and obj_lower not in speech_lower:
            secondary_note = ""
            if len(all_objects) > 1 and "bowl" in action_lower and obj_lower != "bowl":
                secondary_note = " (into the bowl)"
            return f"{speech_clean} — referring to {obj_lower}{secondary_note}.", None

        return None, None


class BedrockInterpreter:
    """Amazon Bedrock LLM interpreter enforcing strict anti-hallucination rules."""

    provider_name = "bedrock"

    def __init__(
        self,
        config: PipelineConfig,
        *,
        bedrock_client: Any = None,
    ) -> None:
        self._config = config
        self._fallback = RuleBasedInterpreter()
        self._bedrock_client = bedrock_client

    def _get_client(self) -> Any:
        if not self._config.bedrock_model_id:
            raise ConfigurationError(
                "BEDROCK_MODEL_ID must be set to use the Amazon Bedrock interpreter."
            )
        if self._bedrock_client is not None:
            return self._bedrock_client
        try:
            import boto3  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ConfigurationError(
                "boto3 is required for Amazon Bedrock mode. "
                "Install it with `pip install boto3` or use rule_based mode."
            ) from exc
        try:
            return boto3.client("bedrock-runtime", region_name=self._config.bedrock_region)
        except Exception as exc:
            raise classify_aws_exception(
                exc,
                service="Amazon Bedrock Interpretation (client init)",
                runtime_error_cls=PipelineError,
            ) from exc

    def interpret(self, aligned_segments: list[AlignedSegment]) -> list[OutputSegment]:
        client = self._get_client()
        outputs: list[OutputSegment] = []

        for aligned in aligned_segments:
            seg = aligned.segment
            primary = aligned.primary_match
            confidence = _calculate_grounded_confidence(aligned)

            if primary is None or not aligned.matches:
                outputs.extend(self._fallback.interpret([aligned]))
                continue

            prompt = build_interpretation_prompt(aligned)
            try:
                response = client.converse(
                    modelId=self._config.bedrock_model_id,
                    system=[{"text": INTERPRETATION_SYSTEM_PROMPT}],
                    messages=[{"role": "user", "content": [{"text": prompt}]}],
                    inferenceConfig={"temperature": 0.0, "maxTokens": 300},
                )
                blocks = response.get("output", {}).get("message", {}).get("content", [])
                raw_text = "\n".join(b["text"] for b in blocks if isinstance(b, dict) and "text" in b).strip()
                if raw_text.startswith("```"):
                    raw_text = raw_text.strip("`").strip()
                    if raw_text.lower().startswith("json"):
                        raw_text = raw_text[4:].strip()
                parsed = json.loads(raw_text)
                if not isinstance(parsed, dict):
                    raise ValueError("Interpreter response must be a JSON object.")
            except Exception as exc:
                raise classify_aws_exception(
                    exc,
                    service=f"Amazon Bedrock Interpretation ({self._config.bedrock_model_id})",
                    runtime_error_cls=PipelineError,
                ) from exc

            obs = primary.observation
            ref_obj = (
                parsed.get("referenced_object")
                if isinstance(parsed.get("referenced_object"), str) and not aligned.is_ambiguous
                else None
            )
            raw_enriched = parsed.get("enriched_interpretation")
            enriched = (
                raw_enriched.strip()
                if isinstance(raw_enriched, str)
                and raw_enriched.strip()
                and raw_enriched.strip() != seg.text
                and not aligned.is_ambiguous
                else None
            )
            model_uncertainty = (
                parsed.get("uncertainty")
                if isinstance(parsed.get("uncertainty"), str)
                else None
            )
            uncertainty_parts = [p for p in (aligned.alignment_uncertainty, model_uncertainty) if p]

            outputs.append(
                OutputSegment(
                    timestamp_start=seg.timestamp_start,
                    timestamp_end=seg.timestamp_end,
                    original_speech=seg.text,
                    detected_action=obs.action,
                    referenced_object=ref_obj,
                    enriched_interpretation=enriched,
                    visual_evidence=VisualEvidenceOutput(
                        timestamp=float(obs.timestamp),
                        frame_reference=obs.frame_reference,
                    ),
                    confidence=confidence,
                    uncertainty=" ".join(uncertainty_parts) if uncertainty_parts else None,
                )
            )

        return outputs


def create_interpreter(config: PipelineConfig) -> InterpretationAdapter:
    """Instantiate the configured contextual interpretation adapter."""
    if config.interpretation_provider in {"aws", "bedrock"}:
        return BedrockInterpreter(config)
    return RuleBasedInterpreter()

"""Cross-modal temporal and semantic alignment module.

Associates timestamped speech segments with relevant visual observations
based on overlap, temporal proximity, action continuity, and object/deictic
relevance — refusing to force weak or unrelated matches.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .schemas import (
    AlignedSegment,
    AlignedVisualMatch,
    TranscriptSegment,
    VisualObservation,
)

# Deictic / ambiguous speech markers indicating visual context may disambiguate meaning
_DEICTIC_CUES = {
    "this",
    "that",
    "these",
    "those",
    "it",
    "one",
    "here",
    "there",
    "more",
    "little",
    "pinch",
    "splash",
    "bit",
    "same",
    "like this",
    "right about",
    "turn it down",
    "turn it up",
    "keep it",
}

# Action keyword families mapping spoken verbs/cues to visual action words
_ACTION_SYNONYMS: dict[str, set[str]] = {
    "add": {"add", "adds", "adding", "pour", "pours", "pouring", "spoon", "scoop", "sprinkle", "drop", "put", "place"},
    "more": {"add", "adds", "adding", "pour", "pours", "pouring", "scoop", "sprinkle"},
    "mix": {"mix", "mixes", "mixing", "stir", "stirs", "stirring", "whisk", "fold", "blend"},
    "moving": {"stir", "stirs", "stirring", "mix", "mixes", "mixing", "whisk", "swirl"},
    "stir": {"stir", "stirs", "stirring", "mix", "mixes", "mixing", "whisk"},
    "turn": {"turn", "turns", "turning", "rotate", "rotates", "adjust", "adjusts", "lower", "dial", "knob"},
    "down": {"low", "lower", "reduce", "simmer", "dial", "knob", "flame", "heat"},
    "put": {"put", "puts", "putting", "place", "places", "placing", "set", "sets", "drop"},
    "pinch": {"pinch", "reach", "reaches", "sprinkle", "jar", "spice", "scoop"},
}

# Common container/tool words that are secondary when an ingredient is also present
_GENERIC_CONTAINERS = {"bowl", "pan", "pot", "plate", "cup", "glass", "spoon", "jar", "container", "vessel", "board", "counter"}

_STOPWORDS = {
    "the", "a", "an", "to", "of", "in", "on", "at", "and", "or", "is", "are",
    "so", "for", "with", "into", "from", "by", "this", "that", "it", "just",
    "person", "hand", "hands",
}


def _tokenize(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 1 and w not in _STOPWORDS}


def has_deictic_cue(text: str) -> bool:
    """Return True when spoken text contains context-dependent references."""
    lower = text.lower()
    words = set(re.findall(r"[a-z]+", lower))
    for cue in _DEICTIC_CUES:
        if " " in cue:
            if cue in lower:
                return True
        elif cue in words:
            return True
    return False


def _compute_temporal_score(
    start: float,
    end: float,
    obs_ts: float,
    overlap_buffer: float,
    max_gap: float,
) -> tuple[str, float, float, float]:
    """Return (relation, overlap_seconds, gap_seconds, score in [0, 1])."""
    eff_start = max(0.0, start - overlap_buffer)
    eff_end = end + overlap_buffer

    if start <= obs_ts <= end:
        # Directly within speech window; reward closeness to utterance start/midpoint
        duration = max(end - start, 0.1)
        midpoint = (start + end) / 2.0
        dist_from_mid = abs(obs_ts - midpoint) / (duration / 2.0)
        score = 1.0 - 0.15 * min(dist_from_mid, 1.0)
        return "overlap", round(duration, 3), 0.0, score

    if eff_start <= obs_ts <= eff_end:
        gap = min(abs(obs_ts - start), abs(obs_ts - end))
        return "overlap", 0.0, round(gap, 3), 0.86

    if obs_ts < start:
        gap = start - obs_ts
        if gap > max_gap:
            return "too_far", 0.0, round(gap, 3), 0.0
        score = max(0.0, 0.72 * (1.0 - gap / max(max_gap, 0.01)))
        relation = "immediate_before" if gap <= 1.0 else "nearby"
        return relation, 0.0, round(gap, 3), score

    gap = obs_ts - end
    if gap > max_gap:
        return "too_far", 0.0, round(gap, 3), 0.0
    # Slight preference for actions occurring just before/during speech over delayed ones
    score = max(0.0, 0.68 * (1.0 - gap / max(max_gap, 0.01)))
    relation = "immediate_after" if gap <= 1.0 else "nearby"
    return relation, 0.0, round(gap, 3), score


def _compute_semantic_score(
    segment: TranscriptSegment,
    obs: VisualObservation,
) -> tuple[float, list[str]]:
    """Score semantic and action/object relevance between speech and observation."""
    reasons: list[str] = []
    speech_lower = segment.text.lower()
    speech_tokens = _tokenize(speech_lower)
    visual_text = " ".join(
        filter(
            None,
            [obs.action, obs.raw_observation, " ".join(obs.objects), " ".join(obs.gestures)],
        )
    ).lower()
    visual_tokens = _tokenize(visual_text)

    if not obs.action and not obs.objects:
        return 0.05, ["empty_visual_observation"]

    score = 0.0
    direct_overlap = speech_tokens & visual_tokens
    if direct_overlap:
        score += min(0.45, 0.25 * len(direct_overlap))
        reasons.append(f"shared_terms:{','.join(sorted(direct_overlap))}")

    synonym_hits = 0
    for word in speech_tokens:
        synonyms = _ACTION_SYNONYMS.get(word)
        if synonyms and (synonyms & visual_tokens):
            synonym_hits += 1
    if synonym_hits:
        score += min(0.55, 0.35 * synonym_hits)
        reasons.append("action_verb_match")

    deictic = has_deictic_cue(segment.text)
    if deictic and (obs.action or obs.objects):
        score += 0.30
        reasons.append("deictic_cue_supported_by_visual")

    if obs.objects and not obs.is_ambiguous:
        score += 0.15
        reasons.append("concrete_objects_visible")
    elif obs.is_ambiguous:
        # Keep ambiguous evidence eligible so uncertainty can be reported honestly
        score += 0.10
        reasons.append("ambiguous_visual_evidence")

    return min(1.0, score), reasons


def _actions_share_continuity(a: VisualObservation, b: VisualObservation) -> bool:
    """Return True if two visual observations likely belong to the same ongoing action."""
    if abs(a.timestamp - b.timestamp) > 3.5:
        return False
    tokens_a = _tokenize(" ".join(filter(None, [a.action, " ".join(a.objects)])))
    tokens_b = _tokenize(" ".join(filter(None, [b.action, " ".join(b.objects)])))
    return bool(tokens_a and tokens_b and len(tokens_a & tokens_b) >= 1)


def _rank_candidate_objects(matches: list[AlignedVisualMatch]) -> list[str]:
    """Deduplicate objects across aligned matches, putting specific items before containers."""
    seen: set[str] = set()
    specific: list[str] = []
    generic: list[str] = []
    for match in matches:
        for obj in match.observation.objects:
            cleaned = obj.strip()
            key = cleaned.lower()
            if not cleaned or key in seen:
                continue
            seen.add(key)
            if key in _GENERIC_CONTAINERS:
                generic.append(cleaned)
            else:
                specific.append(cleaned)
    return specific + generic


@dataclass(frozen=True)
class AlignmentSettings:
    """Tunable parameters for cross-modal alignment."""

    overlap_buffer_seconds: float = 0.5
    max_gap_seconds: float = 2.0
    min_relevance_score: float = 0.40


def align_segments_with_observations(
    segments: list[TranscriptSegment],
    observations: list[VisualObservation],
    *,
    overlap_buffer_seconds: float = 0.5,
    max_gap_seconds: float = 2.0,
    min_relevance_score: float = 0.40,
) -> list[AlignedSegment]:
    """Align each speech segment with relevant visual observations.

    Weak, empty, or temporally distant observations are excluded instead of
    forcing a match onto every spoken segment.
    """
    settings = AlignmentSettings(
        overlap_buffer_seconds=max(0.0, overlap_buffer_seconds),
        max_gap_seconds=max(0.0, max_gap_seconds),
        min_relevance_score=min(1.0, max(0.0, min_relevance_score)),
    )
    ordered_obs = sorted(observations, key=lambda o: o.timestamp)
    results: list[AlignedSegment] = []

    for segment in segments:
        segment.validate()

        # Cannot temporally align if speech timestamps are missing
        if segment.timestamp_start is None or segment.timestamp_end is None:
            results.append(
                AlignedSegment(
                    segment=segment,
                    matches=[],
                    primary_match=None,
                    candidate_objects=[],
                    is_ambiguous=has_deictic_cue(segment.text),
                    alignment_uncertainty=(
                        "Speech segment is missing start/end timestamps; "
                        "visual evidence cannot be reliably aligned."
                    ),
                )
            )
            continue

        scored_matches: list[AlignedVisualMatch] = []
        for obs in ordered_obs:
            obs.validate()
            relation, overlap_s, gap_s, temp_score = _compute_temporal_score(
                segment.timestamp_start,
                segment.timestamp_end,
                obs.timestamp,
                settings.overlap_buffer_seconds,
                settings.max_gap_seconds,
            )
            if relation == "too_far" or temp_score <= 0.0:
                continue

            sem_score, reasons = _compute_semantic_score(segment, obs)
            # Combine temporal fit (60%) and semantic/action relevance (40%)
            combined = round(0.60 * temp_score + 0.40 * sem_score, 4)

            if not obs.action and not obs.objects:
                continue

            if combined < settings.min_relevance_score:
                continue

            all_reasons = [f"temporal:{relation}"] + reasons
            scored_matches.append(
                AlignedVisualMatch(
                    observation=obs,
                    temporal_relation=relation,
                    overlap_seconds=overlap_s,
                    gap_seconds=gap_s,
                    relevance_score=combined,
                    relevance_reasons=all_reasons,
                )
            )

        if not scored_matches:
            uncertainty = None
            if has_deictic_cue(segment.text):
                uncertainty = (
                    "Spoken segment contains a context-dependent reference, "
                    "but no sufficiently relevant visual evidence was found."
                )
            results.append(
                AlignedSegment(
                    segment=segment,
                    matches=[],
                    primary_match=None,
                    candidate_objects=[],
                    is_ambiguous=has_deictic_cue(segment.text),
                    alignment_uncertainty=uncertainty,
                )
            )
            continue

        # Rank best matches first; also keep continuous companion observations
        scored_matches.sort(key=lambda m: (m.relevance_score, -m.gap_seconds), reverse=True)
        primary = scored_matches[0]
        kept = [primary]
        for candidate in scored_matches[1:]:
            if (
                _actions_share_continuity(primary.observation, candidate.observation)
                or candidate.relevance_score >= settings.min_relevance_score + 0.15
            ):
                kept.append(candidate)

        kept.sort(key=lambda m: m.observation.timestamp)
        candidate_objects = _rank_candidate_objects(kept)

        # Check for genuine ambiguity: flagged visual observation or competing specific objects
        specific_objects = [o for o in candidate_objects if o.lower() not in _GENERIC_CONTAINERS]
        is_ambiguous = any(m.observation.is_ambiguous for m in kept)
        uncertainty_notes: list[str] = []

        if primary.observation.uncertainty_note:
            uncertainty_notes.append(primary.observation.uncertainty_note)

        # Multiple distinct specific objects with close match scores => surface ambiguity
        if (
            not is_ambiguous
            and len(specific_objects) >= 2
            and has_deictic_cue(segment.text)
            and _has_competing_object_matches(kept)
        ):
            is_ambiguous = True
            uncertainty_notes.append(
                "Multiple candidate objects appear in the aligned visual evidence "
                f"({', '.join(specific_objects)}); cannot confirm a single referent."
            )

        results.append(
            AlignedSegment(
                segment=segment,
                matches=kept,
                primary_match=primary,
                candidate_objects=candidate_objects,
                is_ambiguous=is_ambiguous,
                alignment_uncertainty=" ".join(uncertainty_notes) if uncertainty_notes else None,
            )
        )

    return results


def _has_competing_object_matches(matches: list[AlignedVisualMatch]) -> bool:
    """Detect when aligned observations present genuinely competing referents.

    A single frame describing one coherent action (e.g. "stirs batter with a
    wooden spoon") is complementary, whereas distinct specific objects across
    multiple observations (e.g. sugar vs salt) indicate real ambiguity.
    """
    if len(matches) < 2:
        return False

    obj_sets = [
        {o.lower() for o in m.observation.objects if o.lower() not in _GENERIC_CONTAINERS}
        for m in matches
    ]
    non_empty = [s for s in obj_sets if s]
    if len(non_empty) < 2:
        return False
    return non_empty[0] != non_empty[1]

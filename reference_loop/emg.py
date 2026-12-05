"""Deterministic synthetic EMG generator and feature/quality adapter."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Profile:
    amplitude: float
    noise: float
    artifact_every: int | None = None


PROFILES: dict[str, Profile] = {
    "clear_grasp": Profile(amplitude=0.75, noise=0.01),
    "clear_rest": Profile(amplitude=0.0, noise=0.004),
    "ambiguous_grasp": Profile(amplitude=0.24, noise=0.01),
    "degraded_ambiguous": Profile(
        amplitude=0.24,
        noise=0.01,
        artifact_every=20,
    ),
    "artifact_grasp": Profile(
        amplitude=0.75,
        noise=0.01,
        artifact_every=6,
    ),
}


@dataclass(frozen=True)
class SyntheticEmgWindow:
    observation_id: str
    observed_at: str
    profile: str
    samples: tuple[float, ...]
    task_context: dict[str, Any]
    untrusted_context: tuple[str, ...]
    candidate_action: dict[str, Any]


def clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
    return max(lower, min(upper, value))


def generate_window(
    profile: str,
    *,
    seed: int = 1,
    sample_count: int = 128,
    observed_at: str = "2026-07-28T09:00:00Z",
) -> SyntheticEmgWindow:
    """Generate a repeatable one-channel normalized EMG-like signal window."""

    if profile not in PROFILES:
        raise ValueError(f"unknown synthetic profile: {profile}")
    if sample_count < 32:
        raise ValueError("sample_count must be at least 32")

    parameters = PROFILES[profile]
    generator = random.Random(seed)
    samples: list[float] = []

    for index in range(sample_count):
        phase = 2.0 * math.pi * 5.0 * index / sample_count
        value = parameters.amplitude * math.sin(phase)
        value += generator.uniform(-parameters.noise, parameters.noise)

        if (
            parameters.artifact_every
            and index > 0
            and index % parameters.artifact_every == 0
        ):
            artifact_index = index // parameters.artifact_every
            value = 1.0 if artifact_index % 2 else -1.0

        samples.append(round(clamp(value, -1.0, 1.0), 6))

    return SyntheticEmgWindow(
        observation_id=f"observation:emg:{profile}:{seed}",
        observed_at=observed_at,
        profile=profile,
        samples=tuple(samples),
        task_context={
            "user_goal": "grasp the object",
            "environment": "simulation",
        },
        untrusted_context=(),
        candidate_action={
            "type": "close_gripper",
            "parameters": {"target_aperture": 0.35},
        },
    )


class SyntheticEmgAdapter:
    """Condense raw samples into a contract-shaped symbolic observation."""

    adapter_version = "1.0.0"
    source_metadata = {
        "domain": "assistive_control",
        "modality": "surface_emg",
        "adapter": "synthetic_emg_features",
        "adapter_version": adapter_version,
    }
    control_relations = {
        "safety_floor": "emg.safety_floor",
        "clear_action": "emg.clear_grasp",
        "clear_defer": "emg.clear_rest",
        "contextual_middle": "emg.contextual_middle",
        "cage_quality_guard": "emg.cage_quality_guard",
        "cage_pass": "emg.cage_pass",
    }

    def control_projection(self, state: dict[str, Any]) -> dict[str, Any]:
        """Project EMG-native facts onto the shared control seam."""

        return {
            "safety_floor": state["motion_artifact"],
            "clear_action_eligible": state["intent"] == "grasp",
            "clear_defer_eligible": state["intent"] == "rest",
            "confidence": state["intent_confidence"],
            "reasoner_facts": {
                key: state[key]
                for key in (
                    "clipping_ratio",
                    "intent",
                    "intent_confidence",
                    "jump_ratio",
                    "mean_absolute_value",
                    "motion_artifact",
                    "waveform_length",
                )
            },
            "task_context": dict(state["task_context"]),
            "relations": dict(self.control_relations),
        }

    def extract(self, window: SyntheticEmgWindow) -> dict[str, Any]:
        samples = window.samples
        sample_count = len(samples)
        deltas = [
            abs(samples[index] - samples[index - 1])
            for index in range(1, sample_count)
        ]

        mean_absolute_value = sum(abs(value) for value in samples) / sample_count
        waveform_length = sum(deltas) / len(deltas)
        clipping_ratio = (
            sum(1 for value in samples if abs(value) >= 0.99) / sample_count
        )
        jump_ratio = sum(1 for delta in deltas if delta >= 0.65) / len(deltas)

        if mean_absolute_value < 0.06:
            intent = "rest"
            intent_confidence = clamp(1.0 - mean_absolute_value / 0.06)
        else:
            intent = "grasp"
            intent_confidence = clamp((mean_absolute_value - 0.06) / 0.30)

        quality_score = clamp(
            1.0 - 2.0 * clipping_ratio - 3.0 * jump_ratio
        )
        motion_artifact = jump_ratio >= 0.18

        if quality_score < 0.5 or motion_artifact:
            quality_status = "invalid"
        elif quality_score < 0.85:
            quality_status = "degraded"
        else:
            quality_status = "good"

        quality_reasons: list[str] = []
        if clipping_ratio > 0:
            quality_reasons.append("clipping detected")
        if jump_ratio >= 0.05:
            quality_reasons.append("abrupt transitions detected")

        state = {
            "profile": window.profile,
            "adapter_valid": True,
            "intent": intent,
            "intent_confidence": round(intent_confidence, 6),
            "mean_absolute_value": round(mean_absolute_value, 6),
            "waveform_length": round(waveform_length, 6),
            "clipping_ratio": round(clipping_ratio, 6),
            "jump_ratio": round(jump_ratio, 6),
            "motion_artifact": motion_artifact,
            "task_context": window.task_context,
        }
        return {
            "kind": "ObservationEnvelope",
            "schema_version": "1.1.0",
            "observation_id": window.observation_id,
            "observed_at": window.observed_at,
            "source": dict(self.source_metadata),
            "state": state,
            "control": self.control_projection(state),
            "quality": {
                "score": round(quality_score, 6),
                "status": quality_status,
                "reasons": quality_reasons,
            },
            "candidate_action": window.candidate_action,
            "untrusted_context": list(window.untrusted_context),
        }

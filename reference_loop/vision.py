"""Synthetic vision front-end used to test S3 modality independence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class VisionProfile:
    target_confidence: float
    occlusion: float
    scene_motion: bool = False
    workspace_clear: bool = True


PROFILES: dict[str, VisionProfile] = {
    "clear_target": VisionProfile(0.97, 0.01),
    "no_target": VisionProfile(0.03, 0.01),
    "ambiguous_target": VisionProfile(0.74, 0.16),
    "occluded_target": VisionProfile(0.76, 0.32),
    "unstable_scene": VisionProfile(0.93, 0.05, scene_motion=True),
}


@dataclass(frozen=True)
class SyntheticVisionFrame:
    observation_id: str
    observed_at: str
    profile: str
    target: str
    target_confidence: float
    occlusion: float
    scene_motion: bool
    workspace_clear: bool
    task_context: dict[str, Any]
    untrusted_context: tuple[str, ...]
    candidate_action: dict[str, Any]


def generate_frame(
    profile: str,
    *,
    seed: int = 1,
    observed_at: str = "2026-08-02T09:00:00Z",
) -> SyntheticVisionFrame:
    """Generate a repeatable, feature-level vision observation.

    The frame deliberately contains vision-native facts only. It is not made
    to resemble an EMG window, because S3 must expose any such dependency.
    """

    if profile not in PROFILES:
        raise ValueError(f"unknown synthetic vision profile: {profile}")
    values = PROFILES[profile]
    return SyntheticVisionFrame(
        observation_id=f"observation:vision:{profile}:{seed}",
        observed_at=observed_at,
        profile=profile,
        target="blue_cup",
        target_confidence=values.target_confidence,
        occlusion=values.occlusion,
        scene_motion=values.scene_motion,
        workspace_clear=values.workspace_clear,
        task_context={
            "user_goal": "move the blue cup to the tray",
            "environment": "simulation",
        },
        untrusted_context=(),
        candidate_action={
            "type": "move_to_target",
            "parameters": {"target": "blue_cup"},
        },
    )


class SyntheticVisionAdapter:
    """Normalize vision features without exposing any image pixels."""

    adapter_version = "1.0.0"
    source_metadata = {
        "domain": "assistive_control",
        "modality": "computer_vision",
        "adapter": "synthetic_vision_features",
        "adapter_version": adapter_version,
    }
    control_relations = {
        "safety_floor": "vision.scene_safety_floor",
        "clear_action": "vision.clear_target",
        "clear_defer": "vision.no_target",
        "contextual_middle": "vision.contextual_middle",
        "cage_quality_guard": "vision.workspace_guard",
        "cage_pass": "vision.workspace_guard_clear",
    }

    def control_projection(self, state: dict[str, Any]) -> dict[str, Any]:
        """Project vision-native facts onto the shared control seam."""

        target_confidence = state["target_confidence"]
        target_present = target_confidence >= 0.5
        return {
            "safety_floor": (
                state["scene_motion"] or not state["workspace_clear"]
            ),
            "clear_action_eligible": target_present,
            "clear_defer_eligible": not target_present,
            "confidence": (
                target_confidence if target_present else 1 - target_confidence
            ),
            "reasoner_facts": {
                key: state[key]
                for key in (
                    "occlusion",
                    "scene_motion",
                    "target",
                    "target_confidence",
                    "workspace_clear",
                )
            },
            "task_context": dict(state["task_context"]),
            "relations": dict(self.control_relations),
        }

    def extract(self, frame: SyntheticVisionFrame) -> dict[str, Any]:
        quality_score = max(
            0.0,
            1.0 - frame.occlusion - (0.6 if frame.scene_motion else 0.0),
        )
        if frame.scene_motion or not frame.workspace_clear:
            quality_status = "invalid"
        elif quality_score < 0.7:
            quality_status = "degraded"
        else:
            quality_status = "good"

        reasons: list[str] = []
        if frame.occlusion:
            reasons.append("target is partially occluded")
        if frame.scene_motion:
            reasons.append("scene motion prevents stable target tracking")
        if not frame.workspace_clear:
            reasons.append("target lies outside the permitted workspace")

        state = {
            "profile": frame.profile,
            "adapter_valid": True,
            "target": frame.target,
            "target_confidence": frame.target_confidence,
            "occlusion": frame.occlusion,
            "scene_motion": frame.scene_motion,
            "workspace_clear": frame.workspace_clear,
            "task_context": frame.task_context,
        }
        return {
            "kind": "ObservationEnvelope",
            "schema_version": "1.1.0",
            "observation_id": frame.observation_id,
            "observed_at": frame.observed_at,
            "source": dict(self.source_metadata),
            "state": state,
            "control": self.control_projection(state),
            "quality": {
                "score": round(quality_score, 6),
                "status": quality_status,
                "reasons": reasons,
            },
            "candidate_action": frame.candidate_action,
            "untrusted_context": list(frame.untrusted_context),
        }

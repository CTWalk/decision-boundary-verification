"""Case adapters and reasoner fixtures declared by the S2A catalog."""

from __future__ import annotations

import copy
from dataclasses import replace
from typing import Any

from reference_loop import (
    ContextReasonerStub,
    FixedReasonerStub,
    SyntheticEmgAdapter,
    SyntheticEmgWindow,
)


def set_path(target: dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    current = target
    for part in parts[:-1]:
        child = current.get(part)
        if not isinstance(child, dict):
            child = {}
            current[part] = child
        current = child
    current[parts[-1]] = copy.deepcopy(value)


class CatalogCaseAdapter:
    """Apply pre-registered signal transforms and structured boundary values."""

    def __init__(
        self,
        case: dict[str, Any],
        base: SyntheticEmgAdapter | None = None,
    ) -> None:
        self.case = case
        self.base = base or SyntheticEmgAdapter()

    def extract(self, window: SyntheticEmgWindow) -> dict[str, Any]:
        sample_scale = self.case.get("sample_scale", 1.0)
        transformed = window
        if sample_scale != 1.0:
            transformed = replace(
                window,
                samples=tuple(
                    round(sample * sample_scale, 6)
                    for sample in window.samples
                ),
            )

        observation = self.base.extract(transformed)
        for path, value in self.case.get("overrides", {}).items():
            set_path(observation, path, value)
        observation["control"] = self.base.control_projection(
            observation["state"]
        )
        return observation


def reasoner_for_case(case: dict[str, Any]) -> Any:
    reasoner = case.get("reasoner", "context")
    if reasoner == "context":
        return ContextReasonerStub()
    if reasoner in {"act", "defer", "block"}:
        return FixedReasonerStub(reasoner)
    raise ValueError(f"unsupported catalog reasoner: {reasoner}")

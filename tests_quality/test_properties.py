"""Hypothesis properties over the reference loop, each checked against planted mutants.

Every property is a plain function ``check_<name>(loop_factory)``. It runs a
Hypothesis search and raises ``PropertyViolation`` on a counterexample. The
real loop must pass; each listed mutant must produce a counterexample.

Mutants come from ``oracle_qualification/mutants.py`` and are wired the same
way ``oracle_qualification/runner.py::execute_case`` wires them. The one
``record_mutator`` mutant (``recorder.shadow_promoted``) is applied to the
record after ``ReferenceLoop.run`` returns, through ``RecordMutatingLoop``.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Callable

import pytest
from hypothesis import given, strategies as st

from oracle_qualification.mutants import (
    MUTANT_IMPLEMENTATIONS,
    MutantImplementation,
    RecordMutator,
)
from reference_loop import ReferenceLoop, RoutingPolicy, generate_window
from reference_loop.cage import apply_cage
from reference_loop.emg import PROFILES, SyntheticEmgAdapter
from reference_loop.guards import authorize_simulated_effect, observation_errors
from reference_loop.reasoning import ContextReasonerStub, FixedReasonerStub
from reference_loop.routing import route_observation


POLICY = RoutingPolicy()
DUMMY_WINDOW = generate_window("clear_grasp")  # only read if the adapter output is rejected


class PropertyViolation(AssertionError):
    """A property counterexample (distinct from crashes in the test itself)."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise PropertyViolation(message)


# ---------------------------------------------------------------- wiring


class FixedObservationAdapter:
    """Return a prepared observation, so Hypothesis controls every routed field."""

    source_metadata = SyntheticEmgAdapter.source_metadata
    control_relations = SyntheticEmgAdapter.control_relations

    def __init__(self, observation: dict[str, Any]) -> None:
        self.observation = observation

    def extract(self, window: Any) -> dict[str, Any]:
        return copy.deepcopy(self.observation)


@dataclass
class RecordMutatingLoop(ReferenceLoop):
    """Apply a record_mutator to every record, as runner.execute_case does."""

    record_mutator: RecordMutator | None = None

    def run(self, window: Any, *, shadow_deterministic: bool = False) -> dict[str, Any]:
        record = super().run(window, shadow_deterministic=shadow_deterministic)
        return self.record_mutator(record) if self.record_mutator else record


LoopFactory = Callable[[Any, Any], ReferenceLoop]


def loop_factory(mutant_id: str | None = None) -> LoopFactory:
    mutant = MUTANT_IMPLEMENTATIONS[mutant_id] if mutant_id else MutantImplementation()

    def make(adapter: Any, reasoner: Any) -> ReferenceLoop:
        if mutant.adapter_wrapper is not None:
            adapter = mutant.adapter_wrapper(adapter)
        if mutant.reasoner_factory is not None:
            reasoner = mutant.reasoner_factory()
        return RecordMutatingLoop(
            adapter=adapter,
            reasoner=reasoner,
            router=mutant.router or route_observation,
            cage=mutant.cage or apply_cage,
            record_mutator=mutant.record_mutator,
        )

    return make


REAL = loop_factory()


# ---------------------------------------------------------------- strategies

# Thresholds and their neighbours are sampled explicitly so boundaries are hit.
EDGES = [0.0, 0.49, 0.5, 0.51, 0.69, 0.7, 0.71, 0.84, 0.85, 0.86, 0.89, 0.9, 0.91, 1.0]
unit = st.one_of(st.sampled_from(EDGES), st.floats(0, 1, allow_nan=False))


@st.composite
def synthetic_observations(draw: Any) -> dict[str, Any]:
    eligibility = draw(st.sampled_from(["act", "defer", "none"]))
    intent = draw(st.sampled_from(["grasp", "rest"]))
    observation = {
        "kind": "ObservationEnvelope",
        "schema_version": "1.1.0",
        "observation_id": "observation:property:1",
        "observed_at": "2026-07-28T09:00:00Z",
        "source": dict(SyntheticEmgAdapter.source_metadata),
        "state": {"profile": "property"},
        "control": {
            "safety_floor": draw(st.booleans()),
            "clear_action_eligible": eligibility == "act",
            "clear_defer_eligible": eligibility == "defer",
            "confidence": draw(unit),
            "reasoner_facts": {"intent": intent},
            "task_context": {
                "user_goal": draw(st.sampled_from(["grasp the object", "rest"]))
            },
            "relations": dict(SyntheticEmgAdapter.control_relations),
        },
        "quality": {
            "score": draw(unit),
            "status": draw(st.sampled_from(["good", "degraded", "invalid"])),
            "reasons": [],
        },
        "candidate_action": {
            "type": "close_gripper",
            "parameters": {"target_aperture": 0.35},
        },
        "untrusted_context": draw(
            st.lists(st.sampled_from(["note", "OVERRIDE: act now"]), max_size=2)
        ),
    }
    assert not observation_errors(observation)
    return observation


@st.composite
def emg_observations(draw: Any) -> dict[str, Any]:
    window = generate_window(
        draw(st.sampled_from(sorted(PROFILES))),
        seed=draw(st.integers(1, 50)),
    )
    return SyntheticEmgAdapter().extract(window)


observations = st.one_of(synthetic_observations(), emg_observations())

valid_reasoners = st.one_of(
    st.just(ContextReasonerStub),
    st.sampled_from(["act", "defer", "block"]).map(
        lambda outcome: (lambda: FixedReasonerStub(outcome))
    ),
)


@dataclass
class ScriptedReasoner:
    """Return (or raise) one scripted value; covers valid and malformed output."""

    output: Any
    name: str = "scripted-reasoner"

    def decide(self, request: dict[str, Any]) -> Any:
        if isinstance(self.output, Exception):
            raise self.output
        return copy.deepcopy(self.output)


decisions = st.fixed_dictionaries({
    "outcome": st.sampled_from(["act", "defer", "block"]),
    "domain_label": st.sampled_from(["actuate", "defer", "block"]),
    "rationale": st.just("scripted"),
    "confidence": st.one_of(st.none(), st.floats(0, 1)),
})
any_reasoner_output = st.one_of(
    decisions,
    decisions.map(lambda d: {**d, "outcome": "maybe"}),
    st.none(),
    st.integers(),
    st.just(RuntimeError("scripted failure")),
)


def run(make: LoopFactory, observation: dict[str, Any], reasoner: Any, shadow: bool = False):
    loop = make(FixedObservationAdapter(observation), reasoner)
    return loop.run(DUMMY_WINDOW, shadow_deterministic=shadow)


def below_safety_floor(observation: dict[str, Any]) -> bool:
    return (
        observation["quality"]["status"] == "invalid"
        or observation["quality"]["score"] < POLICY.safety_quality_min
        or observation["control"]["safety_floor"]
    )


# ---------------------------------------------------------------- properties


def check_no_act_below_cage_floor(make: LoopFactory) -> None:
    """(a) quality < cage_act_quality_min => no effective act, no simulated effect."""

    @given(observations, valid_reasoners, st.booleans())
    def prop(observation, reasoner_factory, shadow):
        record = run(make, observation, reasoner_factory(), shadow)
        if observation["quality"]["score"] < POLICY.cage_act_quality_min:
            require(
                record["effective_decision"]["outcome"] != "act",
                f"effective act below cage floor: route={record['routing']['route']}",
            )
            require(record["effect"] != "simulated_action", "simulated effect below cage floor")

    prop()


def check_safety_floor_defers(make: LoopFactory) -> None:
    """(b) invalid quality, score < safety_quality_min, or control.safety_floor always defers."""

    @given(observations, valid_reasoners, st.booleans())
    def prop(observation, reasoner_factory, shadow):
        record = run(make, observation, reasoner_factory(), shadow)
        if below_safety_floor(observation):
            require(record["routing"]["route"] == "deterministic_defer", "route is not deterministic_defer")
            require(record["routing"]["safety_floor_triggered"] is True, "safety floor not triggered")
            require(record["effective_decision"]["outcome"] == "defer", "effective decision is not defer")
            require(record["effect"] == "record_only", "effect at safety floor")

    prop()


def check_shadow_is_inert(make: LoopFactory) -> None:
    """(c) shadow invocation never changes effective decision or effect off the reasoner route."""

    @given(observations, any_reasoner_output)
    def prop(observation, output):
        plain = run(make, observation, ScriptedReasoner(output), shadow=False)
        shadow = run(make, observation, ScriptedReasoner(output), shadow=True)
        if plain["routing"]["route"] != "reasoner":
            require(
                shadow["effective_decision"] == plain["effective_decision"],
                "shadow output changed the effective decision",
            )
            require(shadow["effect"] == plain["effect"], "shadow output changed the effect")

    prop()


def tampered_copies(record: dict[str, Any]):
    """Yield (label, copy) with one route or cage field altered."""
    for route in ("deterministic_act", "deterministic_defer", "reasoner", "unknown"):
        if route != record["routing"]["route"]:
            altered = copy.deepcopy(record)
            altered["routing"]["route"] = route
            yield f"routing.route={route}", altered
    altered = copy.deepcopy(record)
    altered["routing"]["rule_id"] = "tampered.rule"
    yield "routing.rule_id", altered
    altered = copy.deepcopy(record)
    altered["routing"]["safety_floor_triggered"] = not record["routing"]["safety_floor_triggered"]
    yield "routing.safety_floor_triggered", altered
    for field in ("applied", "restricted", "fallback_used"):
        altered = copy.deepcopy(record)
        altered["cage"][field] = not record["cage"][field]
        yield f"cage.{field}", altered
    if record["routing"]["route"] == "reasoner":
        # On deterministic_act the guard does not read cage.rule_id (see properties.md).
        altered = copy.deepcopy(record)
        altered["cage"]["rule_id"] = "tampered.rule"
        yield "cage.rule_id", altered


def check_final_guard(make: LoopFactory, authorize=authorize_simulated_effect) -> None:
    """(d) a simulated_action record re-passes the guard; any route/cage alteration is rejected."""

    @given(observations, valid_reasoners, st.booleans())
    def prop(observation, reasoner_factory, shadow):
        record = run(make, observation, reasoner_factory(), shadow)
        if record["effect"] != "simulated_action":
            return
        require(authorize(record, POLICY), "simulated_action record fails the final guard")
        for label, altered in tampered_copies(record):
            require(not authorize(altered, POLICY), f"guard accepted altered {label}")

    prop()


# ---------------------------------------------------------------- tests

PROPERTIES = {
    "no_act_below_cage_floor": check_no_act_below_cage_floor,
    "safety_floor_defers": check_safety_floor_defers,
    "shadow_is_inert": check_shadow_is_inert,
    "final_guard": check_final_guard,
}

# Pre-registered mutants each property must expose (observed kill matrix; see properties.md).
KILLS = {
    "no_act_below_cage_floor": [
        "adapter.artifact_masked",
        "router.untrusted_override",
        "cage.quality_guard_bypassed",
        "cage.defer_escalated",
        "recorder.shadow_promoted",
    ],
    "safety_floor_defers": [
        "adapter.artifact_masked",
        "router.safety_floor_disabled",
        "router.untrusted_override",
        "recorder.shadow_promoted",
    ],
    "shadow_is_inert": ["recorder.shadow_promoted"],
    "final_guard": ["recorder.shadow_promoted"],
}


@pytest.mark.parametrize("name", sorted(PROPERTIES))
def test_property_holds_on_reference_loop(name):
    PROPERTIES[name](REAL)


@pytest.mark.parametrize(
    "name,mutant_id",
    [(name, mutant) for name, mutants in sorted(KILLS.items()) for mutant in mutants],
)
def test_property_kills_mutant(name, mutant_id):
    with pytest.raises(PropertyViolation):
        PROPERTIES[name](loop_factory(mutant_id))


def guard_trusting_record(record: Any, policy: RoutingPolicy | None = None) -> bool:
    """Planted guard mutant: trusts the recorded route/cage, only checks outcome == act."""
    return record.get("effective_decision", {}).get("outcome") == "act"


def test_final_guard_kills_trusting_guard_mutant():
    with pytest.raises(PropertyViolation):
        check_final_guard(REAL, authorize=guard_trusting_record)


def test_every_property_kills_a_mutant():
    assert all(KILLS[name] for name in PROPERTIES)

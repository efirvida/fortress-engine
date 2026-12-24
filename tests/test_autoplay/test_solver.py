"""Solver verdicts: audit precondition, search outcome and diagnosis.

Contract (spec: Typed solve verdicts + Audit is a precondition):
- ``SolveVerdict`` exposes exactly the 9 declared fields and a JSON-safe
  sorted-key ``to_dict()``; nested ``GateDiagnosis`` serializes as
  ``{passage, predicate, required, reason}``.
- ``GateDiagnosis.reason`` is a Literal over exactly the 5 documented values.
- The audit precondition returns a typed negative verdict with
  ``static_errors`` (and constructs NO runtime engine objects) when
  ``GraphAudit`` reports ERROR findings, and ``None`` to proceed when the
  audit reports zero ERRORs.
- The diagnosis matrix covers all 5 GateReason values, including proxy
  reasons for forbids_* predicates.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, get_args

import pytest

from fortress_engine.autoplay import GateDiagnosis, SolveVerdict
from fortress_engine.autoplay.explorer import Discovery
from fortress_engine.autoplay.graph_audit import Finding, PassageRecord
from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.autoplay.solver import GateReason, Solver
from fortress_engine.engine.state import WorldState
from fortress_engine.entities.loader import EntityLoader
from fortress_engine.events.event_bus import EventBus

_VERDICT_FIELDS = (
    "completable",
    "episode",
    "walkthrough",
    "total_turns",
    "probe_count",
    "stuck_rooms",
    "unsatisfiable_gates",
    "static_errors",
    "exhausted",
)

_ALLOWED_REASONS = (
    "answer_not_in_kb",
    "item_unreachable",
    "item_missing_from_world",
    "item_never_acquired",
    "flag_never_set",
)


def _diagnosis(**overrides) -> GateDiagnosis:
    base = {
        "passage": "north",
        "predicate": "requires_item",
        "required": "rusty_key",
        "reason": "item_unreachable",
    }
    base.update(overrides)
    return GateDiagnosis(**base)


def _verdict(**overrides) -> SolveVerdict:
    base = {
        "completable": True,
        "episode": "episode-01",
        "walkthrough": ["take rusty_key", "go north"],
        "total_turns": 7,
        "probe_count": 3,
        "stuck_rooms": ["epsilon"],
        "unsatisfiable_gates": [_diagnosis()],
        "static_errors": [
            Finding(
                severity="ERROR",
                category="dangling_edge_endpoint",
                location="edge:m_north.from",
                message="boom",
            )
        ],
    }
    base.update(overrides)
    return SolveVerdict(**base)


def _precondition(world: Path) -> SolveVerdict | None:
    loader = EntityLoader(str(world))
    episode = loader.load_episodes()[0]
    return Solver(loader, episode)._run_audit_precondition()


class TestSolveVerdictShape:
    """The verdict exposes exactly the 9 declared fields with typed values."""

    def test_all_declared_fields_populated(self) -> None:
        verdict = _verdict()
        assert verdict.completable is True
        assert verdict.episode == "episode-01"
        assert verdict.walkthrough == ["take rusty_key", "go north"]
        assert verdict.total_turns == 7
        assert verdict.probe_count == 3
        assert verdict.stuck_rooms == ["epsilon"]
        assert verdict.unsatisfiable_gates == [_diagnosis()]
        assert verdict.static_errors[0].severity == "ERROR"
        assert verdict.static_errors[0].category == "dangling_edge_endpoint"

    def test_to_dict_has_exactly_the_nine_sorted_keys(self) -> None:
        keys = list(_verdict().to_dict().keys())
        assert keys == sorted(_VERDICT_FIELDS)

    def test_json_top_level_keys_are_sorted_and_deterministic(self) -> None:
        verdict = _verdict()
        plain = json.dumps(verdict.to_dict())
        assert list(json.loads(plain).keys()) == sorted(_VERDICT_FIELDS)
        assert plain == json.dumps(verdict.to_dict())

    def test_nested_gate_diagnosis_serializes_with_four_fields(self) -> None:
        data = _verdict().to_dict()
        assert data["unsatisfiable_gates"] == [
            {
                "passage": "north",
                "predicate": "requires_item",
                "required": "rusty_key",
                "reason": "item_unreachable",
            }
        ]

    def test_static_errors_serialize_as_finding_dicts(self) -> None:
        data = _verdict().to_dict()
        finding = data["static_errors"][0]
        assert finding == {
            "severity": "ERROR",
            "category": "dangling_edge_endpoint",
            "location": "edge:m_north.from",
            "message": "boom",
            "data": {},
        }


class TestGateDiagnosisReasonLiteral:
    """``reason`` is restricted to exactly the 5 documented values."""

    def test_every_allowed_reason_constructs(self) -> None:
        for reason in _ALLOWED_REASONS:
            diagnosis = _diagnosis(reason=reason)
            assert diagnosis.passage == "north"
            assert diagnosis.predicate == "requires_item"
            assert diagnosis.required == "rusty_key"
            assert diagnosis.reason == reason

    def test_literal_exposes_exactly_five_values(self) -> None:
        assert get_args(GateReason) == _ALLOWED_REASONS


class TestAuditPrecondition:
    """Static gate: ERROR findings stop play; a clean audit proceeds."""

    def test_error_world_returns_negative_verdict_with_static_errors(
        self, audit_broken: Path
    ) -> None:
        verdict = _precondition(audit_broken)
        assert verdict is not None
        assert verdict.completable is False
        assert verdict.episode == "episode-01"
        assert verdict.walkthrough == []
        assert verdict.total_turns == 0
        assert verdict.probe_count == 0
        assert verdict.stuck_rooms == []
        assert verdict.unsatisfiable_gates == []
        assert verdict.static_errors != []
        assert all(f.severity == "ERROR" for f in verdict.static_errors)

    def test_error_world_never_constructs_runtime(
        self, audit_broken: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def trap(self, *args: object, **kwargs: object) -> None:
            raise AssertionError("audit precondition constructed a runtime object")

        monkeypatch.setattr(WorldState, "__init__", trap)
        monkeypatch.setattr(EventBus, "__init__", trap)
        verdict = _precondition(audit_broken)
        assert verdict is not None
        assert verdict.completable is False
        assert verdict.static_errors != []

    def test_clean_world_returns_none(self, solver_happy: Path) -> None:
        assert _precondition(solver_happy) is None

    def test_warn_only_world_returns_none(self, solver_unsolvable: Path) -> None:
        assert _precondition(solver_unsolvable) is None


def _solve(world: Path, **options) -> SolveVerdict:
    loader = EntityLoader(str(world))
    return Solver(loader, loader.load_episodes()[0]).solve(**options)


class TestSolve:
    """The verdict of a whole search, and why a failed one failed."""

    def test_happy_world(self, solver_happy: Path) -> None:
        verdict = _solve(solver_happy)
        assert verdict.completable is True
        assert verdict.episode == "episode-01"
        assert verdict.stuck_rooms == []
        assert verdict.unsatisfiable_gates == []
        # The walkthrough is real: a fresh game completes with it.
        game = GameRuntime(solver_happy, "episode-01")
        steps = [game.step(command) for command in verdict.walkthrough]
        assert all(step.ok for step in steps)
        assert [step.goal_reached for step in steps].index(True) == len(steps) - 1

    def test_same_world_same_verdict(self, solver_happy: Path) -> None:
        assert _solve(solver_happy) == _solve(solver_happy)

    def test_text_gate_is_spoken(self, solver_kb: Path) -> None:
        verdict = _solve(solver_kb)
        assert verdict.completable is True
        assert any("hablando open sesame" in cmd for cmd in verdict.walkthrough)

    def test_key_in_a_far_room(self, solver_retrieve: Path) -> None:
        assert _solve(solver_retrieve).completable is True

    def test_impossible_world_is_explained(self, solver_unsolvable: Path) -> None:
        verdict = _solve(solver_unsolvable)
        assert verdict.completable is False
        assert verdict.exhausted is True
        assert verdict.walkthrough == []
        assert verdict.static_errors == []
        assert verdict.unsatisfiable_gates == [
            GateDiagnosis("south", "requires_item", "gold_ingot", "item_unreachable"),
            GateDiagnosis("west", "requires_flag", "never_flag", "flag_never_set"),
        ]

    @pytest.mark.parametrize("budget", [0, 1, 3])
    def test_budget_is_respected(self, solver_happy: Path, budget: int) -> None:
        verdict = _solve(solver_happy, max_turns=budget)
        assert verdict.completable is False
        assert verdict.exhausted is False
        assert verdict.total_turns == budget
        assert verdict.stuck_rooms != []
        assert verdict.unsatisfiable_gates == []


# ===================================================================
# Task 2.5: Diagnosis matrix — each of 5 reasons with exact messages
# ===================================================================


class TestDiagnosisMatrix:
    """Static _diagnose() tests covering all 5 GateReason values,
    including proxy reasons for forbids_* predicates, plus skipped-
    passage and None-precondition branches.
    """

    def _blocked(self, room: str, tokens: set[str]) -> dict[str, set[str]]:
        return {room: tokens}

    def _passages(self, *records: PassageRecord) -> list[PassageRecord]:
        return list(records)

    def _precord(
        self,
        from_anchor: str = "alpha",
        passage_name: str = "north",
        **overrides: Any,
    ) -> PassageRecord:
        base: dict[str, Any] = {
            "from_anchor": from_anchor,
            "to_anchor": "beta",
            "passage_name": passage_name,
            "requires_item": None,
            "forbids_item": None,
            "requires_flag": None,
            "forbids_flag": None,
            "requires_text": None,
            "open": False,
            "direction": "bidirectional",
        }
        base.update(overrides)
        return PassageRecord(**base)

    def _diagnose(
        self,
        blocked_rooms: dict[str, set[str]],
        passages: list[PassageRecord],
        all_items: dict[str, Any] | None = None,
        discovery: Discovery | None = None,
        reachable: set[str] | None = None,
        answers: list[str] | None = None,
    ) -> list[GateDiagnosis]:
        return Solver._diagnose(
            blocked_rooms=blocked_rooms,
            passages=passages,
            all_items=all_items or {},
            discovery=discovery or Discovery(),
            reachable=reachable or {"alpha", "beta"},
            answers=answers or [],
        )

    # --- answer_not_in_kb ---

    def test_answer_not_in_kb_exact_message(self) -> None:
        result = self._diagnose(
            self._blocked("alpha", {"north"}),
            self._passages(
                self._precord(
                    "alpha", "north",
                    requires_text="open sesame",
                ),
            ),
        )
        assert len(result) == 1
        d = result[0]
        assert d.passage == "north"
        assert d.predicate == "requires_text"
        assert d.required == "open sesame"
        assert d.reason == "answer_not_in_kb"

    def test_open_false_no_predicates_yields_answer_not_in_kb(self) -> None:
        """open=False without any predicate fields → drained-guard proxy."""
        result = self._diagnose(
            self._blocked("alpha", {"magic"}),
            self._passages(
                self._precord("alpha", "magic"),
            ),
        )
        assert len(result) == 1
        assert result[0].passage == "magic"
        assert result[0].predicate == "requires_text"
        assert result[0].required == ""
        assert result[0].reason == "answer_not_in_kb"

    # --- item_missing_from_world ---

    def test_item_missing_from_world_exact_message(self) -> None:
        result = self._diagnose(
            self._blocked("alpha", {"tunnel"}),
            self._passages(
                self._precord(
                    "alpha", "tunnel",
                    requires_item="invisible_key",
                ),
            ),
            all_items={},
        )
        assert len(result) == 1
        d = result[0]
        assert d.passage == "tunnel"
        assert d.predicate == "requires_item"
        assert d.required == "invisible_key"
        assert d.reason == "item_missing_from_world"

    # --- item_unreachable ---

    def test_item_unreachable_exact_message(self) -> None:
        result = self._diagnose(
            self._blocked("beta", {"vault"}),
            self._passages(
                self._precord(
                    "beta", "vault",
                    requires_item="golden_egg",
                ),
            ),
            all_items={"golden_egg": _FakeItem("vault")},
            reachable={"alpha", "beta"},
        )
        assert len(result) == 1
        d = result[0]
        assert d.passage == "vault"
        assert d.predicate == "requires_item"
        assert d.required == "golden_egg"
        assert d.reason == "item_unreachable"

    # --- item_never_acquired ---

    def test_item_never_acquired_exact_message(self) -> None:
        result = self._diagnose(
            self._blocked("alpha", {"gate"}),
            self._passages(
                self._precord(
                    "alpha", "gate",
                    requires_item="potion",
                ),
            ),
            all_items={"potion": _FakeItem("alpha")},
            reachable={"alpha", "beta"},
        )
        assert len(result) == 1
        d = result[0]
        assert d.passage == "gate"
        assert d.predicate == "requires_item"
        assert d.required == "potion"
        assert d.reason == "item_never_acquired"

    # --- forbids_item proxy → item_never_acquired ---

    def test_forbids_item_diagnosis_is_proxy(self) -> None:
        result = self._diagnose(
            self._blocked("alpha", {"corridor"}),
            self._passages(
                self._precord(
                    "alpha", "corridor",
                    forbids_item="jade_statue",
                ),
            ),
        )
        assert len(result) == 1
        d = result[0]
        assert d.passage == "corridor"
        assert d.predicate == "forbids_item"
        assert d.required == "jade_statue"
        assert d.reason == "item_never_acquired"

    # --- flag_never_set ---

    def test_flag_never_set_exact_message(self) -> None:
        result = self._diagnose(
            self._blocked("alpha", {"passage"}),
            self._passages(
                self._precord(
                    "alpha", "passage",
                    requires_flag="seal_broken",
                ),
            ),
        )
        assert len(result) == 1
        d = result[0]
        assert d.passage == "passage"
        assert d.predicate == "requires_flag"
        assert d.required == "seal_broken"
        assert d.reason == "flag_never_set"

    # --- forbids_flag proxy → flag_never_set ---

    def test_forbids_flag_diagnosis_is_proxy(self) -> None:
        result = self._diagnose(
            self._blocked("alpha", {"alcove"}),
            self._passages(
                self._precord(
                    "alpha", "alcove",
                    forbids_flag="curse_active",
                ),
            ),
        )
        assert len(result) == 1
        d = result[0]
        assert d.passage == "alcove"
        assert d.predicate == "forbids_flag"
        assert d.required == "curse_active"
        assert d.reason == "flag_never_set"

    # --- skipped passage (not in passage_index) ---

    def test_unknown_passage_not_in_records_is_skipped(self) -> None:
        result = self._diagnose(
            self._blocked("alpha", {"unknown_passage"}),
            [],
        )
        assert result == []

    # --- fallthrough: answer in KB, no diagnosis ---

    def test_answer_in_kb_passes_through_no_diagnosis(self) -> None:
        """requires_text present AND answer in KB → diagnosis skips this
        passage, falls through other predicates (all None) and then
        reaches open=False+predicates-check which also passes."""
        result = self._diagnose(
            self._blocked("alpha", {"north"}),
            self._passages(
                self._precord(
                    "alpha", "north",
                    requires_text="open sesame",
                ),
            ),
            answers=["open sesame"],
        )
        assert result == []

    # --- open=True falls through without diagnosis ---

    def test_open_true_falls_through_no_diagnosis(self) -> None:
        result = self._diagnose(
            self._blocked("alpha", {"portal"}),
            self._passages(
                self._precord("alpha", "portal", open=True),
            ),
        )
        assert result == []

    # --- multiple diagnoses sorted deterministically ---

    def test_multiple_diagnoses_sorted(self) -> None:
        result = self._diagnose(
            {
                "beta": {"vault"},
                "alpha": {"tunnel"},
            },
            self._passages(
                self._precord("alpha", "tunnel", requires_item="invisible_key"),
                self._precord("beta", "vault", requires_item="golden_egg"),
            ),
            all_items={
                "golden_egg": _FakeItem("vault"),
            },
            reachable={"alpha", "beta"},
        )
        assert len(result) == 2
        assert result[0].passage == "tunnel"
        assert result[0].reason == "item_missing_from_world"
        assert result[1].passage == "vault"
        assert result[1].reason == "item_unreachable"


class _FakeItem:
    """Minimal entity stub for _diagnose all_items dict lookups."""

    def __init__(self, spatial_anchor: str) -> None:
        self.spatial_anchor = spatial_anchor


class TestLocateItemRoom:
    """Solver._locate_item_room static dispatch: discovery, loader, None."""

    def test_from_discovery(self) -> None:
        discovery = Discovery()
        discovery.found_items["token"] = "alpha"
        result = Solver._locate_item_room("token", discovery, {})
        assert result == "alpha"

    def test_from_loader_fallback(self) -> None:
        discovery = Discovery()
        result = Solver._locate_item_room(
            "token", discovery, {"token": _FakeItem("beta")},
        )
        assert result == "beta"

    def test_returns_none_when_neither(self) -> None:
        discovery = Discovery()
        result = Solver._locate_item_room("ghost", discovery, {})
        assert result is None

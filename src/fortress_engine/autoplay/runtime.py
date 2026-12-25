"""GameRuntime — a fully wired engine with cheap checkpoint/restore.

Dev tooling for the definition-driven solver (docs/15-solver-planner-design.md).
The real engine stays the transition function; this module only wires it
(through ``engine/session.py``), runs single steps and snapshots the
mutable state as a compact diff against the post-``start_episode`` baseline.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Hashable

from fortress_engine.engine.perception import perceive
from fortress_engine.engine.session import build_session
from fortress_engine.engine.state import FlagValue
from fortress_engine.entities.entity import ParsedCommand
from fortress_engine.entities.loader import EntityLoader
from fortress_engine.events.event_types import (
    EPISODE_COMPLETED,
    ERROR_OUTPUT,
    GAME_OVER,
)


@dataclass(frozen=True)
class StepResult:
    """Outcome of one executed command."""

    command: str
    ok: bool
    error_code: str | None = None
    gate_code: str | None = None
    game_over: bool = False
    goal_reached: bool = False
    output: str = ""


@dataclass
class Checkpoint:
    """Compact diff against the runtime baseline.

    Attributes:
        entities: entity_id → (spatial_anchor, components) for entities that
            differ from baseline only.
        flags: full copy of the flag book.
        opened_passages: ids of the macro edges opened during play.
        turn_number: engine turn counter at capture time.
        active_protagonist_id: who the player controls.
        arrivals: the entities moved during play, in order.
        visited: where the protagonists have been.
        chance: the luck left.
    """

    entities: dict[str, tuple[str | None, dict[str, Any]]] = field(
        default_factory=dict
    )
    flags: dict[str, FlagValue] = field(default_factory=dict)
    opened_passages: frozenset[str] = frozenset()
    turn_number: int = 0
    active_protagonist_id: str = ""
    arrivals: tuple[str, ...] = ()
    visited: frozenset[str] = frozenset()
    chance: str = "0"


def _freeze(value: Any) -> Hashable:
    """Return a hashable, order-insensitive-for-dicts form of *value*."""
    if isinstance(value, dict):
        return tuple(
            sorted(((repr(k), _freeze(v)) for k, v in value.items()))
        )
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(v) for v in value)
    if isinstance(value, (set, frozenset)):
        return frozenset(_freeze(v) for v in value)
    return value


class GameRuntime:
    """Wired engine for ``(world_path, episode_id)`` with checkpoint/restore."""

    def __init__(self, world_path: str | Path, episode_id: str):
        self.world_path = Path(world_path)
        self.episode_id = episode_id
        self.turns = 0

        self.loader = EntityLoader(str(self.world_path))
        # Search is scoped to one episode: completing the goal must not replace
        # this graph and these entities with a successor's.
        session = build_session(
            self.world_path, episode_id, single_episode=True
        )
        self.state = session.state
        self.bus = session.event_bus
        self.orchestrator = session.orchestrator
        self.orchestrator.undo_levels = 0  # checkpoints do that job here
        self.graph = self.orchestrator._graph
        self.parser = self.orchestrator._parser
        self.narrator = session.narrator
        self.vocabulary = self.orchestrator._vocabulary
        self.goal_evaluator = self.orchestrator._goal_evaluator

        self._events: list = []
        self.bus.subscribe("*", self._events.append)
        self._baseline_entities = {
            eid: (e.spatial_anchor, copy.deepcopy(e.components))
            for eid, e in self.state.entities.items()
        }
        self._baseline_flags = dict(self.state.flag_book)
        self._first_protagonist = self.state.active_protagonist_id

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    @property
    def protagonist_id(self) -> str:
        """The active protagonist."""
        return self.state.active_protagonist_id

    def anchor(self) -> str | None:
        """Return the protagonist's ``spatial_anchor``."""
        return self.state.get_entity(self.protagonist_id).spatial_anchor

    def parse(self, command: str) -> ParsedCommand:
        """Parse *command* without touching state."""
        return self.parser.parse(command, perceive(self.state, self.graph))

    # ------------------------------------------------------------------
    # Stepping
    # ------------------------------------------------------------------

    def step(self, command: str) -> StepResult:
        """Execute exactly one turn and summarise the emitted events."""
        self.turns += 1
        self._events.clear()
        try:
            self.orchestrator.execute_turn(command)
        except Exception:  # noqa: BLE001 — a probe must never crash the search
            self._events.clear()
            return StepResult(command, ok=False, error_code="exception")
        events = list(self._events)
        self._events.clear()

        error = next((e for e in events if e.type == ERROR_OUTPUT), None)
        game_over = any(e.type == GAME_OVER for e in events)
        output = " ".join(
            e.payload["text"]
            for e in events
            if e.type == "action_output" and e.payload.get("text")
        )
        return StepResult(
            command=command,
            ok=error is None and not game_over,
            error_code=error.payload.get("error_code") if error else None,
            gate_code=(
                (error.payload.get("data") or {}).get("gate_code")
                if error
                else None
            ),
            game_over=game_over,
            goal_reached=any(e.type == EPISODE_COMPLETED for e in events),
            output=output,
        )

    # ------------------------------------------------------------------
    # Checkpoint / restore
    # ------------------------------------------------------------------

    def checkpoint(self) -> Checkpoint:
        """Capture the current state as a diff against the baseline."""
        entities = {}
        for eid, entity in self.state.entities.items():
            base_anchor, base_components = self._baseline_entities[eid]
            if (
                entity.spatial_anchor != base_anchor
                or entity.components != base_components
            ):
                entities[eid] = (
                    entity.spatial_anchor,
                    copy.deepcopy(entity.components),
                )
        return Checkpoint(
            entities=entities,
            flags=dict(self.state.flag_book),
            opened_passages=frozenset(self.state.opened_passages),
            turn_number=self.state.turn_number,
            active_protagonist_id=self.state.active_protagonist_id,
            arrivals=tuple(self.state.arrivals),
            visited=frozenset(self.state.visited),
            chance=self.state.chance,
        )

    def restore(self, cp: Checkpoint) -> None:
        """Reset to baseline, then apply *cp*, mutating state in place."""
        for eid, entity in self.state.entities.items():
            anchor, components = cp.entities.get(
                eid, self._baseline_entities[eid]
            )
            entity.spatial_anchor = anchor
            entity.components.clear()
            entity.components.update(copy.deepcopy(components))
        self.state.flag_book.clear()
        self.state.flag_book.update(cp.flags)
        self.state.opened_passages.clear()
        self.state.opened_passages.update(cp.opened_passages)
        self.state.turn_number = cp.turn_number
        self.state.active_protagonist_id = (
            cp.active_protagonist_id or self._first_protagonist
        )
        self.state.arrivals = list(cp.arrivals)
        self.state.visited = set(cp.visited)
        self.state.chance = cp.chance

    def state_key(self, cp: Checkpoint | None = None) -> Hashable:
        """Canonical gameplay-relevant key.

        Leaves out ``turn_number`` and what only changes how things are told:
        ``arrivals`` and ``visited``.  So is ``chance``: what matters is the
        number a roll left in its flag.
        """
        if cp is None:
            cp = self.checkpoint()
        return (
            tuple(
                (eid, anchor, _freeze(components))
                for eid, (anchor, components) in sorted(cp.entities.items())
            ),
            tuple(sorted((f, repr(v)) for f, v in cp.flags.items() if v)),
            tuple(sorted(cp.opened_passages)),
            cp.active_protagonist_id,
        )

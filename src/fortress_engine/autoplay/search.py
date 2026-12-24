"""Best-first search for a command sequence that reaches the goal.

Dev tooling (docs/15-solver-planner-design.md).  The real engine is the
transition function: every step is a command it executed.  The search only
decides what to try first:

1. States that show something new.  A state is new when a fact, or a pair of
   facts, had not been seen yet among states with as many goals left.
2. Then those with fewer goals left, and then those the advisory estimate of
   :class:`ActionDomain` puts closer to the goal.

Nothing is discarded for looking bad, so with budget enough the search ends
only when every state it can reach was tried.
"""

from __future__ import annotations

import heapq
import itertools
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from fortress_engine.autoplay.domain import ActionDomain, Fact
from fortress_engine.engine.graph import TICK

if TYPE_CHECKING:
    from fortress_engine.autoplay.runtime import Checkpoint, GameRuntime


@dataclass
class SearchResult:
    """What a search found, and what it saw on the way."""

    walkthrough: list[str] | None = None
    turns: int = 0
    # Every reachable state was tried and every action could be typed.
    exhausted: bool = False
    visited: set[str] = field(default_factory=set)
    # item → where it was first picked up.
    found: dict[str, str] = field(default_factory=dict)
    # room → passages seen there that never let anyone through.
    blocked: dict[str, set[str]] = field(default_factory=dict)


@dataclass(frozen=True)
class _Node:
    checkpoint: Checkpoint
    facts: frozenset[Fact]
    parent: int | None
    command: str


class _Search:
    def __init__(self, runtime: GameRuntime) -> None:
        self._rt = runtime
        self._domain = ActionDomain(runtime)
        self._time_matters = bool(runtime.graph.get_hyper_edges_for_verb(TICK))
        self._nodes: list[_Node] = []
        self._queue: list[tuple[tuple[int, float, float], int, int, str]] = []
        self._order = itertools.count()
        self._seen_facts: dict[float, set[Fact]] = {}
        self._seen_pairs: dict[float, set[frozenset[Fact]]] = {}
        self._crossed: set[tuple[str, str]] = set()
        self._untyped = False
        self.result = SearchResult()

    def run(self, max_turns: int) -> SearchResult:
        rt, result = self._rt, self.result
        seen = {rt.state_key()}
        self._add(None, "")
        while self._queue and result.turns < max_turns:
            _, _, parent, command = heapq.heappop(self._queue)
            rt.restore(self._nodes[parent].checkpoint)
            step = rt.step(command)
            result.turns += 1
            if step.goal_reached:
                result.walkthrough = [*self._path(parent), command]
                return result
            key = rt.state_key()
            if not step.ok or key in seen:
                continue
            seen.add(key)
            self._add(parent, command)
        result.exhausted = not self._queue and not self._untyped
        for room, passages in result.blocked.items():
            passages -= {name for where, name in self._crossed if where == room}
        return result

    def _path(self, index: int | None) -> list[str]:
        path: list[str] = []
        while index:  # the root is 0 and has no command
            path.append(self._nodes[index].command)
            index = self._nodes[index].parent
        return path[::-1]

    def _add(self, parent: int | None, command: str) -> None:
        """Register the runtime's current state and queue what to do there."""
        rt, domain = self._rt, self._domain
        checkpoint = rt.checkpoint()
        relaxed = domain.facts()
        facts = relaxed | {
            ("value", name, value) for name, value in checkpoint.flags.items()
        } | {("open", name) for name in checkpoint.opened_passages}
        facts |= {("me", checkpoint.active_protagonist_id)}
        before = self._nodes[parent].facts if parent is not None else frozenset()
        index = len(self._nodes)
        self._nodes.append(_Node(checkpoint, facts, parent, command))
        self._notice(before, facts)

        left = domain.goals_left()
        rank = (self._novelty(left, facts, facts - before), left, domain.h(relaxed))
        for option in self._commands():
            heapq.heappush(self._queue, (rank, next(self._order), index, option))

    def _notice(self, before: frozenset[Fact], facts: frozenset[Fact]) -> None:
        """Record rooms, items and passages for the diagnosis."""
        rt, result = self._rt, self.result
        here = rt.anchor()
        if here is None:
            return
        result.visited.add(here)
        result.blocked.setdefault(here, set()).update(
            edge.passage_name
            for edge in rt.graph.get_visible_edges(here, rt.state)
        )
        for item in rt.state.get_player_inventory(rt.protagonist_id):
            result.found.setdefault(item.entity_id, here)
        for room in (fact[1] for fact in before - facts if fact[0] == "at"):
            self._crossed.update(
                (room, edge.passage_name)
                for edge in rt.graph.get_edges_from_anchor(room)
                if edge.to_anchor == here
            )

    def _novelty(
        self, left: float, facts: frozenset[Fact], new: frozenset[Fact]
    ) -> int:
        """0: a fact never seen with *left* goals to go; 1: a pair; 2: none."""
        seen = self._seen_facts.setdefault(left, set())
        seen_pairs = self._seen_pairs.setdefault(left, set())
        pairs = {
            frozenset((one, other)) for one in new for other in facts
        }
        level = 0 if facts - seen else 1 if pairs - seen_pairs else 2
        seen |= facts
        seen_pairs |= pairs
        return level

    def _commands(self) -> list[str]:
        """Return every command worth trying in the current state."""
        rt = self._rt
        candidates = self._domain.candidates(changing=True)
        self._untyped = self._untyped or bool(candidates.unrenderable)
        commands = list(candidates.commands())
        system = rt.orchestrator._system_commands()
        if self._time_matters:
            commands += system.get("wait", [])[:1]
        for switch in system.get("switch", [])[:1]:
            commands += [
                f"{switch} {rt.state.get_entity(other).name}"
                for other in rt.state.player_controlled_entities
                if other != rt.protagonist_id
            ]
        return list(dict.fromkeys(commands))


def search(runtime: GameRuntime, max_turns: int) -> SearchResult:
    """Look for the goal from *runtime*'s state in at most *max_turns* turns."""
    return _Search(runtime).run(max_turns)

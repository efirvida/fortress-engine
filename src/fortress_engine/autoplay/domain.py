"""Action domain — world-agnostic candidate commands and an advisory heuristic.

Dev tooling for the definition-driven solver (docs/15-solver-planner-design.md,
including its "Design reconciliation", which supersedes the Grounding text).

* ``candidates`` turns the macro/hyper edges the world defines into command
  strings and verifies each one with the real parser (``runtime.parse``).
  Nothing is dropped silently: commands the parser cannot reproduce are
  recorded as ``unrenderable`` and edges whose participants are absent as
  ``skipped``, each with a reason.
* The delete-free model (``ActionDomain.h`` / ``rank``) is ADVISORY ONLY. It
  orders candidates but never removes one, never reports an impossibility and
  never returns an infinite cost: a fact the model cannot derive gets
  ``UNREACHED_COST`` because the model under-approximates the engine
  (deletions, failed preconditions and unmodelled operators are invisible to it).
* The ground-truth transition stays the real engine behind ``GameRuntime``.

No world vocabulary, ids or entity types appear here: words come from the
world's ``Vocabulary``, the protagonist from ``runtime.protagonist_id``, and
``Entity.type`` is never read.
"""

from __future__ import annotations

import heapq
import itertools
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from fortress_engine.engine.conditions import (
    ANCHOR,
    CONTEXT,
    ENTITY_PARAMS,
    INSTRUMENT,
    PLAYER,
    TARGET,
    Condition,
    atoms,
    holds,
)
from fortress_engine.engine.graph import (
    ABSENT,
    EVERYTHING,
    NOBODY,
    NUMBER,
    PASSAGE,
    RULE_MARK,
)
from fortress_engine.engine.operators import bind_roles
from fortress_engine.engine.state import WorldState
from fortress_engine.entities.components import as_number
from fortress_engine.entities.entity import GoalCondition

if TYPE_CHECKING:
    from fortress_engine.autoplay.runtime import GameRuntime
    from fortress_engine.engine.graph import HyperEdge, MacroEdge

# Relaxed facts, as tuples: ("at", anchor), ("loc", entity, container),
# ("gone", entity), ("flag", name), ("comp", entity, key, repr(value)) and the
# derived ("here", entity) = within reach of the protagonist.
Fact = tuple[Any, ...]

# Advisory stand-in for "the relaxed model cannot derive this goal atom".
UNREACHED_COST = 100.0

# Targets that name no single entity.
_COLLECTIVE = (EVERYTHING, PASSAGE)


@dataclass(frozen=True)
class CommandSpec:
    """What a command means, independent of its rendering."""

    kind: str  # "move" | "act"
    verb: str
    target: str | None = None
    context: str | None = None
    instrument: str | None = None
    passage: str | None = None
    speech: str | None = None
    edge_id: str = ""


@dataclass(frozen=True)
class RAction:
    """A grounded action with its relaxed preconditions/additions.

    ``command`` is ``None`` only in the static relaxed model; every action in
    a :class:`CandidateSet` was rendered and verified by the parser.
    """

    spec: CommandSpec
    pre: frozenset[Fact]
    add: frozenset[Fact]
    command: str | None = None


@dataclass(frozen=True)
class Rejected:
    """A spec that is not a candidate right now, with the reason."""

    spec: CommandSpec
    reason: str


@dataclass(frozen=True)
class CandidateSet:
    """Candidate commands for the current state, plus everything left out."""

    actions: tuple[RAction, ...] = ()
    unrenderable: tuple[Rejected, ...] = ()

    def commands(self) -> tuple[str, ...]:
        """Distinct rendered commands in order (several edges may share one)."""
        return tuple(dict.fromkeys(a.command for a in self.actions if a.command))


def _fold(text: str) -> str:
    """Lowercase and strip diacritics, as the engine does for spoken text."""
    text = unicodedata.normalize("NFKD", text.strip().lower())
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def _split(item: Any) -> tuple[str, Any]:
    """Return ``("and"|"or", children)`` or ``(condition type, params)``."""
    if isinstance(item, dict):
        for op in ("and", "or"):
            if op in item:
                return op, item[op]
        kind, params = item.get("type"), item.get("params") or item
    else:  # a GoalCondition; the loader only produces these two shapes
        kind, params = item.type, item.params
    if kind in ("and", "or"):
        return kind, params.get("conditions", [])
    return kind, params


def _goal_fact(kind: str, params: dict[str, Any], protagonist: str) -> Fact | None:
    """Map a positive goal atom to a relaxed fact; negative atoms map to None."""
    entity = params.get("entity")
    if kind == "flag_is_set":
        return ("flag", params.get("flag"))
    if kind == "entity_in_room":
        if entity == protagonist:
            return ("at", params.get("room"))
        return ("loc", entity, params.get("room"))
    if kind == "entity_dead":
        return ("gone", entity)
    if kind == "entity_has_component":
        return ("comp", entity, params.get("component"), repr(params.get("value")))
    return None


def _goal_facts(item: Any, protagonist: str) -> Iterator[Fact]:
    kind, body = _split(item)
    if kind in ("and", "or"):
        for child in body:
            yield from _goal_facts(child, protagonist)
    else:
        fact = _goal_fact(kind, body, protagonist)
        if fact is not None:
            yield fact


def _goal_cost(
    item: Any, cost: dict[Fact, float], protagonist: str, state: WorldState
) -> float:
    kind, body = _split(item)
    if kind in ("and", "or"):
        parts = [_goal_cost(child, cost, protagonist, state) for child in body]
        return sum(parts) if kind == "and" else min(parts, default=0.0)
    if kind == "flag_compare":
        return _goal_steps(item, state) * cost.get(
            ("count", body["flag"]), UNREACHED_COST
        )
    fact = _goal_fact(kind, body, protagonist)
    return 0.0 if fact is None else cost.get(fact, UNREACHED_COST)


def _goal_steps(item: Any, state: WorldState) -> float:
    """How far *item* is from holding: 1 per condition or counter step."""
    kind, body = _split(item)
    if kind in ("and", "or"):
        parts = [_goal_steps(child, state) for child in body]
        return sum(parts) if kind == "and" else min(parts, default=0.0)
    if holds(GoalCondition(kind, body), state):
        return 0.0
    wanted = as_number(body.get("value"))
    if kind != "flag_compare" or wanted is None:
        return 1.0
    return max(abs(wanted - (as_number(state.get_flag(body["flag"])) or 0)), 1.0)


class ActionDomain:
    """Candidate generation plus the advisory delete-free model of one runtime."""

    def __init__(self, runtime: GameRuntime) -> None:
        self._rt = runtime
        # The relaxed model takes the whole party for one: whoever is
        # somewhere, or holds something, counts for all.
        self._pid = runtime.protagonist_id
        self._party = set(runtime.state.player_controlled_entities)
        voc = runtime.vocabulary
        self._prepositions = voc.prepositions if voc else {}
        self._movement = list(voc.movement_verbs) if voc else []
        self._markers = list(voc.speech_markers) if voc else []
        self._all_words = list(voc.all_words) if voc else []
        # Who says the words a closed passage waits for: whoever walks, or
        # opens it first where walking takes no words.
        speaking = (voc.speaking_verbs if voc else None) or self._movement
        self._speakers = [v for v in self._movement if v in speaking] or [
            v for v in (voc.opening_verbs if voc else []) if v in speaking
        ]

        graph = runtime.graph
        self._macro = tuple(graph.iter_macro_edges())
        # Rooms are whatever the macro graph connects — never found by type.
        self._endpoints = {a for e in self._macro for a in (e.from_anchor, e.to_anchor)}
        ordered = [
            e for e in graph.iter_hyper_edges()
            if not e.clique.verb.startswith(RULE_MARK)
        ]
        # What others are told to do is not tried, only owned up to.
        own = {PLAYER, None, *self._party}
        self._hyper = tuple(e for e in ordered if e.clique.subject in own)
        self._orders = tuple(e for e in ordered if e.clique.subject not in own)
        self._by_id = {e.hyper_edge_id: e for e in self._hyper}
        self._held_at_start: dict[str | None, list[str]] = {}
        for eid, entity in runtime.state.entities.items():
            self._held_at_start.setdefault(entity.spatial_anchor, []).append(eid)

        universe = sorted(
            eid for eid in runtime.state.entities
            if eid not in self._party and eid not in self._endpoints
        )
        self.actions: tuple[RAction, ...] = tuple(
            self._move(edge) for edge in self._macro
        ) + tuple(a for edge in self._hyper for a in self._ground(edge, universe))

        self._free = [i for i, a in enumerate(self.actions) if not a.pre]
        self._needing: dict[Fact, list[int]] = {}
        for index, action in enumerate(self.actions):
            for fact in action.pre:
                self._needing.setdefault(fact, []).append(index)

        episode = next(
            e for e in runtime.loader.load_episodes() if e.id == runtime.episode_id
        )
        self._goal = tuple(episode.goal.conditions)
        facts = {f for a in self.actions for f in a.pre | a.add}
        facts.update(f for item in self._goal for f in _goal_facts(item, self._pid))
        self._tracked: dict[str, set[str]] = {}
        for fact in facts:
            if fact[0] == "comp":
                self._tracked.setdefault(fact[1], set()).add(fact[2])

    # ------------------------------------------------------------------
    # Candidates
    # ------------------------------------------------------------------

    def candidates(self, changing: bool = False) -> CandidateSet:
        """Rendered, parser-verified commands for the current state.

        With *changing*, actions without operators are left out: by
        themselves they alter nothing.
        """
        rt, here = self._rt, self._rt.anchor()
        if here is None:
            return CandidateSet()
        actions: list[RAction] = []
        unrenderable: list[Rejected] = []

        def offer(action: RAction) -> None:
            command, reason = self._render(action.spec)
            if command is None:
                unrenderable.append(Rejected(action.spec, reason))
            else:
                actions.append(replace(action, command=command))

        for edge in rt.graph.get_visible_edges(here, rt.state):
            offer(self._move(edge))
        for a in rt.graph.available_actions(rt.state):
            edge = self._by_id[a.hyper_edge_id]
            if changing and not edge.operators:
                continue
            spec = CommandSpec(
                "act", a.verb, a.target, a.context, a.instrument,
                edge_id=a.hyper_edge_id,
            )
            pre, add = self._effects(edge, spec)
            offer(RAction(spec, frozenset(pre), frozenset(add)))
        unrenderable += [
            Rejected(
                self._spec(e, e.clique.target, e.clique.context, e.clique.instrument),
                f"it is an order to '{e.clique.subject}'",
            )
            for e in self._orders
        ]
        return CandidateSet(tuple(actions), tuple(unrenderable))

    # ------------------------------------------------------------------
    # Grounding
    # ------------------------------------------------------------------

    def _move(self, edge: MacroEdge) -> RAction:
        # A closed text gate is opened by speaking its text; an open one is not.
        opened = edge.open or (
            edge.macro_edge_id in self._rt.state.opened_passages
        )
        speech = None if opened else edge.requires_text
        pre = {("at", edge.from_anchor)}
        for _, _, condition in edge.gates():
            pre.update(self._needed(condition, {}))
        if edge.revealed_by is not None:
            pre.add(("flag", edge.revealed_by))
        spec = CommandSpec(
            "move", self._movement[0] if self._movement else "",
            passage=edge.passage_name, speech=speech, edge_id=edge.macro_edge_id,
        )
        return RAction(spec, frozenset(pre), frozenset({("at", edge.to_anchor)}))

    def _spec(self, edge: HyperEdge, target, context, instrument) -> CommandSpec:
        def resolve(ref: str | None) -> str | None:
            if ref == NOBODY:
                return None
            return self._pid if ref == "player" else ref

        return CommandSpec(
            "act", edge.clique.verb, resolve(target), resolve(context),
            resolve(instrument), edge_id=edge.hyper_edge_id,
        )

    def _ground(self, edge: HyperEdge, universe: list[str]) -> Iterator[RAction]:
        """One action per grounding of the target/instrument wildcards.

        Actions on everything at once or on a passage have no single target
        and stay out of the relaxed model, like those that ask for a number;
        a wildcard context is left out of
        the preconditions unless the operators act on it.
        """
        c = edge.clique
        if c.target in _COLLECTIVE or {ABSENT, NUMBER} & {
            c.target, c.context, c.instrument
        }:
            return
        targets = universe if c.target == "*" else [c.target]
        instruments = universe if c.instrument == "*" else [c.instrument]
        contexts = [c.context]
        if c.context == "*":
            acted_on = any(CONTEXT in op.values() for op in edge.operators) or any(
                CONTEXT in atom.params.values() for atom in atoms(edge.when)
            )
            contexts = universe if acted_on else [None]
        for target, context, instrument in itertools.product(
            targets, contexts, instruments
        ):
            spec = self._spec(edge, target, context, instrument)
            pre, add = self._effects(edge, spec)
            yield RAction(spec, frozenset(pre), frozenset(add))

    def _effects(self, edge: HyperEdge, spec: CommandSpec) -> tuple[set[Fact], set[Fact]]:
        """Static reading of the clique and the five operators (additions only)."""
        c, target = edge.clique, spec.target
        pre: set[Fact] = {
            ("here", ref) for ref in (spec.target, spec.context, spec.instrument)
            if ref is not None and ref != self._pid
        }
        named = {
            TARGET: target,
            CONTEXT: spec.context,
            INSTRUMENT: spec.instrument,
        }
        for condition in (*c.conditions(self._pid), *edge.when):
            pre.update(self._needed(condition, named))
        add: set[Fact] = set()
        for declared in edge.operators:
            op = bind_roles(declared, named)
            kind = op.get("type")
            entity = target if op.get("entity") == "*" else op.get("entity")
            if entity == "player":
                entity = self._pid
            if kind == "TRANSFER" and entity is not None:
                moved = (
                    self._held_at_start.get(op.get("from_container"), [])
                    if entity == EVERYTHING else [entity]
                )
                add.update(self._placed(e, op.get("to_container")) for e in moved)
                source = op.get("from_container")
                if source is not None and entity != EVERYTHING:
                    pre.add(self._placed(entity, source))
            elif kind == "TRANSFORM" and entity is not None and "add" not in op:
                key = op.get("component")
                # Which place "@anchor" will be is not known here.
                if op.get("old_value") is not None and entity != ANCHOR:
                    pre.add(("comp", entity, key, repr(op["old_value"])))
                add.add(("comp", entity, key, repr(op.get("new_value"))))
            elif kind == "COMBINE":
                for source in op.get("input_entities") or []:
                    pre.add(("here", source))
                    add.add(("gone", source))
                add.add(("here", op.get("output_entity")))
            elif kind == "FLAG" and any(op.get(k) for k in ("value", "add", "roll")):
                add.add(("flag", op.get("flag")))
                if op.get("add"):
                    add.add(("count", op.get("flag")))
            elif kind == "TELEPORT" and entity is not None:
                to = op.get("to_anchor")
                add.add(("at", to) if entity == self._pid else self._placed(entity, to))
        return pre, add

    def _placed(self, entity: str, container: str | None) -> Fact:
        """The fact that *entity* ends up in *container*."""
        if container is None:
            return ("gone", entity)
        if container == ANCHOR:
            return ("here", entity)
        return ("loc", entity, self._pid if container == PLAYER else container)

    def _needed(
        self, condition: Condition, named: dict[str, str | None]
    ) -> Iterator[Fact]:
        """Yield the facts *condition* asks for; alternatives are left out."""
        if isinstance(condition, dict):
            for child in condition.get("and", ()):
                yield from self._needed(child, named)
            return
        roles = {PLAYER: self._pid, **named}
        params = {
            name: roles.get(value, value) if name in ENTITY_PARAMS else value
            for name, value in condition.params.items()
        }
        if condition.type == "flag_compare":
            if not holds(condition, WorldState()):
                yield ("flag", params["flag"])
            return
        if ANCHOR in params.values() or None in params.values():
            return
        fact = _goal_fact(condition.type, params, self._pid)
        if fact is not None:
            yield fact

    # ------------------------------------------------------------------
    # Rendering (verified by the real parser)
    # ------------------------------------------------------------------

    def _render(self, spec: CommandSpec) -> tuple[str | None, str]:
        """Return ``(command, "")`` or ``(None, reason)``."""
        rt = self._rt
        if spec.kind == "move":
            if not self._movement:
                return None, "no movement verb in vocabulary"
            words, verbs = [spec.verb, spec.passage], self._movement
            if spec.speech is not None:
                if not self._markers:
                    return None, "no speech marker in vocabulary"
                verbs = self._speakers
                if not verbs:
                    return None, "no verb takes spoken text"
                words = [
                    verbs[0], spec.passage, self._markers[0], spec.speech
                ]
            command = " ".join(words)
            parsed = rt.parse(command)
            if parsed.verb not in verbs:
                return None, (
                    f"parser resolved verb {parsed.verb!r}, "
                    f"expected one of {verbs!r}"
                )
            if not self._names_passage(parsed.target, spec.passage):
                return None, (
                    f"parser resolved target {parsed.target!r}, "
                    f"expected {spec.passage!r}"
                )
            if spec.speech is not None and _fold(parsed.text or "") != _fold(spec.speech):
                return None, (
                    f"parser resolved text {parsed.text!r}, expected {spec.speech!r}"
                )
            return command, ""

        names = rt.state.entities
        words = [spec.verb]
        if spec.target == EVERYTHING:
            if not self._all_words:
                return None, "no word for everything in vocabulary"
            words.append(self._all_words[0])
        elif spec.target is not None:
            named = names.get(spec.target)  # else a passage
            words.append(named.name if named else spec.target)
        for role, preposition_kind, ref in (
            ("context", "recipient", spec.context),
            ("instrument", "instrument", spec.instrument),
        ):
            if ref is None:
                continue
            prepositions = self._prepositions.get(preposition_kind)
            if not prepositions:
                return None, f"no {preposition_kind} preposition in vocabulary"
            words += [prepositions[0], names[ref].name]
        command = " ".join(words)
        parsed = rt.parse(command)
        for role, want in (
            ("verb", spec.verb), ("target", spec.target),
            ("context", spec.context), ("instrument", spec.instrument),
        ):
            got = getattr(parsed, role)
            if got != want and not (
                role == "target" and self._names_passage(got, want)
            ):
                return None, f"parser resolved {role} {got!r}, expected {want!r}"
        return command, ""

    def _names_passage(self, said: str | None, name: str | None) -> bool:
        """Tell whether the engine takes *said* for the passage *name*."""
        found = self._rt.graph.get_macro_edge_by_passage_name(
            self._rt.anchor() or "", said or "", self._rt.state
        )
        return found is not None and found.passage_name == name

    # ------------------------------------------------------------------
    # Advisory delete-free heuristic
    # ------------------------------------------------------------------

    def facts(self) -> frozenset[Fact]:
        """Relaxed facts of the runtime's current state."""
        state, facts = self._rt.state, set()
        for eid, entity in state.entities.items():
            if eid in self._party:
                if entity.spatial_anchor is not None:
                    facts.add(("at", entity.spatial_anchor))
            elif eid not in self._endpoints:
                if entity.spatial_anchor is None:
                    facts.add(("gone", eid))
                else:
                    held = entity.spatial_anchor in self._party
                    facts.add(
                        ("loc", eid, self._pid if held else entity.spatial_anchor)
                    )
                for key in self._tracked.get(eid, ()):
                    if key in entity.components:
                        facts.add(("comp", eid, key, repr(entity.components[key])))
        facts.update(("flag", name) for name, value in state.flag_book.items() if value)
        return frozenset(facts)

    def _costs(self, facts: frozenset[Fact]) -> dict[Fact, float]:
        """h-add cost of every fact reachable in the delete-free closure.

        Dijkstra over facts: an action fires once all its preconditions are
        settled and costs one more than all of them together.
        """
        cost: dict[Fact, float] = {}
        order = itertools.count()
        queue = [(0.0, next(order), fact) for fact in facts]
        waiting = [len(action.pre) for action in self.actions]
        spent = [1.0] * len(self.actions)
        placed: dict[str, list[tuple[str, float]]] = {}  # by container

        def reach(fact: Fact, total: float) -> None:
            if fact not in cost:
                heapq.heappush(queue, (total, next(order), fact))

        for index in self._free:
            for fact in self.actions[index].add:
                reach(fact, 1.0)
        while queue:
            total, _, fact = heapq.heappop(queue)
            if fact in cost:
                continue
            cost[fact] = total
            for index in self._needing.get(fact, ()):
                waiting[index] -= 1
                spent[index] += total
                if waiting[index] == 0:
                    for added in self.actions[index].add:
                        reach(added, spent[index])
            # ("here", e): e is carried, or shares the room the protagonist is at.
            if fact[0] == "loc":
                _, entity, container = fact
                if container == self._pid:
                    reach(("here", entity), total)
                elif ("at", container) in cost:
                    reach(("here", entity), total + cost[("at", container)])
                else:
                    placed.setdefault(container, []).append((entity, total))
            elif fact[0] == "at":
                for entity, there in placed.get(fact[1], ()):
                    reach(("here", entity), total + there)
        return cost

    def _total(self, cost: dict[Fact, float]) -> float:
        return sum(
            _goal_cost(item, cost, self._pid, self._rt.state)
            for item in self._goal
        )

    def goals_left(self) -> float:
        """How many goal conditions, or counter steps, are missing now."""
        return sum(_goal_steps(item, self._rt.state) for item in self._goal)

    def h(self, facts: frozenset[Fact]) -> float:
        """Advisory estimate of the remaining effort; finite and pure."""
        return self._total(self._costs(facts))

    def rank(self, candidates: CandidateSet, facts: frozenset[Fact]) -> CandidateSet:
        """Reorder ``candidates.actions`` best-first; never removes any.

        Enabled actions (every relaxed precondition already true) come first,
        then lower estimated cost after the action, then the original order.
        """
        base = self._costs(facts)
        current = self._total(base)

        def key(entry: tuple[int, RAction]) -> tuple[int, float, int]:
            index, action = entry
            missing = sum(1 for p in action.pre if base.get(p, float("inf")) > 0)
            after = current if action.add <= facts else self.h(facts | action.add)
            return missing, after, index

        ordered = sorted(enumerate(candidates.actions), key=key)
        return replace(candidates, actions=tuple(a for _, a in ordered))


def candidates(runtime: GameRuntime) -> CandidateSet:
    """Candidate commands for *runtime*'s current state (see :class:`ActionDomain`)."""
    return ActionDomain(runtime).candidates()

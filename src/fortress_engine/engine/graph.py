"""Dual Graph Engine — macro navigation and anchor-scoped micro action lookup.

Follows dual-graph spec, participation-cliques spec, and tdd.md Suite 4.2.
Entity-agnostic: no entity type constants, no type validation.
"""

from __future__ import annotations

import itertools
import re
import sys
import unicodedata
from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field, replace
from typing import Any, TYPE_CHECKING

from fortress_engine.engine.conditions import (
    ANCHOR,
    NUMBER,
    CONTEXT,
    INSTRUMENT,
    PLAYER,
    SUBJECT,
    TARGET,
    Condition,
    all_hold,
    exclude_each_other,
    flag_is_not_set,
    flag_is_set,
    has_component,
    holds,
    is_in,
    is_not_in,
)
from fortress_engine.entities.entity import ParsedCommand

if TYPE_CHECKING:
    from fortress_engine.entities.entity import Entity
    from fortress_engine.engine.state import WorldState


# Special values a clique may declare for a participant.
NOBODY = "@none"
EVERYTHING = "@all"
PASSAGE = "@passage"
ABSENT = "@absent"
# Verb of the rules that run by themselves every turn; no command has it.
TICK: str = "@tick"
# Verb of the rules that answer whatever is ordered (tdd.md §4.2, E9).
ANY: str = "@any"
# Any other verb starting with this presents things in a list.
RULE_MARK: str = "@"
# Rules of ``@each <verb>`` choose what «everything» is for that verb, which
# then acts on them one by one.
EACH: str = "@each "
# A list in the output of an action: ``{contents:@verb}`` of the place,
# ``{inside:@verb}`` of the target, ``{carried:@verb}`` of the protagonist.
# With ``|newest`` what moved last goes first.
LISTING: re.Pattern[str] = re.compile(
    r"\n?\{(contents|inside|carried):(@\w+)(\|newest)?\}"
)


# ---------------------------------------------------------------------------
# Clique — participation predicate for a HyperEdge
# ---------------------------------------------------------------------------


@dataclass
class Clique:
    """Participation clique that must be satisfied for a HyperEdge to fire.

    All fields except ``verb`` default to ``None``.  The clique does **not**
    interpret entity types — it only checks presence, location, flags, and
    raw component equality (GDD 2.3, participation-cliques spec).

    Attributes:
        subject: Who performs the action ("player" → active protagonist).
            Optional in an ``"@tick"`` rule.
        verb: Exact verb match required.
        target: Entity acted upon. ``"*"`` matches any entity present.
        context: Optional contextual entity (same presence rules as target).
        instrument: Required instrument entity_id, or ``"*"`` for any.
        instrument_not: Forbidden instrument — clique fails if present.
        instrument_any: ``True`` → any portable item in inventory satisfies
            instrument.
        flag: Required flag must be ``True``.
        flag_not: Forbidden flag must be ``False`` or absent.
        component: ``{key: value}`` → target entity ``components[key] == value``.
        location: Anchor the subject must be in.
        carries: Entity the subject must carry, named or not.

    Special participants: ``"@none"`` (target, context, instrument) requires
    the command to name nobody in that role, ``"@all"`` (target) matches the
    vocabulary's "everything" word and ``"@passage"`` (target) matches a
    passage visible from the subject's anchor.  ``"@absent"`` (target,
    context, instrument) requires a phrase that fits nothing in reach.
    ``instrument`` together with
    ``instrument_any`` means that very instrument, carried by the subject.
    """

    subject: str | None = None
    verb: str = ""
    target: str | None = None
    context: str | None = None
    instrument: str | None = None
    instrument_not: str | None = None
    instrument_any: bool = False
    flag: str | None = None
    flag_not: str | None = None
    component: dict[str, Any] | None = None
    location: str | None = None
    carries: str | None = None

    def conditions(self, subject_id: str) -> Iterator[Condition]:
        """Yield what the state fields stand for (tdd.md §4.5)."""
        if self.location is not None:
            yield is_in(subject_id, self.location)
        if self.carries is not None:
            yield is_in(self.carries, subject_id)
        if self.flag is not None:
            yield flag_is_set(self.flag)
        if self.flag_not is not None:
            yield flag_is_not_set(self.flag_not)
        for key, value in (self.component or {}).items():
            yield has_component(TARGET, key, value)


@dataclass(frozen=True)
class Affordance:
    """Something the active protagonist could do now (tdd.md §4.2, E7).

    The participants are the ones a command must name, or ``None``: entity
    ids, ``"@all"``, or the name of a passage when the action takes one.
    """

    hyper_edge_id: str
    verb: str
    target: str | None = None
    context: str | None = None
    instrument: str | None = None


# The roles a command fills, when there is none.
_NOBODY_NAMED: dict[str, str | None] = dict.fromkeys(
    (TARGET, CONTEXT, INSTRUMENT)
)

# What a command can fail, in the order it is checked (tdd.md §4.2).
PREDICATES: tuple[str, ...] = (
    "verb",
    "subject",
    "needs_target",
    "wrong_target",
    "needs_context",
    "wrong_context",
    "needs_instrument",
    "wrong_instrument",
    "not_now",
)


# ---------------------------------------------------------------------------
# HyperEdge — micro action with a Clique gate
# ---------------------------------------------------------------------------


@dataclass
class HyperEdge:
    """An episode action gated by a participation :class:`Clique`.

    Attributes:
        hyper_edge_id: Unique identifier.
        name: Human-readable label.
        priority: Higher = evaluated first; ties go to the more specific
            edge (see :func:`rule_order`).
        clique: Participation predicate.
        operators: List of operator dicts executed when the edge fires.
        output: Narration text emitted after operator execution.
        when: Further conditions, in the language goals use.
        time_passes: Whether the rules of the turn run after it; ``False``
            for what only answers, like a question back.  A number is how
            many turns go by, unless something is told before.
        refusal: What is told when the operators cannot be carried out,
            instead of the reason.  Having failed is then what happens: time
            passes as if it had gone well.
        asks: Set when the output is a question the player may answer with
            the missing words alone: what goes between the order and them.
    """

    hyper_edge_id: str
    name: str
    priority: int
    clique: Clique
    operators: list[dict[str, Any]] = field(default_factory=list)
    output: str | None = None
    when: list[Condition] = field(default_factory=list)
    time_passes: bool | int = True
    refusal: str | None = None
    asks: str | None = None


# ---------------------------------------------------------------------------
# MacroEdge — connection between two spatial anchors
# ---------------------------------------------------------------------------


@dataclass
class MacroEdge:
    """A traversable connection between two spatial anchors (rooms).

    Gates are GENERIC predicates, evaluated uniformly — there is no
    connection-type field.  The world creator decides semantics by which
    predicate fields they set:

    - ``requires_text`` + ``open=False``: a closed edge that unlocks when
      the player says the right text (e.g. a password or a riddle answer).
    - ``open=False`` alone: closed but not locked.  It opens to whoever
      opens it or walks through it.
    - ``question``: optional riddle/puzzle text shown by the narrator. It
      is world data for narration only — never evaluated by the engine.
    - ``requires_item``/``forbids_item``: item-inventory gates.
    - ``requires_flag``/``forbids_flag``: world-flag gates.
    - ``death_message``: makes a failed gate FATAL instead of blocked.
    - ``revealed_by``: the passage does not exist for the player (it can be
      neither named nor listed) until that world flag is ``True``.

    A plain edge with no predicate fields is always passable.

    Entity-agnostic: fields use ``from_anchor`` / ``to_anchor``.

    Attributes:
        macro_edge_id: Unique identifier.
        from_anchor: Source anchor entity_id.
        to_anchor: Destination anchor entity_id.
        direction: ``"bidirectional"`` or ``"unidirectional"``.
        passage_name: Name the player uses to reference this passage.
        passage_description: Flavour text.
        question: Optional riddle/puzzle text (narration only, not
            evaluated).
        requires_text: Text the player must say to unlock a closed edge.
        requires_item: Item that must be in the protagonist's inventory.
        forbids_item: Item that must NOT be in the inventory.
        requires_flag: World flag that must be ``True``.
        forbids_flag: World flag that must be ``False``/absent.
        death_message: Fatal consequence; if a gate fails AND this is set,
            the edge kills instead of blocking.
        refusal: What is told when an item, a flag or a condition blocks the
            way, instead of the message of the world for that gate.
        open: Whether the passage STARTS open.  Never mutated: passages
            opened during play live in ``WorldState.opened_passages``.
        crossing_text: Text narrated when the passage is crossed.
        revealed_by: World flag that makes a hidden passage appear.
        when: Further conditions, in the language goals use.
        position: Where it is listed among what shares its place; without
            one, after everything else.
    """

    macro_edge_id: str
    from_anchor: str
    to_anchor: str
    direction: str
    passage_name: str
    passage_description: str = ""
    question: str | None = None
    requires_text: str | None = None
    requires_item: str | None = None
    forbids_item: str | None = None
    requires_flag: str | None = None
    forbids_flag: str | None = None
    death_message: str | None = None
    refusal: str | None = None
    open: bool = True
    crossing_text: str | None = None
    revealed_by: str | None = None
    when: list[Condition] = field(default_factory=list)
    position: int | None = None

    def gates(self) -> Iterator[tuple[str, dict[str, str], Condition]]:
        """Yield ``(gate_code, data, condition)`` per gate, in order.

        The text gate is apart: it depends on what the player says.
        """
        if self.requires_item is not None:
            yield (
                "requires_item",
                {"required_item": self.requires_item},
                is_in(self.requires_item, PLAYER),
            )
        if self.forbids_item is not None:
            yield (
                "forbids_item",
                {"forbids_item": self.forbids_item},
                is_not_in(self.forbids_item, PLAYER),
            )
        if self.requires_flag is not None:
            yield (
                "requires_flag",
                {"required_flag": self.requires_flag},
                flag_is_set(self.requires_flag),
            )
        if self.forbids_flag is not None:
            yield (
                "forbids_flag",
                {"forbids_flag": self.forbids_flag},
                flag_is_not_set(self.forbids_flag),
            )
        for condition in self.when:
            yield "condition", {}, condition


# ---------------------------------------------------------------------------
# MacroGateResult — structured gate validation result
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MacroGateResult:
    """Structured result of macro edge gate validation.

    Replaces ``(bool, str | None)`` so that the engine can route death-vs-block
    without string equality and the narrator receives stable codes for rendering.

    Attributes:
        is_valid: ``True`` iff all gates passed.
        is_fatal: ``True`` iff a gate failed AND ``edge.death_message is not None``.
        gate_code: Empty string when ``is_valid``; otherwise ``text_closed``,
            ``requires_item``, ``forbids_item``, ``requires_flag``,
            ``forbids_flag`` or ``condition`` (an entry of ``when``).
        data: Always carries ``passage_name``.  Also carries the relevant
            predicate value (``required_text``, ``required_item``,
            ``forbids_item``, ``required_flag``, ``forbids_flag``) and
            optionally ``death_message``.
        opens: Ids of the macro edges this crossing opens (the edge and its
            mirror).  Empty unless the crossing is valid and the passage was
            closed.
    """

    is_valid: bool
    is_fatal: bool
    gate_code: str
    data: dict[str, object]
    opens: tuple[str, ...] = ()


# ---------------------------------------------------------------------------
# DualGraphEngine
# ---------------------------------------------------------------------------


class DualGraphEngine:
    """Indexed graph for macro navigation and micro action lookup.

    Anchors and macro edges define the physical topology.  HyperEdges
    belong to the episode and are indexed by verb, in priority descending
    order; the clique decides whether one applies to the current scene.

    The graph is a definition: play never mutates it.
    """

    def __init__(self) -> None:
        self._anchors: dict[str, Entity] = {}
        self._macro_edges: dict[str, list[MacroEdge]] = {}
        # verb → [HyperEdge (priority desc)]
        self._hyper_edges: dict[str, list[HyperEdge]] = {}
        # verb → the place of each of those edges, so as not to rank them again
        self._places: dict[str, list[tuple[int, ...]]] = {}

    # -------------------------------------------------------------------
    # Construction
    # -------------------------------------------------------------------

    def add_anchor(self, anchor: Entity) -> None:
        """Register an anchor (spatial container entity) as a macro-graph node."""
        self._anchors[anchor.entity_id] = anchor

    def add_macro_edge(self, edge: MacroEdge) -> None:
        """Register a macro edge under its ``from_anchor``."""
        self._macro_edges.setdefault(edge.from_anchor, []).append(edge)

    def add_hyper_edge(self, hyper_edge: HyperEdge) -> None:
        """Register a HyperEdge under its verb, in :func:`rule_order`.

        A tie nothing decides emits a warning but does not block insertion.
        """
        verb = hyper_edge.clique.verb
        edge_list = self._hyper_edges.setdefault(verb, [])
        places = self._places.setdefault(verb, [])

        # What goes first is in front; ties are together, the oldest first.
        place = tuple(-n for n in rule_order(hyper_edge))
        first = bisect_left(places, place)
        after = bisect_right(places, place, lo=first)

        # Duplicate priority check
        target = hyper_edge.clique.target
        for existing in edge_list[first:after] if verb != TICK else ():
            if existing.clique.target == target and order_conflict(
                existing, hyper_edge, tied=True
            ):
                print(
                    f"[DualGraphEngine] Warning: duplicate priority "
                    f"{hyper_edge.priority} for (verb={verb!r}, "
                    f"target={target!r})",
                    file=sys.stderr,
                )
                break
        edge_list.insert(after, hyper_edge)
        places.insert(after, place)

    def build_macro_graph(
        self,
        anchors: list[Entity],
        macro_edges: list[MacroEdge],
    ) -> None:
        """Build the full macro graph from anchor and edge lists."""
        for anchor in anchors:
            self.add_anchor(anchor)
        for edge in macro_edges:
            self.add_macro_edge(edge)

    # -------------------------------------------------------------------
    # Query
    # -------------------------------------------------------------------

    def get_edges_from_anchor(self, anchor_id: str) -> list[MacroEdge]:
        """Return macro edges originating from *anchor_id*."""
        return list(self._macro_edges.get(anchor_id, []))

    def get_visible_edges(
        self, anchor_id: str, state: WorldState
    ) -> list[MacroEdge]:
        """Return the edges from *anchor_id* the player can perceive."""
        return [
            edge
            for edge in self._macro_edges.get(anchor_id, [])
            if edge.revealed_by is None or state.get_flag(edge.revealed_by)
        ]

    def get_macro_edge_by_passage_name(
        self,
        anchor_id: str,
        passage_name: str,
        state: WorldState | None = None,
    ) -> MacroEdge | None:
        """Find the passage *passage_name* refers to within an anchor.

        ``None`` when none fits, or several do equally well.
        """
        fitting = self.passages_named(anchor_id, passage_name, state)
        return fitting[0] if len(fitting) == 1 else None

    def passages_named(
        self,
        anchor_id: str,
        passage_name: str,
        state: WorldState | None = None,
    ) -> list[MacroEdge]:
        """Return the passages *passage_name* fits best; several when tied.

        Names compare without case, diacritics or underscores.  An exact
        name wins; otherwise every word said must be part of the passage's
        name, and the shortest such name wins (``"puerta madera"`` finds
        ``"Puerta de madera"``).

        With *state*, passages not yet revealed are ignored.
        """
        edges = (
            self.get_edges_from_anchor(anchor_id)
            if state is None
            else self.get_visible_edges(anchor_id, state)
        )
        said = _passage_words(passage_name)
        names = [(_passage_words(edge.passage_name), edge) for edge in edges]
        for words, edge in names:
            if words == said:
                return [edge]
        partial = [
            (len(words), edge)
            for words, edge in names
            if said and set(said) <= set(words)
        ]
        shortest = min((length for length, _ in partial), default=0)
        return [edge for length, edge in partial if length == shortest]

    def sight(
        self, anchor_id: str, state: WorldState
    ) -> list[Entity | MacroEdge]:
        """Return the entities and passages of *anchor_id*, as listed.

        The active protagonist is left out (tdd.md §4.4), and in the dark
        there is nothing to see.
        """
        if state.is_dark(anchor_id):
            return []
        found: list[tuple[tuple[int, float], Entity | MacroEdge]] = [
            (state.listing_order(entity), entity)
            for entity in state.get_entities_in_container(anchor_id)
            if entity.entity_id != state.active_protagonist_id
        ]
        found += [
            ((3, 0) if edge.position is None else (0, edge.position), edge)
            for edge in self.get_visible_edges(anchor_id, state)
        ]
        return [thing for _, thing in sorted(found, key=lambda f: f[0])]

    def _same_passage_ids(self, edge: MacroEdge) -> tuple[str, ...]:
        """Return the ids of *edge* and of its mirrored edges.

        A mirror has the same passage name in the opposite direction: it is
        the same door seen from the other side.
        """
        return (
            edge.macro_edge_id,
            *(
                other.macro_edge_id
                for other in self._macro_edges.get(edge.to_anchor, [])
                if _passage_words(other.passage_name)
                == _passage_words(edge.passage_name)
                and other.to_anchor == edge.from_anchor
                and other is not edge
            ),
        )

    def first_fitting(
        self, anchor_id: str, said: str, state: WorldState
    ) -> Entity | MacroEdge | None:
        """Return the first thing listed in *anchor_id* that *said* fits.

        The exact name first, then any with every word: what ``name_choice:
        first`` does with the names of a command.
        """
        words = _passage_words(said)
        named = [
            (_passage_words(name), thing)
            for thing in self.sight(anchor_id, state)
            for name in (
                (thing.passage_name,) if isinstance(thing, MacroEdge)
                else (thing.name, *thing.components.get("aliases", ()))
            )
        ]
        for name, thing in named:
            if name == words:
                return thing
        for name, thing in named:
            if set(words) <= set(name):
                return thing
        return None

    def iter_macro_edges(self) -> Iterator[MacroEdge]:
        """Yield every passage, grouped by origin in insertion order."""
        for edges in self._macro_edges.values():
            yield from edges

    def iter_hyper_edges(self) -> Iterator[HyperEdge]:
        """Yield every action, grouped by verb and then by priority."""
        for edges in self._hyper_edges.values():
            yield from edges

    def get_hyper_edges_for_verb(self, verb: str) -> list[HyperEdge]:
        """Return the episode's HyperEdges for *verb*, priority-descending."""
        return list(self._hyper_edges.get(verb, []))

    # -------------------------------------------------------------------
    # Validation
    # -------------------------------------------------------------------

    def validate_clique(
        self,
        hyper_edge: HyperEdge,
        parsed: ParsedCommand,
        state: WorldState,
    ) -> bool:
        """Tell whether *parsed* satisfies the clique of *hyper_edge*."""
        return self.failed_predicate(hyper_edge, parsed, state) is None

    def tick_applies(self, rule: HyperEdge, state: WorldState) -> bool:
        """Tell whether *rule*, one of the turn, applies now.

        Nobody has named anything: only whoever acts and the state are left
        to check.  A world may have thousands of these, tried every turn.
        """
        clique = rule.clique
        declared = clique.subject
        subject_id = (
            state.active_protagonist_id
            if declared is None or declared == PLAYER
            else declared
        )
        subject = state.entities.get(subject_id)
        if subject is None or subject.spatial_anchor is None:
            return False  # nobody acts once destroyed
        roles = {ANCHOR: subject.spatial_anchor, **_NOBODY_NAMED}
        for condition in clique.conditions(subject_id):
            if not holds(condition, state, roles):
                return False
        for condition in rule.when:
            if not holds(condition, state, roles):
                return False
        return True

    def failed_predicate(
        self,
        hyper_edge: HyperEdge,
        parsed: ParsedCommand,
        state: WorldState,
    ) -> str | None:
        """Return the first of :data:`PREDICATES` *parsed* fails, or ``None``.

        Rules (GDD 2.3, TDD 4.2):
        - **verb**: exact match.
        - **subject**: who the command is for: the active protagonist or, when
          somebody else was addressed, that one (E10).  ``"*"`` is anyone but
          the protagonist.  Reach is that of whoever acts.
        - **target**: ``None`` imposes no constraint.  A concrete target must
          resolve equal to the parsed target and be reachable (same anchor or
          inventory).  ``"*"`` matches any reachable parsed target.
        - **context** / **instrument**: a declared participant must be the
          one the command *names*, and be reachable (anchor or inventory).
          Merely carrying it is not enough.  ``"*"`` accepts any named,
          reachable entity.
        - **instrument_any**: the named instrument must be a portable item
          in the subject's inventory.
        - **instrument_not**: fails only when the command names it.
        - **flag**: must be ``True``.
        - **flag_not**: must be ``False`` or absent.
        - **component**: target entity ``components[key] == value``.
        - **when**: every condition of the edge must hold.
        """
        clique = hyper_edge.clique

        # --- verb -------------------------------------------------------
        if clique.verb != parsed.verb:
            return "verb"

        # --- resolve subject --------------------------------------------
        declared = clique.subject
        if declared is None and clique.verb == TICK:
            declared = PLAYER
        subject_id = self.resolve_special_values(declared, state)
        if clique.verb != TICK:
            hero = state.active_protagonist_id
            addressed = parsed.subject or hero
            if any(p.role == "subject" for p in parsed.problems):
                return "subject"  # whoever was addressed is not here
            if subject_id == "*" and addressed != hero:
                subject_id = addressed
            if subject_id != addressed:
                return "subject"  # each one obeys their own rules
        assert subject_id is not None  # nobody named is somebody by now

        # --- subject check ----------------------------------------------
        try:
            subject = state.get_entity(subject_id)
        except KeyError:
            return "subject"
        if clique.verb == TICK:
            return None if self.tick_applies(hyper_edge, state) else (
                "subject" if subject.spatial_anchor is None else "not_now"
            )

        # --- target -----------------------------------------------------
        # resolved_target_id is the entity the clique matched; the component
        # predicate below reuses it.
        resolved_target_id: str | None = None
        clique_target = clique.target
        missing = {
            p.role for p in parsed.problems if p.code == "not_in_scope"
        }
        unplaced = {p.role for p in parsed.problems if p.nobody}

        if clique_target is None:
            # No target constraint: a command with or without a target matches.
            pass
        elif clique_target == NOBODY:
            if parsed.target is not None:
                return _unmet("target", parsed.target)
        elif clique_target == EVERYTHING:
            if parsed.target != EVERYTHING:
                return _unmet("target", parsed.target)
        elif clique_target == ABSENT:
            if "target" not in missing or self.named_passage(
                parsed, subject.spatial_anchor, state
            ):
                return _unmet("target", parsed.target)
        elif clique_target == NUMBER:
            if number_said(parsed, "target") is None:
                return _unmet("target", parsed.target)
        elif clique_target == PASSAGE:
            if self.named_passage(parsed, subject.spatial_anchor, state) is None:
                return _unmet("target", parsed.target)
        elif "target" in unplaced:
            return "wrong_target"
        elif clique_target == "*":
            # Wildcard: the parsed target must exist and be reachable.
            if parsed.target is None:
                return _unmet("target", parsed.target)
            wildcard_id = self.resolve_special_values(parsed.target, state)
            if wildcard_id is None or not state.entity_exists(wildcard_id):
                return _unmet("target", parsed.target)
            if not _is_in_anchor_or_inventory(
                wildcard_id,
                subject_id,
                subject.spatial_anchor or "",
                state,
            ):
                return _unmet("target", parsed.target)
            resolved_target_id = wildcard_id
        else:
            # Concrete target: both clique.target and parsed.target must
            # resolve to the same entity, which must be reachable.
            expected_id = self.resolve_special_values(clique_target, state)
            parsed_id = self.resolve_special_values(parsed.target, state)
            if parsed_id is None or parsed_id != expected_id:
                return _unmet("target", parsed.target)
            try:
                state.get_entity(parsed_id)
            except KeyError:
                return _unmet("target", parsed.target)
            if not _is_in_anchor_or_inventory(
                parsed_id,
                subject_id,
                subject.spatial_anchor or "",
                state,
            ):
                return _unmet("target", parsed.target)
            resolved_target_id = parsed_id

        # --- context ----------------------------------------------------
        if clique.context == ABSENT:
            if "context" not in missing:
                return _unmet("context", parsed.context)
        elif clique.context == NUMBER:
            if number_said(parsed, "context") is None:
                return _unmet("context", parsed.context)
        elif clique.context is not None and (
            "context" in unplaced
            or not self._names_participant(
                clique.context, parsed.context, subject_id, state
            )
        ):
            return _unmet("context", parsed.context)

        # --- instrument -------------------------------------------------
        if clique.instrument == ABSENT:
            if "instrument" not in missing:
                return _unmet("instrument", parsed.instrument)
        elif clique.instrument == NUMBER:
            if number_said(parsed, "instrument") is None:
                return _unmet("instrument", parsed.instrument)
        elif "instrument" in unplaced and (
            clique.instrument_any or clique.instrument is not None
        ):
            return "wrong_instrument"
        elif clique.instrument_any:
            # 'portable' defaults to True per GDD 2.3 (same default as the
            # TRANSFER operator).
            carried = {
                e.entity_id: e for e in state.within_reach(subject_id)
            }
            named = carried.get(parsed.instrument or "")
            if named is None or not named.components.get("portable", True):
                return _unmet("instrument", parsed.instrument)
            if clique.instrument not in (None, "*", named.entity_id):
                return _unmet("instrument", parsed.instrument)
        elif clique.instrument is not None and not self._names_participant(
            clique.instrument, parsed.instrument, subject_id, state
        ):
            return _unmet("instrument", parsed.instrument)

        # --- instrument_not --------------------------------------------
        if (
            clique.instrument_not is not None
            and parsed.instrument == clique.instrument_not
        ):
            return "wrong_instrument"

        # --- state ------------------------------------------------------
        roles = {
            SUBJECT: subject_id,
            ANCHOR: subject.spatial_anchor,
            TARGET: resolved_target_id,
        }
        for role, name in ((CONTEXT, "context"), (INSTRUMENT, "instrument")):
            roles[role] = (
                None if name in unplaced
                else self.resolve_special_values(getattr(parsed, name), state)
            )
        if not all_hold(
            (*clique.conditions(subject_id), *hyper_edge.when), state, roles
        ):
            return "not_now"
        return None

    def answer_to_anything(
        self, parsed: ParsedCommand, state: WorldState
    ) -> HyperEdge | None:
        """Return the first ``@any`` rule *parsed* satisfies (rule E9).

        One without target answers even what is not understood.  Saying
        nothing is no order.
        """
        problems = {problem.code for problem in parsed.problems}
        if "empty" in problems:
            return None
        whatever = replace(parsed, verb=ANY)
        for rule in self._hyper_edges.get(ANY, []):
            understood = "unknown_verb" not in problems
            if (understood or rule.clique.target is None) and (
                self.validate_clique(rule, whatever, state)
            ):
                return rule
        return None

    def available_actions(self, state: WorldState) -> list[Affordance]:
        """Return every action a command of the active protagonist would fire.

        Read-only.  Each combination of participants appears once, with the
        action that answers it; whether its operators then succeed is not
        checked.  Passages to cross are not actions: see
        :meth:`get_visible_edges`.
        """
        hero = state.entities.get(state.active_protagonist_id)
        if hero is None or hero.spatial_anchor is None:
            return []
        found: dict[tuple[str | None, ...], Affordance] = {}
        for verb in sorted(self._hyper_edges):
            if verb.startswith(RULE_MARK):
                continue
            edges = self.get_hyper_edges_for_verb(verb)
            for index, edge in enumerate(edges):
                for named in self._bindings(edge.clique, hero, state):
                    key = (verb, *named)
                    command = ParsedCommand(hero.entity_id, verb, *named)
                    if key in found or not self.validate_clique(
                        edge, command, state
                    ):
                        continue
                    # One that goes first may accept the same command.
                    answers = next(
                        first for first in edges[:index + 1]
                        if self.validate_clique(first, command, state)
                    )
                    rule = self.answer_to_anything(command, state)
                    if rule is not None and rule.priority > answers.priority:
                        continue
                    found[key] = Affordance(answers.hyper_edge_id, verb, *named)
        return list(found.values())

    def _bindings(
        self, clique: Clique, hero: Entity, state: WorldState
    ) -> Iterator[tuple[str | None, str | None, str | None]]:
        """Yield the target, context and instrument that could fill *clique*."""
        held = sorted(
            e.entity_id for e in state.within_reach(hero.entity_id)
        )
        around = sorted(
            e.entity_id
            for e in state.seen_around(hero.spatial_anchor or "")
            if e.entity_id != hero.entity_id
        )

        def options(declared: str | None) -> list[str | None]:
            if declared is None or declared == NOBODY:
                return [None]
            if declared in (ABSENT, NUMBER):
                return []  # nothing in reach fills it
            if declared == "*":
                return [*around, *held]
            if declared == PASSAGE:
                visible = self.get_visible_edges(hero.spatial_anchor or "", state)
                return sorted({edge.passage_name for edge in visible})
            return [self.resolve_special_values(declared, state)]

        instrument = clique.instrument
        if clique.instrument_any and instrument is None:
            instrument = "*"
        return itertools.product(
            options(clique.target), options(clique.context), options(instrument)
        )

    def closest_failure(
        self,
        candidates: Iterable[HyperEdge],
        parsed: ParsedCommand,
        state: WorldState,
    ) -> str | None:
        """Return what failed in the candidate that came closest to firing.

        The closest is the one whose first failure comes latest in
        :data:`PREDICATES`; none of *candidates* satisfies *parsed*.
        """
        failures = [
            failed
            for candidate in candidates
            if (failed := self.failed_predicate(candidate, parsed, state))
        ]
        return max(failures, key=PREDICATES.index, default=None)

    def _names_participant(
        self,
        declared: str,
        named: str | None,
        subject_id: str,
        state: WorldState,
    ) -> bool:
        """Return True when the command names the *declared* participant.

        The named entity must also exist and be reachable by the subject.
        ``"@none"`` is satisfied only when the command names nobody.
        """
        if declared == NOBODY:
            return named is None
        named_id = self.resolve_special_values(named, state)
        if named_id is None or not state.entity_exists(named_id):
            return False
        expected_id = self.resolve_special_values(declared, state)
        if expected_id != "*" and named_id != expected_id:
            return False
        anchor_id = state.get_entity(subject_id).spatial_anchor or ""
        return _is_in_anchor_or_inventory(
            named_id, subject_id, anchor_id, state
        )

    def named_passage(
        self, parsed: ParsedCommand, anchor_id: str | None, state: WorldState
    ) -> MacroEdge | None:
        """Return the visible passage the command's target names, if any."""
        if parsed.target is None or anchor_id is None:
            return None
        return self.get_macro_edge_by_passage_name(
            anchor_id, parsed.target, state
        )

    def is_closed(self, edge: MacroEdge, state: WorldState) -> bool:
        """Return True while *edge* still waits for its text to be said."""
        return (
            edge.requires_text is not None
            and not edge.open
            and edge.macro_edge_id not in state.opened_passages
        )

    def try_text(
        self, edge: MacroEdge, state: WorldState, text: str | None
    ) -> MacroGateResult:
        """Evaluate only the text gate of *edge*: can it be opened?

        Pure query: ``opens`` lists the passages the caller must open.
        """
        if not self.is_closed(edge, state):
            # Closed but not locked: whoever tries it opens it.
            shut = (
                not edge.open
                and edge.macro_edge_id not in state.opened_passages
            )
            return MacroGateResult(
                True,
                False,
                "",
                {"passage_name": edge.passage_name},
                self._same_passage_ids(edge) if shut else (),
            )
        if text is not None and _normalize_text(text) == _normalize_text(
            str(edge.requires_text)
        ):
            return MacroGateResult(
                True,
                False,
                "",
                {"passage_name": edge.passage_name},
                self._same_passage_ids(edge),
            )
        return MacroGateResult(
            is_valid=False,
            is_fatal=edge.death_message is not None,
            gate_code="text_closed",
            data=_gate_data(
                passage_name=edge.passage_name,
                question=edge.question,
                required_text=edge.requires_text,
                said_text=text,
                death_message=edge.death_message,
            ),
        )

    def validate_macro_edge(
        self, edge: MacroEdge, state: WorldState, text: str | None = None
    ) -> MacroGateResult:
        """Evaluate *edge*'s gates against *state*.

        Returns a structured :class:`MacroGateResult` with ``is_valid``,
        ``is_fatal``, ``gate_code``, and ``data``.  The engine routes
        death-vs-block via ``is_fatal``; the narrator renders text from
        the flat ``gate_code`` and ``data`` fields.

        Gates are evaluated uniformly, in order: text gate, item gates,
        flag gates, then ``when``.  Semantics are decided by which predicates the
        world creator sets, never by a connection type name.

        A plain edge with no predicates is always passable.

        This is a pure query.  When the right text is said and every other
        gate passes, ``opens`` lists the passages the caller must open.
        """
        # Text gate: a closed edge unlocks when the player says the right text.
        text_gate = self.try_text(edge, state, text)
        if not text_gate.is_valid:
            return text_gate

        roles = {ANCHOR: edge.from_anchor}
        for gate_code, data, condition in edge.gates():
            if not holds(condition, state, roles):
                return MacroGateResult(
                    is_valid=False,
                    is_fatal=edge.death_message is not None,
                    gate_code=gate_code,
                    data=_gate_data(
                        passage_name=edge.passage_name,
                        death_message=edge.death_message,
                        refusal=edge.refusal,
                        **data,
                    ),
                )

        return MacroGateResult(
            is_valid=True,
            is_fatal=False,
            gate_code="",
            data={"passage_name": edge.passage_name},
            opens=text_gate.opens,
        )

    # -------------------------------------------------------------------
    # Special values
    # -------------------------------------------------------------------

    def resolve_special_values(
        self, clique_value: str | None, state: WorldState
    ) -> str | None:
        """Resolve special clique placeholders.

        - ``"player"`` → ``state.active_protagonist_id``
        - ``"*"`` → returned as ``"*"`` (wildcard)
        - Everything else → returned as-is (including ``None``).
        """
        if clique_value is None:
            return None
        if clique_value == "player":
            return state.active_protagonist_id
        if clique_value == "*":
            return "*"
        return clique_value

    def resolve_target_id(
        self, clique_target: str | None, parsed: ParsedCommand, state: WorldState
    ) -> str | None:
        """Resolve the entity the clique matched for *parsed*.

        Returns the concrete entity id the parsed target resolves to, or
        ``None`` when there is no resolvable target.  Used by wildcard
        operators (``entity: "*"``) so a generic edge can act on the
        specific item the player named.
        """
        if clique_target in (None, NOBODY, EVERYTHING, PASSAGE, ABSENT, NUMBER):
            return None
        if clique_target == "*":
            if parsed.target is None:
                return None
            return self.resolve_special_values(parsed.target, state)
        return self.resolve_special_values(clique_target, state)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _gate_data(**kwargs: object) -> dict[str, object]:
    """Build the ``data`` dict for a :class:`MacroGateResult`.

    Only non-``None`` values are included so the dict is always minimal.
    ``passage_name`` is always present.
    """
    return {k: v for k, v in kwargs.items() if v is not None}


def _normalize_text(s: str) -> str:
    """Lowercase and strip diacritics for requires_text comparison.

    Mirrors the parser's normalisation (NFKD + strip combining marks) so
    YAML requires_text values that keep tildes match normalised player
    input (á→a, é→e, í→i, ó→o, ú→u, ü→u, ñ→n).
    """
    text = unicodedata.normalize("NFKD", s.strip().lower())
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def _passage_words(name: str) -> list[str]:
    """Split a passage name into comparable words (``_`` is a space)."""
    return _normalize_text(name.replace("_", " ")).split()


def number_said(parsed: ParsedCommand, role: str) -> int | None:
    """Return the number the command says for *role*, if it says one.

    A thing in reach that is called like the number is that thing.
    """
    for problem in parsed.problems:
        if (
            problem.role == role
            and problem.code == "not_in_scope"
            and problem.phrase.isdecimal()
        ):
            return int(problem.phrase)
    return None


def _how_specific(value: str | None) -> int:
    """Rank what a rule asks of one participant."""
    if value is None:
        return 0
    if value == "*":
        return 1
    return 2 if value in (NOBODY, EVERYTHING, PASSAGE, ABSENT) else 3


def rule_order(edge: HyperEdge) -> tuple[int, ...]:
    """Return the sort key of *edge*: the greatest goes first.

    tdd.md §4.2, rule E5: the priority its author gave, then whether it is
    for somebody in particular, how much it asks of the target, the instrument and the context, then how many
    conditions it has.
    """
    clique = edge.clique
    instrument = _how_specific(clique.instrument)
    if clique.instrument_any or clique.instrument_not is not None:
        instrument = max(instrument, 1)
    return (
        edge.priority,
        int(clique.subject != "*"),
        _how_specific(clique.target),
        instrument,
        _how_specific(clique.context),
        sum(1 for _ in clique.conditions("")) + len(edge.when),
    )


def order_conflict(a: HyperEdge, b: HyperEdge, tied: bool = False) -> bool:
    """Return True when nothing decides which of two edges goes first.

    They tie in :func:`rule_order`, share verb and target, and some command
    could match both: neither demands a different concrete participant or
    place, nor has a condition that excludes one of the other.  *tied* says
    the caller already knows their order is the same.
    """
    if a.clique.verb == TICK:
        return False  # they all run
    subjects = (a.clique.subject, b.clique.subject)
    if None not in subjects and subjects[0] != subjects[1]:
        return False
    if (a.clique.verb, a.clique.target) != (
        b.clique.verb,
        b.clique.target,
    ) or not (tied or rule_order(a) == rule_order(b)):
        return False
    for field_name in ("context", "instrument", "location"):
        x = getattr(a.clique, field_name)
        y = getattr(b.clique, field_name)
        if None not in (x, y) and "*" not in (x, y) and x != y:
            return False
    return not any(
        exclude_each_other(x, y)
        for x in (*a.clique.conditions(""), *a.when)
        for y in (*b.clique.conditions(""), *b.when)
    )


def _unmet(role: str, named: str | None) -> str:
    """Name the failure of *role*: nobody was named, or the wrong one."""
    return f"needs_{role}" if named is None else f"wrong_{role}"


def _is_in_anchor_or_inventory(
    entity_id: str,
    protagonist_id: str,
    protagonist_anchor: str,
    state: WorldState,
) -> bool:
    """Return True if *entity_id* is in the protagonist's anchor or inventory,
    or inside something there that lets reach inside.  In the dark, only
    what they carry.

    Also True when the entity **is** the current anchor (``entity_id ==
    protagonist_anchor``).
    """
    # Entity IS the anchor the protagonist is in
    if entity_id == protagonist_anchor:
        return True
    return any(
        entity_id == e.entity_id
        for e in (
            *state.seen_around(protagonist_anchor),
            *state.within_reach(protagonist_id),
        )
    )

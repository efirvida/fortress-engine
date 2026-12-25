"""TurnOrchestrator — coordinate a single protagonist turn from input to resolution.

Follows turn-orchestrator spec, event-system spec §5, and tdd.md §4.1.

The orchestrator is the SINGLE emitter of state-change EngineEvents derived from
OperatorResult.events_payload.  Operators remain pure and bus-free.

Entity-agnostic: never validates entity types.  player_controlled_entities is
always a list — no singleton assumptions.
"""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from fortress_engine.entities.entity import Entity, ParsedCommand
from fortress_engine.engine.conditions import (
    ANCHOR,
    CONTEXT,
    INSTRUMENT,
    NUMBER,
    SUBJECT,
    SUBJECT_ANCHOR,
    TARGET,
    all_hold,
)
from fortress_engine.engine.graph import (
    EVERYTHING,
    HyperEdge,
    MacroEdge,
    MacroGateResult,
    EACH,
    LISTING,
    PASSAGE,
    RULE_MARK,
    TICK,
    number_said,
)
from fortress_engine.engine.operators import (
    bind_number,
    bind_roles,
    OperatorResult,
    execute_operator_sequence,
)
from fortress_engine.engine.perception import REMEMBERED_TEXTS, perceive
from fortress_engine.engine.state import WorldState
from fortress_engine.entities.components import WEIGHT, inventory_capacity
from fortress_engine.events.event_bus import EventBus
from fortress_engine.events.event_types import (
    SYSTEM_MESSAGE,
    ACTION_ATTEMPTED,
    ACTION_OUTPUT,
    ACTION_RESOLVED,
    ENTITY_ENTERED,
    ENTITY_TELEPORTED,
    EPISODE_COMPLETED,
    ERROR_OUTPUT,
    FLAG_SET,
    GAME_COMPLETED,
    GAME_LOADED,
    GAME_OVER,
    GAME_SAVED,
    HINT_GIVEN,
    INPUT_RECEIVED,
    INVENTORY_LISTED,
    PASSAGE_OPENED,
    PROGRESS_SHOWN,
    PROTAGONISTS_LISTED,
    PROTAGONIST_SWITCHED,
    SAVES_LISTED,
    TEXT_SPOKEN,
    TURN_STARTED,
    TURN_ENDED,
    TURN_UNDONE,
    EngineEvent,
)
from fortress_engine.persistence.repository import (
    IncompatibleSaveError,
    RepositoryError,
)

if TYPE_CHECKING:
    from fortress_engine.engine.goal_evaluator import GoalEvaluator
    from fortress_engine.engine.graph import DualGraphEngine
    from fortress_engine.engine.episode_manager import EpisodeManager
    from fortress_engine.plugins.parser_interface import ParserInterface
    from fortress_engine.plugins.narrator_interface import NarratorInterface
    from fortress_engine.persistence.event_log import EventSourcingSaveSystem
    from fortress_engine.entities.loader import Vocabulary


# ---------------------------------------------------------------------------
# Token constants for operator state-change event type keys
# ---------------------------------------------------------------------------

_OP_PAYLOAD_TO_EVENT: dict[str, str] = {
    "TRANSFER": "entity_transferred",
    "TRANSFORM": "entity_transformed",
    "COMBINE": "entity_combined",
    "FLAG": "flag_set",
    "TELEPORT": "entity_teleported",
}


# ---------------------------------------------------------------------------
# System command patterns (case-insensitive, stripped)
# ---------------------------------------------------------------------------

DEFAULT_MOVEMENT_VERBS: frozenset[str] = frozenset({"ir", "abrir"})
DEFAULT_SYSTEM_COMMANDS: dict[str, list[str]] = {
    "save":   ["guardar", "save"],
    "load":   ["cargar", "load"],
    "quit":   ["terminar", "abandonar", "quit"],
    "wait":   ["esperar", "wait"],
    "group":  ["grupo", "group"],
    "switch": ["cambiar a"],   # prefix command
    "inventory": ["inventario", "inventory"],
    "undo":   ["deshacer", "undo"],
    "hint":   ["pista", "hint"],
    "saves":  ["partidas", "saves"],
    "progress": [],   # only for the worlds that name it
}


def _parse_save_slot(
    raw_lower: str,
    surfaces: set[str] | None = None,
) -> str | None:
    """Extract a valid save-slot name from a lowercased command string.

    Returns:
        ``"1"`` (also when no slot is named), ``"2"`` or
        ``"3"``; ``None`` for anything else.
    """
    # Build the set of prefix surfaces to try.
    prefixes = surfaces or {"guardar", "cargar", "save", "load"}
    # Sort longest-first to avoid partial prefix matches.
    sorted_prefixes = sorted(prefixes, key=len, reverse=True)
    for prefix in sorted_prefixes:
        if raw_lower.startswith(prefix):
            rest = raw_lower[len(prefix):].strip()
            if not rest:
                return "1"  # bare command → default slot
            try:
                num = int(rest)
            except ValueError:
                return None
            if 1 <= num <= 3:
                return str(num)
            return None  # out of range
    return "1"  # pragma: no cover — only called for save/load commands


@dataclass(frozen=True)
class _Moment:
    """The game right before a turn, to be able to come back."""

    command: str
    state: dict[str, Any]
    graph: DualGraphEngine
    goal_evaluator: GoalEvaluator
    bookmark: tuple[int | None, list[EngineEvent]] | None


class TurnOrchestrator:
    """Synchronous turn loop: parse → validate → execute → emit → evaluate."""

    def __init__(
        self,
        state: WorldState,
        graph: DualGraphEngine,
        event_bus: EventBus,
        parser: ParserInterface,
        narrator: NarratorInterface,
        goal_evaluator: GoalEvaluator,
        episode_manager: EpisodeManager,
        save_system: EventSourcingSaveSystem | None = None,
        vocabulary: "Vocabulary | None" = None,
        world_id: str = "",
        defeat_flag: str = "player_dead",
        undo_levels: int = 10,
    ) -> None:
        self._state = state
        self._episode_manager = episode_manager
        self._graph = graph
        self._event_bus = event_bus
        self._parser = parser
        self._narrator = narrator
        self._goal_evaluator = goal_evaluator
        self._save_system = save_system
        self._vocabulary = vocabulary
        self._world_id = world_id
        # The single representation of defeat (tdd.md §4.1, rule T4).
        self._defeat_flag = defeat_flag
        # The ambiguous command the next input may clear up (tdd.md §3.7).
        # With the names to choose from, by the value each one stands for.
        self._question: tuple[ParsedCommand, dict[str, str]] | None = None
        # The order a rule asked to complete, and the words that go between.
        self._unfinished: tuple[str, str] | None = None
        self._then = ""
        # The last order given, to repeat it, and the last thing named by one:
        # what a pronoun stands for.  Like the question, they are not saved.
        self._last_order: str | None = None
        self._mentioned: str | None = None
        # Which of several things the turn is about right now.
        self._about: str | None = None
        self._said = ""  # the order as typed
        # True once the turn failed or ended the game.
        self._interrupted = False
        # What the player read last; whoever shows the texts notes them here.
        self.recent: deque[str] = deque(maxlen=REMEMBERED_TEXTS)
        # How many turns can be undone; 0 takes the command away.
        self.undo_levels = undo_levels
        self._past: list[_Moment] = []
        # How many texts of each hint were given, by episode and position.
        self._hints_given: dict[tuple[str, int], int] = {}

    # ------------------------------------------------------------------
    # Vocabulary accessors
    # ------------------------------------------------------------------

    def _movement_verbs(self) -> frozenset[str]:
        """Return movement verb set from vocabulary or default."""
        if self._vocabulary is None or not self._vocabulary.movement_verbs:
            return DEFAULT_MOVEMENT_VERBS
        return frozenset(self._vocabulary.movement_verbs)

    def _opening_verbs(self) -> frozenset[str]:
        """Return the verbs that open a passage without crossing it."""
        if self._vocabulary is None:
            return frozenset()
        return frozenset(self._vocabulary.opening_verbs)

    def _system_commands(self) -> dict[str, list[str]]:
        """Return system command surface map from vocabulary or default."""
        result: dict[str, list[str]] = {}
        if self._vocabulary is not None:
            result = dict(self._vocabulary.system_commands)
        # Ensure all canonical kinds are present (fill from defaults)
        for kind, surfaces in DEFAULT_SYSTEM_COMMANDS.items():
            if kind not in result:
                result[kind] = list(surfaces)
        if not self.undo_levels:
            del result["undo"]
        if not self._episode_manager.has_hints:
            del result["hint"]
        return result

    def names_command(self, kind: str) -> bool:
        """Tell whether the world chooses the words of a system command."""
        return (
            self._vocabulary is not None
            and kind in self._vocabulary.system_commands
        )

    def offer_undo(self) -> None:
        """Tell the player which word goes back one turn, if there is one."""
        for word in self._system_commands()["undo"][:1]:
            self.tell("undo_offered", undo=word.upper())

    def tell(self, code: str, **data: object) -> None:
        """Say something that is not part of the game (13-event-system.md)."""
        self._emit(SYSTEM_MESSAGE, {"code": code, "data": data})

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    @property
    def _graph(self) -> DualGraphEngine:
        """The graph in play, which the episode manager keeps."""
        return self._episode_manager.graph  # type: ignore[return-value]

    @_graph.setter
    def _graph(self, graph: DualGraphEngine) -> None:
        self._episode_manager.graph = graph

    def execute_turn(self, raw_text: str) -> None:
        """Run a turn for each order of *raw_text*, until one goes wrong."""
        for order in self._orders(raw_text):
            more: str | None = order
            while more is not None:
                self._then, self._interrupted = "", False
                self._take_turn(more)
                if self._interrupted:
                    return
                more = self._then or None

    def _orders(self, raw_text: str) -> Iterator[str]:
        """Yield the orders of *raw_text*, as the vocabulary splits them.

        One that only asks to repeat is the last one given again.
        """
        words = self._vocabulary
        orders = [raw_text]
        if words is not None and words.order_separators:
            splits = "|".join(
                rf"\b{re.escape(word)}\b" if word.isalnum() else re.escape(word)
                for word in words.order_separators
            )
            parts = re.split(splits, raw_text, flags=re.IGNORECASE)
            orders = [part for part in parts if part.strip()] or orders
        repeats = {w.lower() for w in words.repeat_words} if words else set()
        for order in orders:
            if order.strip().lower() in repeats:
                order = self._last_order or order
            else:
                self._last_order = order
            yield order

    def _take_turn(self, raw_text: str) -> None:
        """Run one turn, remembering how to undo it if it changed anything."""
        if (
            not self.undo_levels
            or self._detect_system_command(raw_text) in ("undo", "load")
        ):
            self._run_turn(raw_text)
            return
        before = _Moment(
            raw_text.strip(),
            self._state.to_dict(),
            self._graph,
            self._goal_evaluator,
            self._save_system.bookmark() if self._save_system else None,
        )
        self._run_turn(raw_text)
        after = self._state.to_dict()
        if after | {"turn_number": 0} != before.state | {"turn_number": 0}:
            self._past.append(before)
            del self._past[:-self.undo_levels]

    @property
    def can_undo(self) -> bool:
        """Tell whether there is a turn to undo."""
        return bool(self._past)

    def undo(self) -> bool:
        """Go back to before the last turn that changed anything."""
        state = self._state
        if not self._past:
            self._emit(
                ERROR_OUTPUT,
                {
                    "error_code": "nothing_to_undo",
                    "data": {},
                    "protagonist_id": state.active_protagonist_id,
                },
            )
            return False
        moment = self._past.pop()
        was = self._whereabouts()
        state.replace_with(WorldState.from_dict(moment.state))
        self._graph = moment.graph
        self._goal_evaluator = moment.goal_evaluator
        if self._save_system is not None and moment.bookmark is not None:
            self._save_system.go_back(moment.bookmark)
        self._emit(
            TURN_UNDONE,
            {"command": moment.command, "turn_number": state.turn_number},
        )
        if self._whereabouts() != was:
            self._show_where()
        return True

    def _whereabouts(self) -> tuple[str, str | None]:
        """Return who the player controls and where they are."""
        hero = self._state.active_protagonist_id
        return hero, self._state.get_entity(hero).spatial_anchor

    def _run_turn(self, raw_text: str) -> None:
        """Run one complete turn cycle (14 steps)."""
        state = self._state
        protagonists = state.player_controlled_entities
        protagonist_id = state.active_protagonist_id
        question, self._question = self._question, None
        unfinished, self._unfinished = self._unfinished, None

        # 1. Emit turn_started.
        self._emit(
            TURN_STARTED,
            {
                "turn_number": state.turn_number,
                "active_protagonist_id": protagonist_id,
            },
        )

        # 2. Check for system commands (intercepted before normal parsing).
        system_kind = self._detect_system_command(raw_text)
        if system_kind is not None:
            self._handle_system_command(raw_text, system_kind, protagonist_id)
            return

        # Defeat is terminal: a dead protagonist's commands do nothing.
        if state.get_flag(self._defeat_flag):
            self._emit_player_death()
            self._end_turn(actions_resolved=0)
            return

        # 3. Parse input.
        # Plugin error isolation (tdd.md §9.3): a throwing parser must not
        # take down the engine.  The failure is surfaced as a structured
        # error_output; the traceback goes to stderr in debug mode only.
        try:
            parsed = self._parse(raw_text, question)
            if unfinished is not None and _is_no_order(parsed):
                order, link = unfinished
                answer = raw_text.split()
                if link and answer[:1] != [link]:
                    answer = [link, *answer]
                raw_text = " ".join([order, *answer])
                parsed = self._parse(raw_text, None)
        except Exception:
            self._emit(
                ERROR_OUTPUT,
                {
                    "error_code": "parser_error",
                    "data": {},
                    "protagonist_id": protagonist_id,
                },
            )
            if __debug__:
                import traceback

                traceback.print_exc()
            self._end_turn(actions_resolved=0)
            return

        self._said = " ".join(raw_text.split())
        self._then = parsed.then

        # 4. Emit input_received.
        self._emit(
            INPUT_RECEIVED,
            {"raw_text": raw_text, "protagonist_id": protagonist_id},
        )

        # 5. Get the episode's candidate hyper edges for the verb.
        anchor_id = state.get_entity(protagonist_id).spatial_anchor
        # Unreachable in normal gameplay — protagonist always has a
        # spatial_anchor after episode loading.
        if anchor_id is None:  # pragma: no cover
            anchor_id = ""

        # Passages open and are crossed for who gives the order.  Whoever else
        # is told to has rules for it (E10).
        own = parsed.subject in (None, protagonist_id) and all(
            problem.role != "subject" for problem in parsed.problems
        )

        # The answer to a closed passage is spoken text or, when the player
        # says "open X with Y", whatever Y is.
        said = parsed.text
        if said is None:
            said = parsed.words.get("instrument", parsed.instrument)
        if own and parsed.verb in self._opening_verbs():
            if said is not None:
                self._emit(
                    TEXT_SPOKEN,
                    {"text": said, "protagonist_id": protagonist_id},
                )
            passage = self._graph.named_passage(parsed, anchor_id, state)
            if passage is not None:
                self._handle_opening(passage, protagonist_id, said, parsed)
                return

        # Check for movement: a movement verb whose target matches a
        # passage name.  A rule about the passage answers before it is
        # crossed (E12).
        movement_edge = (
            self._resolve_movement(parsed, anchor_id)
            if own and not self._stopped(parsed) else None
        )
        if movement_edge is not None:
            # _handle_movement closes the turn itself on every path.
            self._handle_movement(
                movement_edge, protagonist_id, anchor_id, said, parsed
            )
            return

        # 6-11. Act: on one thing or, one by one, on each of several.
        # A rule for whatever is said answers once, however much is named.
        whatever = self._graph.answer_to_anything(parsed, state)
        if whatever is not None and whatever.clique.target is None:
            parsed = replace(parsed, others=())
            commands = [parsed]
        else:
            commands = self._one_by_one(parsed)
        results: list[bool | None] = []
        for command in commands:
            self._about = (
                self._name_of(command) if len(commands) > 1
                or command is not parsed else None
            )
            results.append(self._act(command, protagonist_id, anchor_id))
            if state.get_flag(self._defeat_flag):
                break
        self._about = None
        if parsed.problems or self._unfinished is not None:
            self._interrupted = True  # whatever was answered, it was not done
        resolved = [passes for passes in results if passes is not None]
        if not resolved:
            self._end_turn(actions_resolved=0)
            return

        # 12-14. Rules of the turn, goal, defeat, turn_ended.
        self._finish_action(
            turns=max(resolved), actions_resolved=len(resolved)
        )

    def _one_by_one(self, parsed: ParsedCommand) -> list[ParsedCommand]:
        """Return a command for each thing *parsed* is about.

        «Everything» is a single command, unless the world has rules of
        ``@each <verb>``: then it is each thing in reach they accept, the
        last to move first.
        """
        if parsed.target != EVERYTHING:
            return [replace(parsed, others=()), *parsed.others] if (
                parsed.others
            ) else [parsed]
        state = self._state
        if any(p.role == "subject" for p in parsed.problems):
            return [parsed]
        hero = state.get_entity(parsed.subject or state.active_protagonist_id)
        choosing = EACH + parsed.verb
        rules = self._graph.get_hyper_edges_for_verb(choosing)
        reach = [
            thing.entity_id
            for thing in (
                *state.seen_around(hero.spatial_anchor or ""),
                *state.within_reach(hero.entity_id),
            )
            if rules and thing.entity_id not in (
                *state.player_controlled_entities, *parsed.spared
            )
        ]
        reach.sort(key=lambda thing: (
            -state.arrivals.index(thing) if thing in state.arrivals else 1
        ))
        each = [
            replace(parsed, target=thing, words={
                **parsed.words, "target": state.get_entity(thing).name,
            })
            for thing in reach
        ]
        return [
            command for command in each
            if any(
                self._validate_clique(r, replace(command, verb=choosing), state)
                for r in rules
            )
        ] or [parsed]

    def _name_of(self, command: ParsedCommand) -> str:
        """Return the name of what *command* is about, or what was said."""
        thing = self._state.entities.get(command.target or "")
        return thing.name if thing else command.words["target"]

    def _act(
        self, parsed: ParsedCommand, protagonist_id: str, anchor_id: str
    ) -> int | None:
        """Run the action that answers *parsed* (steps 6 to 11).

        Returns whether time passes, or ``None`` when nothing answered.
        """
        state = self._state
        candidates = (
            self._graph.get_hyper_edges_for_verb(parsed.verb)
            if not parsed.verb.startswith(RULE_MARK)
            else []  # typing one does not make its rules run
        )

        # 6. Validate clique for each candidate (priority desc).
        selected: HyperEdge | None = None
        for he in candidates:  # pragma: no branch — loop back-edge not taken when one candidate matches
            if self._validate_clique(he, parsed, state):
                selected = he
                break
        whatever = self._graph.answer_to_anything(parsed, state)
        if whatever is not None and (
            selected is None or whatever.priority > selected.priority
        ):
            selected = whatever

        # 7. No clique → error_output.
        if selected is None:
            self._explain_no_action(
                parsed, candidates, protagonist_id, anchor_id
            )
            return None

        # 8. Emit action_attempted.
        self._emit(
            ACTION_ATTEMPTED,
            {
                "hyper_edge_id": selected.hyper_edge_id,
                "clique": {
                    "subject": selected.clique.subject,
                    "verb": selected.clique.verb,
                    "target": selected.clique.target,
                    "instrument": selected.clique.instrument,
                    "context": selected.clique.context,
                },
                "protagonist_id": protagonist_id,
            },
        )

        # 9. Execute operators.  Bind wildcard operators to the resolved
        # target so generic edges (e.g. ``dejar <item>``) act on the
        # specific item the player named.
        resolved_target = self._graph.resolve_target_id(
            selected.clique.target, parsed, self._state
        )
        ops_executed = self._execute_operators(
            selected.operators,
            protagonist_id,
            resolved_target,
            parsed.context,
            parsed.instrument,
            refusal=selected.refusal and self._resolve_output(
                selected.refusal, resolved_target, parsed
            ),
            subject_id=parsed.subject,
            passage_to=self._way_named(selected, parsed),
            spared=parsed.spared,
            number=self._number_said(selected, parsed),
        )

        # 10. Emit action_output if the edge has output text.  A failed action
        # was already reported as an error: never narrate it as a success.
        # One whose lists had nothing to tell says nothing.
        text = (
            self._resolve_output(selected.output, resolved_target, parsed)
            if ops_executed is not None and selected.output
            else ""
        )
        if text:
            self._emit(
                ACTION_OUTPUT,
                {
                    "hyper_edge_id": selected.hyper_edge_id,
                    "text": text,
                    "protagonist_id": protagonist_id,
                },
            )

        if selected.asks is not None:
            self._unfinished = (self._said, selected.asks)

        # 11. Emit action_resolved.
        self._emit(
            ACTION_RESOLVED,
            {
                "hyper_edge_id": selected.hyper_edge_id,
                "operators_executed": ops_executed or [],
                "has_effects": bool(ops_executed),
                "protagonist_id": protagonist_id,
            },
        )

        if ops_executed is None and not selected.refusal:
            return 0
        return int(selected.time_passes)

    # ------------------------------------------------------------------
    # Private: validation
    # ------------------------------------------------------------------

    def _stopped(self, parsed: ParsedCommand) -> bool:
        """Whether a rule about the passage *parsed* names answers instead."""
        return parsed.verb in self._movement_verbs() and any(
            rule.clique.target == PASSAGE
            and self._validate_clique(rule, parsed, self._state)
            for rule in self._graph.get_hyper_edges_for_verb(parsed.verb)
        )

    def _way_named(
        self, selected: HyperEdge, parsed: ParsedCommand
    ) -> str | None:
        """Return where the passage *parsed* names leads, if it lets through."""
        if selected.clique.target != PASSAGE:
            return None
        who = parsed.subject or self._state.active_protagonist_id
        edge = self._graph.named_passage(
            parsed, self._state.get_entity(who).spatial_anchor, self._state
        )
        assert edge is not None  # the rule was chosen because it names one
        gate = self._graph.validate_macro_edge(edge, self._state)
        return edge.to_anchor if gate.is_valid else None

    def _validate_clique(
        self, hyper_edge: HyperEdge, parsed: ParsedCommand, state: WorldState
    ) -> bool:
        """Delegate to the graph engine's clique validator."""
        return self._graph.validate_clique(hyper_edge, parsed, state)

    @staticmethod
    def _number_said(edge: HyperEdge, parsed: ParsedCommand) -> int | None:
        """Return the number the command says where *edge* asks for one."""
        for role in ("target", "context", "instrument"):
            if getattr(edge.clique, role) == NUMBER:
                return number_said(parsed, role)
        return None

    # ------------------------------------------------------------------
    # Private: operator execution
    # ------------------------------------------------------------------

    def _execute_operators(
        self,
        operators: list[dict[str, object]],
        protagonist_id: str,
        resolved_target_id: str | None = None,
        context_id: str | None = None,
        instrument_id: str | None = None,
        report: bool = True,
        refusal: str | None = None,
        subject_id: str | None = None,
        passage_to: str | None = None,
        spared: tuple[str, ...] = (),
        number: int | None = None,
    ) -> list[str] | None:
        """Execute a list of operator dicts, all or nothing.

        On success emits one state-change event per operator and returns the
        executed operator types.  On failure the state is left untouched, a
        single error_output is emitted (unless *report* is false: the player
        did nothing wrong) and ``None`` is returned.  *refusal* is what is
        told then instead of the reason.

        A wildcard operator (``entity: "*"``) is bound to *resolved_target_id*
        so a generic edge (e.g. ``dejar <item>``) acts on the specific entity
        the player named; ``@target``, ``@context`` and ``@instrument`` stand
        for the things the command names, in any field that holds an entity;
        ``@subject`` for who acts and ``@passage`` for *passage_to*, where
        the passage it names leads; ``@number`` for the *number* it says.
        Everything leaves out what is *spared*.
        """
        named = {
            TARGET: resolved_target_id,
            CONTEXT: context_id,
            INSTRUMENT: instrument_id,
            SUBJECT: subject_id,
            PASSAGE: passage_to,
        }
        bound_ops: list[dict[str, object]] = []
        nothing_to_move = False
        for declared in operators:
            op = bind_number(bind_roles(declared, named), number)
            if op.get("entity") == EVERYTHING:
                expanded = [
                    one for one in self._expand_everything(op, protagonist_id)
                    if one["entity"] not in spared
                ]
                nothing_to_move = nothing_to_move or not expanded
                bound_ops.extend(expanded)
            else:
                bound_ops.append(
                    self._bind_wildcard_operator(op, resolved_target_id)
                )
        if nothing_to_move:
            results = [OperatorResult(success=False, code="nothing_to_move")]
        else:
            results = execute_operator_sequence(
                self._state, bound_ops, protagonist_id, self._graph
            )

        if results and not results[0].success:
            failure = results[0]
            if not report:
                return None
            self._emit(
                ERROR_OUTPUT,
                {
                    "error_code": "operator_failed",
                    "data": {
                        "op_code": failure.code,
                        **failure.data,
                        **({"refusal": refusal} if refusal else {}),
                    },
                    "protagonist_id": protagonist_id,
                },
            )
            return None

        ops_executed: list[str] = []
        for op, result in zip(bound_ops, results):
            op_type = str(op["type"])
            self._emit(
                _OP_PAYLOAD_TO_EVENT[op_type],
                {**(result.events_payload or {}), "hyper_edge_id": None},
            )
            ops_executed.append(op_type)
        return ops_executed

    def _expand_everything(
        self, op_data: dict[str, object], protagonist_id: str
    ) -> list[dict[str, object]]:
        """Return one operator per entity held by ``from_container``.

        ``entity: "@all"`` acts on everything in that container; the
        protagonists themselves are never part of it, nor is the thing
        everything goes into.
        """
        container = op_data.get("from_container")
        if container == "player":
            container = protagonist_id
        elif container == "@anchor":
            container = self._state.get_entity(protagonist_id).spatial_anchor
            if self._state.is_dark(container):
                return []
        return [
            {**op_data, "entity": entity.entity_id}
            for entity in self._state.get_entities_in_container(str(container))
            if entity.entity_id not in self._state.player_controlled_entities
            and entity.entity_id != op_data.get("to_container")
        ]

    def _bind_wildcard_operator(
        self,
        op_data: dict[str, object],
        resolved_target_id: str | None,
    ) -> dict[str, object]:
        """Return *op_data* with ``entity: "*"`` bound to the resolved target.

        A generic edge (``target: "*"``) can declare an operator with
        ``entity: "*"``; the engine substitutes the concrete entity the
        player named.  When no target resolved, the operator is returned
        unchanged and will fail with ``entity_not_found`` downstream.
        """
        if resolved_target_id is None:
            return op_data
        if op_data.get("entity") != "*":
            return op_data
        bound = dict(op_data)
        bound["entity"] = resolved_target_id
        return bound

    def _resolve_output(
        self,
        output: str,
        resolved_target_id: str | None,
        parsed: ParsedCommand,
        shown: frozenset[str] = frozenset(),
    ) -> str:
        """Resolve ``{placeholder}`` tokens in an edge's output text.

        Placeholders are resolved against the target entity's components
        (``{description}``, ``{weight}``, and any other component the world
        defines) plus the entity's ``name``, ``entity_id`` and ``type``.
        When the edge matched no target (e.g. a ``mirar``/look command with
        no object), placeholders resolve against the protagonist's current
        anchor (the room the player is standing in), so ``{description}``
        describes the room.  A target that names a passage resolves
        ``{name}`` and ``{description}`` against it.  ``{said_target}`` is
        the target as the player said it, like ``{said_instrument}``,
        ``{said_context}`` and ``{said_subject}``, and ``{said}`` the whole order, ``{last_word}`` its
        last word; ``{contents}`` and ``{contents_lines}`` list what
        is in sight, and ``{inside}`` what the target holds; ``{contents:@verb}``,
        ``{inside:@verb}`` and ``{carried:@verb}``, what the protagonist
        carries, let the rules of that verb present each thing (see
        :meth:`_present`), with ``|newest`` the last to move first.
        A name in capitals gives its text in capitals, and
        ``{flag:name}`` the value of a
        flag, 0 when it is not set.  Unknown placeholders are left untouched.

        This is a GENERIC mechanism — the engine does not know what ``mirar``
        or ``ver`` mean; it merely substitutes component values that the
        world author references.
        """
        if "{" not in output:
            return output
        target = None
        if resolved_target_id is not None:
            try:
                target = self._state.get_entity(resolved_target_id)
            except KeyError:
                target = None
        if target is None:
            # Fall back to the protagonist's current anchor (the room).
            anchor_id = self._state.get_entity(
                self._state.active_protagonist_id
            ).spatial_anchor
            if anchor_id is not None:
                try:
                    target = self._state.get_entity(anchor_id)
                except KeyError:
                    target = None
        if target is None:
            return output

        values: dict[str, str] = {
            "name": str(target.name),
            "entity_id": target.entity_id,
            "type": str(target.type),
        }
        for key, value in target.components.items():
            values[key] = str(value)

        # ``{contents}`` lists the visible Things in the current room
        # (co-located entities + passage names), like the original game's
        # "Usted ve:" listing.
        anchor_id = self._state.get_entity(
            self._state.active_protagonist_id
        ).spatial_anchor
        if anchor_id is not None:  # pragma: no branch — output always resolves in a room
            visible_names: list[str] = []
            for thing in self._graph.sight(anchor_id, self._state):
                if isinstance(thing, Entity):
                    visible_names.append(str(thing.name))
                    continue
                # Passage names may be snake_case; display them humanized.
                display = thing.passage_name.replace("_", " ")
                display = display[:1].upper() + display[1:]
                if display not in visible_names:
                    visible_names.append(display)
            values["contents"] = ", ".join(visible_names)
            values["contents_lines"] = "\n".join(visible_names)
            if resolved_target_id is None:
                passage = self._graph.named_passage(
                    parsed, anchor_id, self._state
                )
                if passage is not None:
                    values["name"] = passage.passage_name.replace("_", " ")
                    values["description"] = passage.passage_description
        values["inside"] = ", ".join(
            e.name
            for e in self._state.get_entities_in_container(target.entity_id)
            if e.entity_id not in self._state.player_controlled_entities
        )
        values["said"] = self._said
        values["last_word"] = self._said.rpartition(" ")[2]
        for role in ("subject", "target", "instrument", "context"):
            values[f"said_{role}"] = (
                parsed.words.get(role) or getattr(parsed, role) or ""
            )

        def _list(match: re.Match[str]) -> str:
            things = (
                self._graph.sight(anchor_id or "", self._state)
                if match.group(1) == "contents"
                else self._state.get_entities_in_container(
                    target.entity_id
                    if match.group(1) == "inside"
                    else self._state.active_protagonist_id
                )
            )
            listed = [t.entity_id for t in things if isinstance(t, Entity)]
            if match.group(3):
                moved = [t for t in listed if t in self._state.arrivals]
                listed = moved[::-1] + [t for t in listed if t not in moved]
            text = self._present(listed, match.group(2), shown)
            # An empty list takes its line with it.
            starts_line = match.group(0).startswith("\n")
            return f"\n{text}" if text and starts_line else text

        def _replace(match: re.Match[str]) -> str:
            if match.group(3):
                return _list(LISTING.fullmatch(match.group(0)))
            name = match.group(2)
            if match.group(1):
                return str(self._state.get_flag(name) or 0)
            if name.isupper() and name.lower() in values:
                return values[name.lower()].upper()
            return values.get(name, match.group(0))

        return re.sub(
            rf"\{{(flag:)?(\w+)\}}|({LISTING.pattern})", _replace, output
        )

    def _present(
        self, things: list[str], verb: str, shown: frozenset[str]
    ) -> str:
        """Return what the rules of *verb* say of each thing, one per line.

        The first rule that accepts a thing speaks for it, as if a command
        named it; one with no text, or none at all, leaves it out.  *shown*
        are the things whose own list this is part of.
        """
        hero = self._state.active_protagonist_id
        said: list[str] = []
        for thing in things:
            if thing in shown or thing == hero:
                continue
            naming = ParsedCommand(hero, verb, thing)
            rule = next(
                (
                    r for r in self._graph.get_hyper_edges_for_verb(verb)
                    if self._validate_clique(r, naming, self._state)
                ),
                None,
            )
            if rule is not None and rule.output:
                said.append(self._resolve_output(
                    rule.output, thing, naming, shown | {thing}
                ))
        return "\n".join(said)

    # ------------------------------------------------------------------
    # Private: goal evaluation
    # ------------------------------------------------------------------

    def _evaluate_goal(self) -> bool:
        """Check whether the current episode's goal is met.

        If the goal is met, emits ``episode_completed`` and either
        transitions to the next episode or emits ``game_completed``.

        Returns ``True`` if a goal transition occurred.
        """
        if not self._goal_evaluator.check(self._state):
            return False

        goal = self._goal_evaluator._conditions
        self._execute_operators(
            goal.side_effects, self._state.active_protagonist_id
        )

        # Emit episode_completed.
        self._emit(
            EPISODE_COMPLETED,
            {
                "episode_id": self._state.current_episode_id,
                "victory_text": self._resolve_output(
                    goal.output,
                    None,
                    ParsedCommand(self._state.active_protagonist_id, TICK, None),
                ),
                "carry_over": {
                    "inventory": self._episode_manager
                    ._episodes[self._state.current_episode_id]
                    .carry_over.inventory,
                    "flags": self._episode_manager
                    ._episodes[self._state.current_episode_id]
                    .carry_over.flags,
                },
            },
        )

        # Try transitioning to next episode.
        new_graph = self._episode_manager.transition_to_next(
            self._state.current_episode_id, self._state
        )

        if new_graph is None:
            # No next episode — game completed.
            self._emit(
                GAME_COMPLETED,
                {
                    "world_id": self._world_id,
                    "total_turns": self._state.turn_number,
                },
            )
        else:
            # Transition succeeded — replace the graph reference and bind
            # the next episode's goal evaluator so the new episode is
            # evaluated against its OWN goal conditions (REQ-GOAL-001).
            self._graph = new_graph  # type: ignore[assignment]
            self._goal_evaluator = self._episode_manager.goal_evaluator_for(
                self._state.current_episode_id
            )

        return True

    # ------------------------------------------------------------------
    # Private: movement
    # ------------------------------------------------------------------

    def _resolve_movement(
        self, parsed: ParsedCommand, anchor_id: str
    ) -> MacroEdge | None:
        """If *parsed* is a movement command, find the matching macro edge.

        Movement verbs come from vocabulary (or defaults {"ir", "abrir"}).
        """
        if parsed.verb not in self._movement_verbs() or parsed.target is None:
            return None
        if anchor_id == "":  # pragma: no cover — unreachable (see above)
            return None
        return self._graph.named_passage(parsed, anchor_id, self._state)

    def _handle_opening(
        self,
        edge: MacroEdge,
        protagonist_id: str,
        text: str | None,
        parsed: ParsedCommand,
    ) -> None:
        """Open a passage without crossing it (only its text gate counts)."""
        self._emit(
            ACTION_ATTEMPTED,
            {
                "hyper_edge_id": edge.macro_edge_id,
                "clique": {
                    "subject": protagonist_id,
                    "verb": "abrir",
                    "target": edge.passage_name,
                },
                "protagonist_id": protagonist_id,
            },
        )
        gate = self._graph.try_text(edge, self._state, text)
        if not gate.is_valid:
            # Failing to open is never fatal: nobody has crossed anything.
            self._emit_blocked(gate, protagonist_id, crossing=False)
            self._end_turn(actions_resolved=0)
            return
        if not gate.opens:
            self._emit(
                ERROR_OUTPUT,
                {
                    "error_code": "already_open",
                    "data": gate.data,
                    "protagonist_id": protagonist_id,
                },
            )
            self._end_turn(actions_resolved=0)
            return
        self._open_passages(edge, gate.opens, text, parsed, crossing=False)
        self._emit(
            ACTION_RESOLVED,
            {
                "hyper_edge_id": edge.macro_edge_id,
                "operators_executed": [],
                "has_effects": True,
                "protagonist_id": protagonist_id,
            },
        )
        self._finish_action()

    def _open_passages(
        self,
        edge: MacroEdge,
        opened: tuple[str, ...],
        text: str | None,
        parsed: ParsedCommand,
        crossing: bool,
    ) -> None:
        """Record *opened* passages in the state and announce them.

        With ``name_choice: first`` the other side is not the same door, but
        the first thing there that fits what was said, if it can be opened.
        """
        if self._vocabulary is not None and self._vocabulary.name_choice == "first":
            back = self._graph.first_fitting(
                edge.to_anchor,
                parsed.words.get("target", edge.passage_name),
                self._state,
            )
            opened = (edge.macro_edge_id,)
            if isinstance(back, MacroEdge):
                opened += self._graph.try_text(back, self._state, text).opens[:1]
            one_way = back is None
        else:
            one_way = not self._graph.passages_named(
                edge.to_anchor, edge.passage_name, self._state
            )
        self._state.opened_passages.update(opened)
        self._emit(
            PASSAGE_OPENED,
            {
                "passage_name": edge.passage_name,
                "macro_edge_ids": list(opened),
                "crossing": crossing,
                "riddle": edge.question is not None,
                "one_way": one_way,
            },
        )

    def _emit_blocked(
        self, gate: MacroGateResult, protagonist_id: str, crossing: bool
    ) -> None:
        """Report a passage that does not let the protagonist through."""
        self._emit(
            ERROR_OUTPUT,
            {
                "error_code": "blocked",
                "data": {
                    **gate.data,
                    "gate_code": gate.gate_code,
                    "crossing": crossing,
                },
                "protagonist_id": protagonist_id,
            },
        )

    def _handle_movement(
        self,
        edge: MacroEdge,
        protagonist_id: str,
        current_anchor: str,
        text: str | None,
        parsed: ParsedCommand,
    ) -> None:
        """Execute a movement through a macro edge.

        *text* carries spoken text (from ABRIR ... DICIENDO/RESPONDIENDO)
        so closed edges with a ``requires_text`` gate can be evaluated and
        opened.
        """
        # Emit action_attempted.
        self._emit(
            ACTION_ATTEMPTED,
            {
                "hyper_edge_id": edge.macro_edge_id,
                "clique": {
                    "subject": protagonist_id,
                    "verb": "ir",
                    "target": edge.passage_name,
                },
                "protagonist_id": protagonist_id,
            },
        )

        # Validate macro edge — returns structured MacroGateResult (L4).
        gate = self._graph.validate_macro_edge(
            edge, self._state, text
        )

        if not gate.is_valid:
            if gate.is_fatal:
                # Fatal gate → defeat, recorded in state like any other flag
                # change.  The world-authored death_message flows through
                # gate.data so a narrator can render it (structured + data,
                # never a string constructed by the engine).
                self._state.set_flag(self._defeat_flag, True)
                self._emit(
                    FLAG_SET,
                    {
                        "flag_name": self._defeat_flag,
                        "old_value": False,
                        "new_value": True,
                        "hyper_edge_id": None,
                    },
                )
                self._emit_player_death(gate.data)
            else:
                # Non-fatal block → error_output with full gate data.
                self._emit_blocked(gate, protagonist_id, crossing=True)
            self._end_turn(actions_resolved=0)
            return

        if gate.opens:
            self._open_passages(edge, gate.opens, text, parsed, crossing=True)
        if edge.crossing_text:
            self._emit(
                ACTION_OUTPUT,
                {
                    "hyper_edge_id": edge.macro_edge_id,
                    "text": edge.crossing_text,
                    "protagonist_id": protagonist_id,
                },
            )

        # Apply movement: TELEPORT protagonist.
        from_anchor = current_anchor
        self._state.move(protagonist_id, edge.to_anchor)

        # Emit entity_teleported.
        self._emit(
            ENTITY_TELEPORTED,
            {
                "entity_id": protagonist_id,
                "from_anchor_id": from_anchor,
                "to_anchor_id": edge.to_anchor,
            },
        )

        # Emit entity_entered.
        entered_room_name = self._state.get_entity(edge.to_anchor).name
        self._emit(
            ENTITY_ENTERED,
            {
                "entity_id": protagonist_id,
                "entity_name": entered_room_name,
                "from_anchor_id": from_anchor,
                "to_anchor_id": edge.to_anchor,
                "protagonist_id": protagonist_id,
            },
        )

        # Emit action_resolved.
        self._emit(
            ACTION_RESOLVED,
            {
                "hyper_edge_id": edge.macro_edge_id,
                "operators_executed": ["TELEPORT"],
                "has_effects": True,
                "protagonist_id": protagonist_id,
            },
        )

        self._finish_action()

    # ------------------------------------------------------------------
    # Private: system commands (vocabulary-driven)
    # ------------------------------------------------------------------

    def _parse(
        self,
        raw_text: str,
        question: tuple[ParsedCommand, dict[str, str]] | None,
    ) -> ParsedCommand:
        """Parse *raw_text*, which may answer the pending *question*.

        A command always wins: the input counts as an answer only when it
        starts with no known verb.
        """
        view = perceive(self._state, self._graph, self.recent)
        parsed = self._parser.parse(
            raw_text, replace(view, mentioned=self._mentioned)
        )
        if parsed.target in self._state.entities:
            self._mentioned = parsed.target
        if question is None or not _is_no_order(parsed):
            return parsed
        asked, names = question
        chosen = self._parser.choose(raw_text, names)
        if chosen is None:
            return parsed
        role = asked.problems[0].role
        return replace(asked, **{role: chosen}, problems=asked.problems[1:])

    def _explain_no_action(
        self,
        parsed: ParsedCommand,
        candidates: list[HyperEdge],
        protagonist_id: str,
        anchor_id: str,
    ) -> None:
        """Say why nothing answered *parsed*, as far as it is known."""
        code = "no_action"
        data: dict[str, object] = {
            "verb": parsed.verb,
            "protagonist_id": protagonist_id,
        }
        for index, problem in enumerate(parsed.problems):
            names = {
                eid: self._state.get_entity(eid).name
                for eid in problem.candidates
            }
            if problem.role == "target":
                # The parser knows nothing about passages.
                passages = self._graph.passages_named(
                    anchor_id, problem.phrase, self._state
                )
                names |= {
                    edge.passage_name: edge.passage_name.replace("_", " ")
                    for edge in passages
                }
            if len(names) == 1:
                continue  # understood after all
            code = "ambiguous" if names else problem.code
            data["phrase"] = problem.phrase
            if names:
                data["candidates"] = list(names.values())
                self._question = (
                    replace(parsed, problems=parsed.problems[index:]),
                    names,
                )
            break
        else:
            failed = self._graph.closest_failure(
                candidates, parsed, self._state
            )
            if failed is not None and failed != "subject":
                named = self._name_participants(parsed, anchor_id)
                role = failed.removeprefix("wrong_")
                if role == failed or role in named:
                    code = failed
                    data |= named
        self._emit(
            ERROR_OUTPUT,
            {
                "error_code": code,
                "data": data,
                "protagonist_id": protagonist_id,
            },
        )

    def _name_participants(
        self, parsed: ParsedCommand, anchor_id: str
    ) -> dict[str, str]:
        """Return the display name of whoever the command named, by role."""
        named = {
            role: self._state.get_entity(entity_id).name
            for role in ("target", "context", "instrument")
            if (entity_id := getattr(parsed, role)) is not None
            and self._state.entity_exists(entity_id)
        }
        passage = self._graph.named_passage(parsed, anchor_id, self._state)
        if passage is not None:
            named["target"] = passage.passage_name.replace("_", " ")
        return named

    def _detect_system_command(self, raw_text: str) -> str | None:
        """Return the canonical system command kind, or None.

        Builds a flat surface→kind map from ``_system_commands()``.
        ``switch`` surfaces are matched as PREFIX (strip surface + trailing
        space).  ``save``/``load`` surfaces also allow a trailing space
        (for slot numbers like ``guardar 1``). Longest-surface-first
        ordering avoids prefix collisions.  With ``loose_orders`` any of them
        may have words after it, and stopwords before.
        """
        lower = raw_text.strip().lower()
        loose = self._vocabulary is not None and self._vocabulary.loose_orders
        if loose:
            words = lower.split()
            empty = {word.lower() for word in self._vocabulary.stopwords}
            while words and words[0] in empty:
                del words[0]
            lower = " ".join(words)
        if not lower:
            return None

        sys_cmds = self._system_commands()
        # Build (surface, kind, is_switch) triples sorted longest-first.
        entries: list[tuple[str, str, bool]] = []
        for kind, surfaces in sys_cmds.items():
            for surface in surfaces:
                sl = surface.lower()
                is_switch = kind == "switch"
                entries.append((sl, kind, is_switch))

        # Sort longest surface first to avoid partial matches.
        entries.sort(key=lambda e: len(e[0]), reverse=True)

        for surface, kind, is_switch in entries:
            if is_switch:
                # Prefix match: the surface must be followed by a space or end exactly.
                if lower.startswith(surface):
                    if len(lower) == len(surface):
                        return kind
                    if lower[len(surface)] == " ":
                        return kind
            elif loose or kind in ("save", "load"):
                # save/load can be bare ("guardar") or with slot ("guardar 1")
                if lower == surface:
                    return kind
                if lower.startswith(surface) and len(lower) > len(surface) and lower[len(surface)] == " ":
                    return kind
            else:
                # Exact match only for quit, wait, group.
                if lower == surface:
                    return kind

        return None

    def _get_save_surfaces(self) -> set[str]:
        """Collect all save/load surface words for _parse_save_slot."""
        sc = self._system_commands()
        surfaces: set[str] = set()
        for kind in ("save", "load"):
            for s in sc.get(kind, []):
                surfaces.add(s.lower())
        return surfaces

    def save_game(self, slot: str) -> bool:
        """Store the game in *slot*; tell the player and the caller how it went."""
        if self._save_system is None:
            return self._saving_failed("no_repository", command="save")
        turn_number = self._state.turn_number
        try:
            self._save_system.save(slot, turn_number)
        except RepositoryError as exc:
            return self._saving_failed(
                "save_failed", slot=slot, reason=str(exc)
            )
        self._emit(GAME_SAVED, {"save_slot": slot, "turn_number": turn_number})
        return True

    def load_game(self, slot: str) -> bool:
        """Continue the game in *slot*; if it fails, the current one goes on."""
        if self._save_system is None:
            return self._saving_failed("no_repository", command="load")
        state = self._state
        try:
            graph = self._save_system.load(slot, state)
        except IncompatibleSaveError as exc:
            return self._saving_failed(
                "save_incompatible", slot=slot, reason=str(exc)
            )
        except RepositoryError as exc:
            return self._saving_failed(
                "load_failed", slot=slot, reason=str(exc)
            )
        if graph is None:
            return self._saving_failed("missing_slot", slot=slot)

        self._graph = graph
        self._goal_evaluator = self._episode_manager.goal_evaluator_for(
            state.current_episode_id
        )
        self._emit(
            GAME_LOADED, {"save_slot": slot, "turn_number": state.turn_number}
        )
        self._past.clear()
        self._show_where()
        return True

    def list_saves(self) -> bool:
        """Tell the player what each slot holds."""
        if self._save_system is None:
            return self._saving_failed("no_repository", command="saves")
        try:
            saves = self._save_system.saves()
        except RepositoryError as exc:
            return self._saving_failed("saves_unreadable", reason=str(exc))
        if not saves:
            return self._saving_failed("no_saves")
        for save in saves:
            save["episode_name"] = self._episode_manager.name_of(
                save["episode_id"]
            )
        self._emit(SAVES_LISTED, {"saves": saves})
        return True

    def _show_where(self) -> None:
        """Tell the player where they are after a jump in time."""
        state = self._state
        anchor = state.get_entity(state.active_protagonist_id).spatial_anchor
        if anchor is not None and state.entity_exists(anchor):
            self._emit(
                ENTITY_ENTERED,
                {
                    "entity_id": state.active_protagonist_id,
                    "entity_name": state.get_entity(anchor).name,
                    "from_anchor_id": None,
                    "to_anchor_id": anchor,
                    "protagonist_id": state.active_protagonist_id,
                },
            )

    def _give_hint(self) -> None:
        """Say the next text of the first hint that applies (tdd.md §3.8)."""
        state = self._state
        hero = state.active_protagonist_id
        roles = {ANCHOR: state.get_entity(hero).spatial_anchor}
        episode_id = state.current_episode_id
        for index, hint in enumerate(self._episode_manager.hints(episode_id)):
            if not all_hold(hint.when, state, roles):
                continue
            key = (episode_id, index)
            level = min(self._hints_given.get(key, 0) + 1, len(hint.texts))
            self._hints_given[key] = level
            self._emit(
                HINT_GIVEN,
                {
                    "text": hint.texts[level - 1],
                    "level": level,
                    "levels": len(hint.texts),
                    "protagonist_id": hero,
                },
            )
            return
        self._emit(
            ERROR_OUTPUT,
            {"error_code": "no_hint", "data": {}, "protagonist_id": hero},
        )

    def _saving_failed(self, error_code: str, **data: Any) -> bool:
        self._emit(
            ERROR_OUTPUT,
            {
                "error_code": error_code,
                "data": data,
                "protagonist_id": self._state.active_protagonist_id,
            },
        )
        return False

    def _handle_system_command(
        self, raw_text: str, kind: str, protagonist_id: str
    ) -> None:
        """Execute a system command and emit the appropriate events."""
        lower = raw_text.strip().lower()
        state = self._state

        # Match system command kind.  Each branch returns after emitting
        # to avoid the coverage false-negative of if/elif chains where only
        # one branch fires per call.
        if kind == "quit":
            self._emit(
                GAME_OVER,
                {"reason": "player_quit", "turn_number": state.turn_number},
            )
            self._emit(
                TURN_ENDED,
                {"turn_number": state.turn_number, "actions_resolved": 0},
            )
            return

        if kind in ("save", "load"):
            slot = _parse_save_slot(lower, surfaces=self._get_save_surfaces())
            if self._save_system is not None and slot is None:
                self._saving_failed("invalid_slot", slot=lower)
            elif kind == "save":
                self.save_game(slot or "")
            else:
                self.load_game(slot or "")
            return

        if kind == "switch":
            # Extract name from the raw text using the matched vocabulary surface.
            sys_cmds = self._system_commands()
            switch_surfaces = sys_cmds.get("switch", [])
            name_part = ""
            for surface in sorted(switch_surfaces, key=len, reverse=True):
                # pragma: no branch — _detect_system_command already
                # matched a surface, so at least one surface must match.
                sl = surface.lower()
                if lower.startswith(sl):  # pragma: no branch — entry is unreachable when empty surfaces
                    name_part = lower[len(sl):].strip()
                    break
            if not name_part:  # pragma: no cover — unreachable; detection already matched
                name_part = lower  # fallback

            # Find protagonist by name (case-insensitive)
            new_id: str | None = None
            for p_id in state.player_controlled_entities:
                if p_id in state.entities:
                    ent = state.get_entity(p_id)
                    if ent.name.lower() == name_part.lower():
                        new_id = p_id
                        break

            if new_id is not None and new_id != protagonist_id:
                old_id = state.active_protagonist_id
                state.active_protagonist_id = new_id
                new_ent = state.get_entity(new_id)
                self._emit(
                    PROTAGONIST_SWITCHED,
                    {
                        "from_protagonist_id": old_id,
                        "to_protagonist_id": new_id,
                        "name": new_ent.name,
                    },
                )
            else:
                self._emit(
                    ERROR_OUTPUT,
                    {
                        "error_code": "invalid_protagonist",
                        "data": {"name": name_part},
                        "protagonist_id": protagonist_id,
                    },
                )
            return

        if kind == "undo":
            self.undo()
            return

        if kind == "hint":
            self._give_hint()
            return

        if kind == "saves":
            self.list_saves()
            return

        if kind == "wait":
            # The player does nothing, but time passes.
            self._finish_action(actions_resolved=0)
            return

        if kind == "inventory":
            carried = state.get_player_inventory(protagonist_id)
            weight = state.get_inventory_weight(protagonist_id)
            capacity = inventory_capacity(state.get_entity(protagonist_id))
            self._emit(
                INVENTORY_LISTED,
                {
                    "items": ", ".join(e.name for e in carried),
                    "entity_ids": [e.entity_id for e in carried],
                    "weight": weight,
                    "weighed_items": ", ".join(
                        f"{e.name} ({e.components.get(WEIGHT) or 0})"
                        for e in carried
                    ),
                    "weighed_lines": "\n".join(
                        f"{e.name} ({e.components.get(WEIGHT) or 0})"
                        for e in carried
                    ),
                    "remaining": None if capacity is None else capacity - weight,
                },
            )
            return

        if kind == "progress":
            visited = len(state.visited)
            here = state.get_entity(protagonist_id).spatial_anchor
            kind_of_place = state.get_entity(str(here)).type
            total = sum(
                e.type == kind_of_place for e in state.entities.values()
            )
            whole = self._episode_manager.full_progress(
                state.current_episode_id
            ) or total
            self._emit(
                PROGRESS_SHOWN,
                {
                    "visited": visited,
                    "total": total,
                    # The nearest whole number, and a half goes up.
                    "percent": (200 * visited + whole) // (2 * whole),
                },
            )
            return

        if kind == "group":
            # List all protagonists.
            prots: list[dict[str, object]] = []
            for p_id in state.player_controlled_entities:
                if p_id in state.entities:
                    ent = state.get_entity(p_id)
                    place = state.entities.get(ent.spatial_anchor or "")
                    prots.append({
                        "id": p_id,
                        "name": ent.name,
                        "location": ent.spatial_anchor,
                        "location_name": place.name if place else None,
                        "status": "active" if p_id == protagonist_id else "inactive",
                    })
            self._emit(
                PROTAGONISTS_LISTED,
                {"protagonists": prots},
            )
            return

    # ------------------------------------------------------------------
    # Private: turn closing (shared by hyper edges and movement)
    # ------------------------------------------------------------------

    def _finish_action(
        self, turns: int = 1, actions_resolved: int = 1
    ) -> None:
        """Close a turn: rules of the turn, goal, defeat, turn_ended.

        Those rules run up to *turns* times, until one of them says something.
        The goal wins over a defeat caused by the same action (rule T5).
        """
        for _ in range(turns):
            if self._goal_evaluator.check(self._state) or self._run_tick_rules():
                break
        if not self._evaluate_goal() and self._state.get_flag(
            self._defeat_flag
        ):
            self._emit_player_death()
        self._end_turn(actions_resolved=actions_resolved)

    def _run_tick_rules(self) -> bool:
        """Run every ``@tick`` rule that applies, in order (rule T11).

        Each one sees what the previous ones changed.  Defeat stops them.
        Return whether anything was said, or the game was lost.
        """
        said = False
        protagonist_id = self._state.active_protagonist_id
        nothing_said = ParsedCommand(protagonist_id, TICK, None)
        for rule in self._graph.get_hyper_edges_for_verb(TICK):
            if self._state.get_flag(self._defeat_flag):
                return True
            if not self._validate_clique(rule, nothing_said, self._state):
                continue
            subject = rule.clique.subject
            actor = (
                None
                if subject in (None, "player", protagonist_id)
                else subject
            )
            seen = actor is None or self._is_present(actor, protagonist_id)
            place = self._state.get_entity(actor or protagonist_id).spatial_anchor
            executed = self._execute_operators(
                [bind_roles(op, {SUBJECT_ANCHOR: place}) for op in rule.operators],
                protagonist_id,
                report=False,
            )
            if executed is None:
                continue
            seen = seen or self._is_present(str(actor), protagonist_id)
            text = (
                self._resolve_output(rule.output, actor, nothing_said)
                if rule.output and seen
                else ""
            )
            if text:
                said = True
                self._emit(
                    ACTION_OUTPUT,
                    {
                        "hyper_edge_id": rule.hyper_edge_id,
                        "text": text,
                        "protagonist_id": protagonist_id,
                    },
                )
            self._emit(
                ACTION_RESOLVED,
                {
                    "hyper_edge_id": rule.hyper_edge_id,
                    "operators_executed": executed,
                    "has_effects": bool(executed),
                    "protagonist_id": protagonist_id,
                },
            )
        return said or bool(self._state.get_flag(self._defeat_flag))

    def _is_present(self, entity_id: str, protagonist_id: str) -> bool:
        """Tell whether the protagonist has *entity_id* around or on them."""
        here = self._state.get_entity(protagonist_id).spatial_anchor
        return any(
            entity_id == e.entity_id
            for place in (here, protagonist_id)
            if place is not None
            for e in self._state.within_reach(place)
        )

    def _emit_player_death(
        self, data: dict[str, object] | None = None
    ) -> None:
        """Emit game_over for a defeat, with optional world-authored data."""
        self._emit(
            GAME_OVER,
            {
                "reason": "player_death",
                "turn_number": self._state.turn_number,
                **(data or {}),
            },
        )

    def _end_turn(self, actions_resolved: int) -> None:
        """Advance the turn counter and emit the turn's single turn_ended."""
        self._state.turn_number += 1
        self._emit(
            TURN_ENDED,
            {
                "turn_number": self._state.turn_number,
                "actions_resolved": actions_resolved,
            },
        )

    # ------------------------------------------------------------------
    # Private: event emission helper
    # ------------------------------------------------------------------

    def _emit(
        self,
        event_type: str,
        payload: dict[str, object],
        protagonist_id: str | None = None,
    ) -> EngineEvent:
        """Create and emit an EngineEvent through the bus."""
        if event_type in (ERROR_OUTPUT, GAME_OVER, GAME_COMPLETED):
            self._interrupted = True
        if self._about and event_type in (ACTION_OUTPUT, ERROR_OUTPUT):
            payload = {**payload, "about": self._about}
        pid = protagonist_id or self._state.active_protagonist_id
        event = EngineEvent.create(
            event_type=event_type,
            turn_number=self._state.turn_number,
            payload=payload,
            protagonist_id=pid,
            episode_id=self._state.current_episode_id,
        )
        self._event_bus.emit(event)
        return event


def _is_no_order(parsed: ParsedCommand) -> bool:
    """Tell whether *parsed* starts with no known verb: it may be an answer."""
    return any(problem.code == "unknown_verb" for problem in parsed.problems)

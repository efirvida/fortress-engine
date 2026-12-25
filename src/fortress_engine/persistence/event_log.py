"""EventSourcingSaveSystem — a game is the list of the events that changed it.

TDD §4.11.  Saving stores the events since the last save; loading replays the
whole list, in silence, over a world freshly read from disk.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from fortress_engine.events.event_types import (
    ACTION_RESOLVED,
    ENTITY_COMBINED,
    ENTITY_TELEPORTED,
    ENTITY_TRANSFERRED,
    ENTITY_TRANSFORMED,
    EPISODE_STARTED,
    EPISODE_TRANSITION,
    EVENT_CATEGORIES,
    FLAG_SET,
    PASSAGE_OPENED,
    PROTAGONIST_SWITCHED,
    SAVE_REPLAY_ENDED,
    SAVE_REPLAY_STARTED,
    EngineEvent,
)
from fortress_engine.persistence.repository import (
    CorruptEventError,
    IncompatibleSaveError,
    SavedGame,
    WorldStateRepository,
)

if TYPE_CHECKING:
    from fortress_engine.engine.episode_manager import EpisodeManager
    from fortress_engine.engine.graph import DualGraphEngine
    from fortress_engine.engine.state import WorldState
    from fortress_engine.events.event_bus import EventBus

#: Bump it whenever the meaning or payload of a persisted event changes.
LOG_VERSION: int = 1

#: Everything that changes the WorldState.
REPLAYED_TYPES: frozenset[str] = frozenset(
    [
        *EVENT_CATEGORIES["state_change"],
        EPISODE_STARTED,
        EPISODE_TRANSITION,
        PROTAGONIST_SWITCHED,
    ]
)


def is_persistable(event: EngineEvent) -> bool:
    """Tell whether *event* belongs in the log.

    Resolved actions with effects are kept for auditing; replay skips them.
    """
    if event.type == ACTION_RESOLVED:
        return bool(event.payload.get("has_effects"))
    return event.type in REPLAYED_TYPES


def apply_event(state: WorldState, event: EngineEvent) -> None:
    """Apply an event that happens within an episode to *state*.

    Raises:
        KeyError: If it names something that the world does not have.
        ValueError: If *event* is not one of them.
    """
    payload = event.payload

    def move(entity_id: str, anchor_id: str | None) -> None:
        if anchor_id is not None:
            state.get_entity(anchor_id)
        state.move(entity_id, anchor_id)

    if event.type == ENTITY_TRANSFERRED:
        move(payload["entity_id"], payload["to_container_id"])
    elif event.type == ENTITY_TRANSFORMED:
        entity = state.get_entity(payload["entity_id"])
        entity.components[payload["component_key"]] = payload["new_value"]
    elif event.type == ENTITY_COMBINED:
        for entity_id in payload["input_entity_ids"]:
            move(entity_id, None)
        move(payload["output_entity_id"], payload["anchor_id"])
    elif event.type == FLAG_SET:
        state.set_flag(payload["flag_name"], payload["new_value"])
        state.chance = payload.get("chance", state.chance)
    elif event.type == ENTITY_TELEPORTED:
        move(payload["entity_id"], payload["to_anchor_id"])
    elif event.type == PASSAGE_OPENED:
        state.opened_passages.update(payload["macro_edge_ids"])
    elif event.type == PROTAGONIST_SWITCHED:
        state.get_entity(payload["to_protagonist_id"])
        state.active_protagonist_id = payload["to_protagonist_id"]
    else:
        raise ValueError(f"unknown event type '{event.type}'")


class EventSourcingSaveSystem:
    """Remembers the current game and stores or recovers it on demand.

    Must be created before the first episode starts: its ``episode_started``
    is the first event of every game.

    Parameters:
        new_state: Returns the WorldState a new game starts from.
    """

    def __init__(
        self,
        event_bus: EventBus,
        repository: WorldStateRepository,
        episode_manager: EpisodeManager,
        new_state: Callable[[], WorldState],
        world_id: str,
        world_fingerprint: str,
    ) -> None:
        self._event_bus = event_bus
        self._repository = repository
        self._episode_manager = episode_manager
        self._new_state = new_state
        self._world_id = world_id
        self._world_fingerprint = world_fingerprint
        self._unsaved: list[EngineEvent] = []
        self._head: int | None = None
        event_bus.subscribe("*", self._on_event)

    def _on_event(self, event: EngineEvent) -> None:
        if is_persistable(event):
            self._unsaved.append(event)

    def bookmark(self) -> tuple[int | None, list[EngineEvent]]:
        """Return the current point of the game, for :meth:`go_back`."""
        return self._head, list(self._unsaved)

    def go_back(self, point: tuple[int | None, list[EngineEvent]]) -> None:
        """Forget what happened after *point*; what was stored stays stored."""
        self._head = point[0]
        self._unsaved = list(point[1])

    def save(self, slot: str, turn_number: int) -> None:
        """Store the current game in *slot*.

        Raises:
            RepositoryError: If it could not be stored.  The game goes on and
                a later save stores everything.
        """
        self._head = self._repository.save_game(
            self._world_id,
            slot,
            self._unsaved,
            self._head,
            turn_number,
            LOG_VERSION,
            self._world_fingerprint,
        )
        self._unsaved = []

    def saves(self) -> list[dict[str, Any]]:
        """Describe the used slots, in order.

        A save of another version of the world is loadable if it still fits.

        Raises:
            RepositoryError: If they could not be read.
        """
        return [
            {
                "slot": save.slot,
                "episode_id": save.episode_id,
                "turn_number": save.game.turn_number,
                "saved_at": save.saved_at.isoformat(),
                "loadable": self._is_loadable(save.game),
            }
            for save in self._repository.list_saves(self._world_id)
        ]

    def _is_loadable(self, saved: SavedGame) -> bool:
        if saved.log_version != LOG_VERSION:
            return False
        if saved.world_fingerprint == self._world_fingerprint:
            return True
        try:
            self.replay(self._repository.get_history(saved.head))
        except CorruptEventError:
            return False
        return True

    def load(
        self, slot: str, state: WorldState
    ) -> DualGraphEngine | None:
        """Turn *state* into the game saved in *slot*.

        The world may have changed since: what happened then happens again in
        the one of today, as long as it has everything that took part.

        Returns:
            The graph of the saved episode, or ``None`` if the slot is empty.

        Raises:
            RepositoryError: If the save cannot be recovered; *state* is left
                as it was.
        """
        saved = self._repository.find_save(self._world_id, slot)
        if saved is None:
            return None
        if saved.log_version != LOG_VERSION:
            raise IncompatibleSaveError(
                "log version", saved.log_version, LOG_VERSION
            )

        self._announce(SAVE_REPLAY_STARTED, slot, state.turn_number)
        try:
            restored, graph = self.replay(
                self._repository.get_history(saved.head)
            )
            restored.turn_number = saved.turn_number
            state.replace_with(restored)
        except CorruptEventError as exc:
            if saved.world_fingerprint == self._world_fingerprint:
                raise
            raise IncompatibleSaveError(
                "world", saved.world_fingerprint, self._world_fingerprint
            ) from exc
        finally:
            self._announce(SAVE_REPLAY_ENDED, slot, state.turn_number)

        self._head = saved.head
        self._unsaved = []
        return graph

    def replay(
        self, history: list[EngineEvent]
    ) -> tuple[WorldState, DualGraphEngine]:
        """Rebuild the state and the graph that *history* leads to.

        Nothing goes through the EventBus.

        Raises:
            CorruptEventError: If an event does not fit the world, e.g.
                because the world changed after the game was saved.
        """
        state = self._new_state()
        graph: DualGraphEngine | None = None
        for event in history:
            try:
                if event.type == ACTION_RESOLVED:
                    continue
                if event.type == EPISODE_TRANSITION:
                    self._episode_manager.leave_episode(
                        event.payload["from_episode_id"], state
                    )
                elif event.type == EPISODE_STARTED:
                    graph = self._episode_manager.enter_episode(
                        event.payload["episode_id"], state
                    )
                else:
                    apply_event(state, event)
                    if event.type == PASSAGE_OPENED:
                        self._check_passages(graph, state)
            except (KeyError, TypeError, ValueError) as exc:
                raise CorruptEventError(str(event.event_id), str(exc)) from exc
        if graph is None:
            raise CorruptEventError("-", "the history starts no episode")
        return state, graph

    @staticmethod
    def _check_passages(graph: DualGraphEngine | None, state: WorldState) -> None:
        """Raise ``ValueError`` if a passage that was opened is not there."""
        known = {e.macro_edge_id for e in graph.iter_macro_edges()} if graph else set()
        gone = state.opened_passages - known
        if gone:
            raise ValueError(f"no passage {', '.join(sorted(gone))}")

    def _announce(self, event_type: str, slot: str, turn_number: int) -> None:
        self._event_bus.emit(
            EngineEvent.create(
                event_type,
                turn_number,
                {"save_slot": slot, "turn_number": turn_number},
            )
        )

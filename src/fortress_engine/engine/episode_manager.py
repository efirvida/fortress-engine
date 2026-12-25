"""EpisodeManager — load and transition between story episodes.

Follows tdd.md §4.6 and turn-orchestrator spec (episode transitions, carry_over).
The engine is entity-agnostic: it knows about ``spatial_anchor`` and
``anchor``, never about "rooms", "items", or "npcs".  World-level
vocabulary lives in world data, not in the engine.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from fortress_engine.entities.entity import CarryOver, Episode, Entity, Hint
from fortress_engine.engine.state import WorldState
from fortress_engine.events.event_bus import EventBus
from fortress_engine.events.event_types import (
    EPISODE_STARTED,
    EPISODE_TRANSITION,
    EngineEvent,
)

if TYPE_CHECKING:
    from fortress_engine.engine.graph import DualGraphEngine


class EpisodeManager:
    """Loads episodes from YAML, manages transitions, and applies carry_over."""

    def __init__(
        self,
        episodes: list[Episode],
        world_path: str,
        event_bus: EventBus,
        cache: str | Path | None = None,
    ) -> None:
        """Initialise the manager with all world episodes.

        Marks those with ``requires == []`` as available.  *cache* is where
        episodes are kept as read (see ``EntityLoader``).
        """
        self._cache = cache
        self._episodes: dict[str, Episode] = {ep.id: ep for ep in episodes}
        self._world_path = world_path
        self._event_bus = event_bus
        #: The graph in play; it changes before the new episode is announced.
        self.graph: DualGraphEngine | None = None

        # Available episodes are those with no prerequisites.
        self._available_ids: set[str] = {
            ep.id for ep in episodes if not ep.requires
        }

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def has_hints(self) -> bool:
        """Tell whether the world offers hints anywhere."""
        return any(episode.hints for episode in self._episodes.values())

    def name_of(self, episode_id: str) -> str:
        """Return the episode's name, or its id if the world lacks it."""
        episode = self._episodes.get(episode_id)
        return episode.name if episode is not None else episode_id

    def hints(self, episode_id: str) -> list[Hint]:
        """Return the hints of *episode_id*, in the order to try them."""
        return self._episodes[episode_id].hints

    def full_progress(self, episode_id: str) -> int | None:
        """Return how many places *episode_id* counts as all, if it says so."""
        return self._episodes[episode_id].full_progress

    def start_episode(self, episode_id: str, state: WorldState) -> DualGraphEngine:
        """Enter the episode and announce it.

        Emits ``episode_started`` and then ``entity_entered`` for the active
        protagonist.

        Returns:
            The graph of the episode.
        """
        episode = self._episodes[episode_id]
        from_anchor = state.get_entity(state.active_protagonist_id).spatial_anchor
        graph = self.enter_episode(episode_id, state)
        self.graph = graph

        # Emit episode_started.
        self._event_bus.emit(
            EngineEvent.create(
                EPISODE_STARTED,
                turn_number=state.turn_number,
                payload={
                    "episode_id": episode_id,
                    "episode_name": episode.name,
                    "description": episode.description or "",
                    "start_anchor_id": episode.start_anchor,
                },
                protagonist_id=state.active_protagonist_id,
                episode_id=episode_id,
            )
        )

        # Emit entity_entered for the player arriving at start_anchor.
        from fortress_engine.events.event_types import ENTITY_ENTERED
        try:
            start_room_name = state.get_entity(episode.start_anchor).name
        except KeyError:
            start_room_name = episode.start_anchor
        self._event_bus.emit(
            EngineEvent.create(
                ENTITY_ENTERED,
                turn_number=state.turn_number,
                payload={
                    "entity_id": state.active_protagonist_id,
                    "entity_name": start_room_name,
                    "from_anchor_id": from_anchor,
                    "to_anchor_id": episode.start_anchor,
                    "protagonist_id": state.active_protagonist_id,
                },
                protagonist_id=state.active_protagonist_id,
                episode_id=episode_id,
            )
        )

        return graph

    def enter_episode(
        self, episode_id: str, state: WorldState
    ) -> DualGraphEngine:
        """Load the episode from disk, populate *state*, and return the graph.

        Silent, so replaying a saved game can use it too.

        Actions performed:
        1. Load episode data (rooms, items, NPCs, macro/hyper edges) via
           :class:`~fortress_engine.entities.loader.EntityLoader`.
        2. Replace the entities in *state*: only the protagonists and what
           they carry survive (tdd.md §3.5, rules E3 and E4).
        3. Build a fresh :class:`~fortress_engine.engine.graph.DualGraphEngine`
           from rooms and macro edges.
        4. Register the episode's hyper edges.
        5. Teleport the active protagonist to ``start_anchor``.

        Returns:
            The constructed ``DualGraphEngine``.
        """
        from fortress_engine.entities.loader import EntityLoader
        from fortress_engine.engine.graph import DualGraphEngine

        episode = self._episodes[episode_id]

        loader = EntityLoader(self._world_path, self._cache)

        # Load episode data from disk.
        data = loader.load_episode_data(episode_id, episode)
        shared = loader.load_shared_entities()

        # An episode inherits nothing implicitly: ids may repeat between
        # episodes and must not leak from one into the next.
        kept = self._protagonists_and_belongings(state)
        state.entities.clear()
        for ent in shared + data["entities"]:
            state.entities[ent.entity_id] = ent
        state.entities.update(kept)
        state.opened_passages.clear()
        state.arrivals = [e_id for e_id in state.arrivals if e_id in kept]
        state.visited.clear()

        # Build macro graph.
        graph = DualGraphEngine()
        graph.build_macro_graph(data["entities"], data["macro_edges"])

        for he in data["hyper_edges"]:
            graph.add_hyper_edge(he)

        # Teleport the active protagonist to the episode start_anchor.
        state.move(state.active_protagonist_id, episode.start_anchor)

        # Idle protagonists keep their anchor only if this episode has it.
        for p_id in state.player_controlled_entities:
            idle = state.get_entity(p_id)
            if idle.spatial_anchor not in state.entities:
                state.move(p_id, episode.start_anchor)

        # Update state metadata.
        state.current_episode_id = episode_id
        state.turn_number = 0

        return graph

    def transition_to_next(
        self,
        current_episode_id: str,
        state: WorldState,
    ) -> DualGraphEngine | None:
        """Transition from *current_episode_id* to the next episode.

        Returns the new graph, or ``None`` if there is no next episode.
        """
        current = self._episodes[current_episode_id]

        # Find the next episode (higher order, earliest order wins).
        next_ep: Episode | None = None
        for ep in self._episodes.values():
            if ep.order > current.order and current_episode_id in ep.requires:
                if next_ep is None or ep.order < next_ep.order:  # pragma: no branch — only one match in 2-ep world
                    next_ep = ep

        if next_ep is None:
            return None

        next_id = next_ep.id

        # 1. Apply the current episode's carry_over.
        self.leave_episode(current_episode_id, state)

        # 2. Emit episode_transition (before loading the new episode).
        self._event_bus.emit(
            EngineEvent.create(
                EPISODE_TRANSITION,
                turn_number=state.turn_number,
                payload={
                    "from_episode_id": current_episode_id,
                    "to_episode_id": next_id,
                    "carry_over_applied": {
                        "inventory": current.carry_over.inventory,
                        "flags": current.carry_over.flags,
                    },
                },
                protagonist_id=state.active_protagonist_id,
                episode_id=current_episode_id,
            )
        )

        # 3. Load the next episode.
        return self.start_episode(next_id, state)

    def leave_episode(self, episode_id: str, state: WorldState) -> None:
        """Apply the episode's carry-over and take the protagonists out of it.

        They all arrive together at the next episode's ``start_anchor``.
        """
        self.apply_carry_over(self._episodes[episode_id].carry_over, state)
        for p_id in state.player_controlled_entities:
            state.get_entity(p_id).spatial_anchor = None

    @staticmethod
    def _protagonists_and_belongings(state: WorldState) -> dict[str, Entity]:
        """Return the protagonists plus everything they carry, nested or not."""
        kept: dict[str, Entity] = {}
        pending = list(state.player_controlled_entities)
        while pending:
            entity_id = pending.pop()
            if entity_id in kept:
                continue
            kept[entity_id] = state.get_entity(entity_id)
            pending.extend(
                e.entity_id for e in state.get_entities_in_container(entity_id)
            )
        return kept

    def apply_carry_over(self, carry_over: CarryOver, state: WorldState) -> None:
        """Apply carry-over rules to *state*.

        - ``inventory: ["*"]`` — keep all items in the protagonists' inventories.
        - ``inventory: ["item_x", ...]`` — keep only specific items.
        - ``inventory: []`` — drop everything from inventory.
        - ``flags: ["*"]`` — keep all flags.
        - ``flags: ["flag_a", ...]`` — keep only specific flags.
        - ``flags: []`` — clear all flags.
        """
        # --- Inventory (of every protagonist) ---
        if carry_over.inventory != ["*"]:
            keep_ids = set(carry_over.inventory)
            for p_id in state.player_controlled_entities:
                for item in state.get_player_inventory(p_id):
                    if item.entity_id not in keep_ids:
                        item.spatial_anchor = None  # sent to limbo

        # --- Flags ---
        if carry_over.flags == ["*"]:
            # Keep all flags: no change.
            pass
        elif carry_over.flags:
            # Keep only specific flags — remove others.
            keep_flags = set(carry_over.flags)
            for flag_name in list(state.flag_book.keys()):
                if flag_name not in keep_flags:
                    del state.flag_book[flag_name]
        else:
            # Empty list: clear all flags.
            state.flag_book.clear()

    def get_available_episodes(self) -> list[Episode]:
        """Return episodes that can be started (no prerequisites unsatisfied)."""
        return [
            self._episodes[eid]
            for eid in self._available_ids
            if eid in self._episodes
        ]

    def goal_evaluator_for(self, episode_id: str) -> "GoalEvaluator":
        """Return a fresh :class:`GoalEvaluator` bound to *episode_id*'s goal.

        Raised ``KeyError`` when *episode_id* is unknown.
        """
        from fortress_engine.engine.goal_evaluator import GoalEvaluator

        return GoalEvaluator(self._episodes[episode_id].goal)

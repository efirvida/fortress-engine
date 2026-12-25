"""Game session bootstrap — the single way to turn a world into a game.

Every front end (CLI, solver, explorer) builds its engine here, so a world is
always interpreted the same way.  Whatever is specific to a world (its
protagonists, plugins, defeat flag, language) comes from ``world.yaml``.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from fortress_engine.engine.episode_manager import EpisodeManager
from fortress_engine.engine.orchestrator import TurnOrchestrator
from fortress_engine.engine.perception import REMEMBERED_TEXTS, perceive
from fortress_engine.engine.state import WorldState
from fortress_engine.entities.entity import Entity, Episode
from fortress_engine.entities.loader import EntityLoader
from fortress_engine.events.event_bus import EventBus
from fortress_engine.plugins.factory import (
    PluginConfig,
    create_narrator,
    create_parser,
)
from fortress_engine.plugins.narrator_interface import NarratorInterface

if TYPE_CHECKING:
    from fortress_engine.persistence.repository import WorldStateRepository


@dataclass(frozen=True)
class GameSession:
    """A world loaded, wired and standing at the start of an episode."""

    orchestrator: TurnOrchestrator
    state: WorldState
    event_bus: EventBus
    narrator: NarratorInterface
    episodes: list[Episode]
    episode_manager: EpisodeManager
    world_config: dict[str, Any]


def _load_protagonists(
    loader: EntityLoader, world_config: dict[str, Any]
) -> list[Entity]:
    """Return the protagonists declared by the world, in declared order."""
    declared: list[str] = world_config["protagonists"]
    if not declared:
        raise ValueError("world.yaml declares no protagonists")
    shared = {e.entity_id: e for e in loader.load_shared_entities()}
    missing = [p_id for p_id in declared if p_id not in shared]
    if missing:
        raise ValueError(f"protagonists not defined in shared/: {missing}")
    return [shared[p_id] for p_id in declared]


def _plugin_config(
    declared: dict[str, Any], override: str | None, **defaults: Any
) -> PluginConfig:
    """Merge the world's plugin choice with an optional override by name."""
    if override is not None and override != declared["plugin"]:
        return PluginConfig(name=override, options=defaults)
    return PluginConfig(
        name=declared["plugin"], options={**defaults, **declared["options"]}
    )


def build_session(
    world_path: str | Path,
    episode_id: str | None = None,
    *,
    parser_name: str | None = None,
    narrator_name: str | None = None,
    single_episode: bool = False,
    output: Callable[[str], None] | None = None,
    repository: WorldStateRepository | None = None,
    seed: int = 0,
    cache: str | Path | None = None,
) -> GameSession:
    """Load the world at *world_path* and start *episode_id*.

    Args:
        episode_id: Defaults to the first episode.
        parser_name / narrator_name: Override the plugins the world declares.
        single_episode: Ignore every other episode, so reaching the goal ends
            the game instead of moving on.
        output: Receives every text the narrator produces, including the ones
            emitted while the episode starts.
        repository: Where games are saved; without it saving is unavailable.
        seed: Where luck starts; the same one repeats the same game.
        cache: A folder of one's own where episodes are kept as read, so
            that a large world starts in a moment the next time.
    """
    loader = EntityLoader(str(world_path))
    world_config = loader.load_world_config()
    vocabulary = loader.load_vocabulary()
    episodes = loader.load_episodes()
    if not episodes:
        raise ValueError("the world has no episodes")

    by_id = {episode.id: episode for episode in episodes}
    if episode_id is None:
        episode_id = episodes[0].id
    if episode_id not in by_id:
        raise ValueError(f"Episode '{episode_id}' not found")

    language = world_config["language"]
    messages = dict(vocabulary.messages) if vocabulary is not None else {}
    parser = create_parser(
        _plugin_config(
            world_config["parser"], parser_name, vocabulary=vocabulary
        ),
        language,
    )
    narrator = create_narrator(
        _plugin_config(
            world_config["narrator"], narrator_name, messages=messages
        ),
        language,
    )
    if world_config["text_fidelity"] == "strict" and not narrator.faithful:
        name = narrator_name or world_config["narrator"]["plugin"]
        raise ValueError(
            f"narrator '{name}' rewrites the texts and the world does not "
            "allow it (text_fidelity: strict)"
        )

    def new_state() -> WorldState:
        protagonists = _load_protagonists(loader, world_config)
        ids = [p.entity_id for p in protagonists]
        return WorldState(
            entities={p.entity_id: p for p in protagonists},
            player_controlled_entities=ids,
            active_protagonist_id=ids[0],
            chance=str(seed),
        )

    state = new_state()

    bus = EventBus()
    narrator.initialize(bus)
    recent: deque[str] = deque(maxlen=REMEMBERED_TEXTS)
    if output is not None:

        def narrate(event: Any) -> None:
            if not narrator.narrates(event.type):
                return
            view = perceive(state, manager.graph, recent)
            text = narrator.handle_event(event, view)
            if text:  # an empty one is a world that prefers silence
                recent.append(text)
                output(text)

        bus.subscribe("*", narrate)

    manager = EpisodeManager(
        [by_id[episode_id]] if single_episode else episodes,
        str(world_path),
        bus,
        cache,
    )
    save_system = None
    if repository is not None:
        from fortress_engine.persistence.event_log import (
            EventSourcingSaveSystem,
        )

        save_system = EventSourcingSaveSystem(
            bus,
            repository,
            manager,
            new_state,
            world_config["world_id"],
            loader.fingerprint(),
        )
    graph = manager.start_episode(episode_id, state)
    orchestrator = TurnOrchestrator(
        state=state,
        graph=graph,
        event_bus=bus,
        parser=parser,
        narrator=narrator,
        goal_evaluator=manager.goal_evaluator_for(episode_id),
        episode_manager=manager,
        save_system=save_system,
        vocabulary=vocabulary,
        world_id=world_config["world_id"],
        defeat_flag=world_config["defeat_flag"],
        undo_levels=world_config["undo_levels"],
    )
    orchestrator.recent = recent
    return GameSession(
        orchestrator=orchestrator,
        state=state,
        event_bus=bus,
        narrator=narrator,
        episodes=episodes,
        episode_manager=manager,
        world_config=world_config,
    )

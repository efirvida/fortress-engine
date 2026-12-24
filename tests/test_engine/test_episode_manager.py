"""Tests for EpisodeManager — RED phase (E1.1).

EpisodeManager loads episodes from disk, applies carry_over between episodes,
and coordinates graph replacement and player teleportation.

All tests follow Strict TDD: RED first (this file), then GREEN in episode_manager.py.
"""

import pytest

from fortress_engine.entities.entity import CarryOver, Episode, Entity, GoalCondition, GoalConditions
from fortress_engine.engine.graph import DualGraphEngine
from fortress_engine.engine.state import WorldState
from fortress_engine.events.event_bus import EventBus
from fortress_engine.events.event_types import (
    EPISODE_STARTED,
    EPISODE_TRANSITION,
    EngineEvent,
)


# ===================================================================
# Helpers — minimal world on disk
# ===================================================================


def _write_yaml(path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def _make_two_episode_world(tmp_path):
    """Create a minimal world with two episodes for transition testing.

    Layout:
        world.yaml
        shared/player.yaml
        episodes/episode-01.yaml
        episode-01/rooms/room_a.yaml
        episode-01/items/key.yaml
        episode-01/macros/door.yaml
        episode-01/actions/pick_up.yaml
        episodes/episode-02.yaml
        episode-02/rooms/room_b.yaml
        episode-02/items/blade.yaml
    """
    base = tmp_path / "test_world"

    _write_yaml(
        base / "world.yaml",
        """\
world_id: "test_world"
name: "Test World"
""",
    )
    _write_yaml(
        base / "shared" / "player.yaml",
        """\
entity_id: "hero"
type: "player"
name: "Hero"
components:
  max_weight: 40
spatial_anchor: null
""",
    )
    _write_yaml(
        base / "episodes" / "episode-01.yaml",
        """\
id: "episode-01"
name: "Part One"
order: 1
description: "Episode one intro."
requires: []
start_anchor: "room_a"
goal:
  conditions:
    - type: "flag_is_set"
      params:
        flag: "won_ep1"
  output: "You completed Part One!"
  side_effects: []
carry_over:
  inventory: ["rusty_key"]
  flags: ["learned_secret"]
""",
    )
    _write_yaml(
        base / "episodes" / "episode-02.yaml",
        """\
id: "episode-02"
name: "Part Two"
order: 2
description: "Episode two intro."
requires: ["episode-01"]
start_anchor: "room_b"
goal:
  conditions:
    - type: "flag_is_set"
      params:
        flag: "won_ep2"
  output: "You completed Part Two!"
  side_effects: []
carry_over:
  inventory: []
  flags: []
""",
    )
    _write_yaml(
        base / "episode-01" / "rooms" / "room_a.yaml",
        """\
entity_id: "room_a"
type: "room"
name: "Room A"
components:
  visited: false
""",
    )
    _write_yaml(
        base / "episode-01" / "items" / "key.yaml",
        """\
entity_id: "rusty_key"
type: "item"
name: "Rusty Key"
components:
  weight: 1
spatial_anchor: "room_a"
""",
    )
    _write_yaml(
        base / "episode-01" / "macros" / "door.yaml",
        """\
- macro_edge_id: "door_a_to_b"
  from_anchor: "room_a"
  to_anchor: "room_b"
  direction: "bidirectional"
  passage_name: "north"
""",
    )
    _write_yaml(
        base / "episode-01" / "actions" / "pick_up.yaml",
        """\
- hyper_edge_id: "pick_key"
  name: "Pick up key"
  priority: 10
  clique:
    subject: "player"
    verb: "coger"
    target: "rusty_key"
  operators:
    - type: "TRANSFER"
      entity: "rusty_key"
      from_container: "room_a"
      to_container: "hero"
  output: "Taken."
""",
    )
    _write_yaml(
        base / "episode-02" / "rooms" / "room_b.yaml",
        """\
entity_id: "room_b"
type: "room"
name: "Room B"
components:
  visited: false
""",
    )
    _write_yaml(
        base / "episode-02" / "items" / "blade.yaml",
        """\
entity_id: "magic_blade"
type: "item"
name: "Magic Blade"
components:
  weight: 3
spatial_anchor: "room_b"
""",
    )

    return base


# ===================================================================
# Constructor / get_available_episodes
# ===================================================================


def test_constructor_stores_episodes(tmp_path):
    """EpisodeManager stores episodes and marks no-requires episodes as available."""
    from fortress_engine.engine.episode_manager import EpisodeManager

    world = _make_two_episode_world(tmp_path)
    from fortress_engine.entities.loader import EntityLoader

    loader = EntityLoader(str(world))
    episodes = loader.load_episodes()
    assert len(episodes) == 2

    bus = EventBus()
    mgr = EpisodeManager(episodes, str(world), bus)
    assert mgr is not None


def test_get_available_episodes(tmp_path):
    """Available episodes are those with empty requires list."""
    from fortress_engine.engine.episode_manager import EpisodeManager

    world = _make_two_episode_world(tmp_path)
    from fortress_engine.entities.loader import EntityLoader

    loader = EntityLoader(str(world))
    episodes = loader.load_episodes()

    bus = EventBus()
    mgr = EpisodeManager(episodes, str(world), bus)

    available = mgr.get_available_episodes()
    available_ids = [ep.id for ep in available]
    assert "episode-01" in available_ids
    # episode-02 requires episode-01, so it's NOT available initially
    assert "episode-02" not in available_ids


# ===================================================================
# start_episode
# ===================================================================


def test_start_episode_loads_graph_and_teleports_player(tmp_path):
    """start_episode loads data from disk, teleports player to start_anchor,
    emits episode_started, and returns a DualGraphEngine."""
    from fortress_engine.engine.episode_manager import EpisodeManager

    world = _make_two_episode_world(tmp_path)
    from fortress_engine.entities.loader import EntityLoader

    loader = EntityLoader(str(world))
    episodes = loader.load_episodes()

    bus = EventBus()
    received: list[EngineEvent] = []
    bus.subscribe("*", lambda e: received.append(e))

    mgr = EpisodeManager(episodes, str(world), bus)

    # Build initial state with hero at null (not placed yet).
    state = WorldState(
        entities={"hero": Entity("hero", "player", "Hero", {"max_weight": 40}, None)},
        player_controlled_entities=["hero"],
        active_protagonist_id="hero",
        current_episode_id="",
        turn_number=0,
    )

    graph = mgr.start_episode("episode-01", state)

    # Graph is returned
    assert isinstance(graph, DualGraphEngine)

    # Player was teleported to start_anchor
    assert state.get_entity("hero").spatial_anchor == "room_a"

    # State was populated with episode entities
    assert state.entity_exists("room_a")
    assert state.entity_exists("rusty_key")

    # episode_started event was emitted
    started_events = [e for e in received if e.type == EPISODE_STARTED]
    assert len(started_events) == 1
    ep = started_events[0]
    assert ep.payload["episode_id"] == "episode-01"
    assert ep.payload["start_anchor_id"] == "room_a"
    assert ep.episode_id == "episode-01"


# ===================================================================
# apply_carry_over
# ===================================================================


def test_apply_carry_over_all(tmp_path):
    """["*"] inventory transfers ALL items; ["*"] flags transfers ALL flags."""
    from fortress_engine.engine.episode_manager import EpisodeManager

    world = _make_two_episode_world(tmp_path)
    bus = EventBus()

    mgr = EpisodeManager([], str(world), bus)

    # Build state with some items in inventory and flags set.
    hero = Entity("hero", "player", "Hero", {"max_weight": 40}, "some_room")
    item1 = Entity("item_1", "item", "Maza", {"weight": 39}, "hero")
    item2 = Entity("item_2", "item", "Escudo", {"weight": 5}, "hero")
    item3 = Entity("item_3", "item", "Piedra", {"weight": 1}, "room_x")

    state = WorldState(
        entities={
            "hero": hero,
            "item_1": item1,
            "item_2": item2,
            "item_3": item3,
        },
        player_controlled_entities=["hero"],
        active_protagonist_id="hero",
        current_episode_id="episode-01",
    )
    state.set_flag("flag_a", True)
    state.set_flag("flag_b", False)
    state.set_flag("flag_c", True)

    carry = CarryOver(inventory=["*"], flags=["*"])
    mgr.apply_carry_over(carry, state)

    # All items in hero's inventory stay (they persist).
    # In practice carry_over applies during transition — items in inventory
    # remain; items NOT in inventory are lost. But for ["*"] inventory, the
    # manager preserves all entities in hero's inventory.
    inv = set(e.entity_id for e in state.get_player_inventory("hero"))
    assert "item_1" in inv
    assert "item_2" in inv
    # item_3 is NOT in hero's inventory — it stays in room_x
    assert "item_3" not in inv

    # All flags persist — flag_book stays intact because ["*"] means "keep all"
    assert state.get_flag("flag_a") is True
    assert state.get_flag("flag_b") is False
    assert state.get_flag("flag_c") is True


def test_apply_carry_over_specific(tmp_path):
    """Specific inventory/flags lists transfer only those items."""
    from fortress_engine.engine.episode_manager import EpisodeManager

    world = _make_two_episode_world(tmp_path)
    bus = EventBus()

    mgr = EpisodeManager([], str(world), bus)

    hero = Entity("hero", "player", "Hero", {"max_weight": 40}, "some_room")
    item1 = Entity("item_1", "item", "Maza", {"weight": 39}, "hero")
    item2 = Entity("item_2", "item", "Escudo", {"weight": 5}, "hero")
    item3 = Entity("item_3", "item", "Piedra", {"weight": 1}, "hero")

    state = WorldState(
        entities={
            "hero": hero,
            "item_1": item1,
            "item_2": item2,
            "item_3": item3,
        },
        player_controlled_entities=["hero"],
        active_protagonist_id="hero",
        current_episode_id="episode-01",
    )
    state.set_flag("flag_a", True)
    state.set_flag("flag_b", True)

    carry = CarryOver(inventory=["item_1"], flags=["flag_a"])
    mgr.apply_carry_over(carry, state)

    inv = set(e.entity_id for e in state.get_player_inventory("hero"))
    # Only item_1 is kept; item_2 and item_3 are removed
    assert "item_1" in inv
    assert "item_2" not in inv
    assert "item_3" not in inv

    # Only flag_a is kept; flag_b is removed
    assert state.get_flag("flag_a") is True
    assert state.get_flag("flag_b") is False  # removed, so defaults to False


def test_apply_carry_over_nothing(tmp_path):
    """Empty inventory/flags lists transfer nothing."""
    from fortress_engine.engine.episode_manager import EpisodeManager

    world = _make_two_episode_world(tmp_path)
    bus = EventBus()

    mgr = EpisodeManager([], str(world), bus)

    hero = Entity("hero", "player", "Hero", {"max_weight": 40}, "some_room")
    item1 = Entity("item_1", "item", "Maza", {"weight": 39}, "hero")
    item2 = Entity("item_2", "item", "Escudo", {"weight": 5}, "hero")

    state = WorldState(
        entities={
            "hero": hero,
            "item_1": item1,
            "item_2": item2,
        },
        player_controlled_entities=["hero"],
        active_protagonist_id="hero",
        current_episode_id="episode-01",
    )
    state.set_flag("flag_a", True)

    carry = CarryOver(inventory=[], flags=[])
    mgr.apply_carry_over(carry, state)

    inv = set(e.entity_id for e in state.get_player_inventory("hero"))
    # Nothing kept — all inventory entities removed
    assert "item_1" not in inv
    assert "item_2" not in inv

    # All flags removed
    assert state.get_flag("flag_a") is False


# ===================================================================
# transition_to_next
# ===================================================================


def test_transition_to_next(tmp_path):
    """transition_to_next applies carry_over, loads new graph,
    teleports player, resets turn_number, and emits episode_transition
    and episode_started."""
    from fortress_engine.engine.episode_manager import EpisodeManager

    world = _make_two_episode_world(tmp_path)
    from fortress_engine.entities.loader import EntityLoader

    loader = EntityLoader(str(world))
    episodes = loader.load_episodes()

    bus = EventBus()
    received: list[EngineEvent] = []
    bus.subscribe("*", lambda e: received.append(e))

    mgr = EpisodeManager(episodes, str(world), bus)

    # Start episode-01 first to set up the state and graph
    state = WorldState(
        entities={"hero": Entity("hero", "player", "Hero", {"max_weight": 40}, None)},
        player_controlled_entities=["hero"],
        active_protagonist_id="hero",
        current_episode_id="",
        turn_number=0,
    )
    state.set_flag("learned_secret", True)
    # Give the hero the rusty_key in inventory
    state.entities["rusty_key"] = Entity("rusty_key", "item", "Rusty Key", {"weight": 1}, "hero")

    graph = mgr.start_episode("episode-01", state)
    assert state.turn_number == 0  # reset by start_episode

    # Now transition to episode-02
    received.clear()
    new_graph = mgr.transition_to_next("episode-01", state, graph)

    # New graph returned
    assert isinstance(new_graph, DualGraphEngine)

    # Player teleported to episode-02 start_anchor
    assert state.get_entity("hero").spatial_anchor == "room_b"

    # turn_number reset
    assert state.turn_number == 0

    # Carry-over applied: rusty_key was in inventory and specified in carry_over
    inv = [e.entity_id for e in state.get_player_inventory("hero")]
    assert "rusty_key" in inv

    # Carry-over flags: learned_secret stays True
    assert state.get_flag("learned_secret") is True

    # Episode transition and start events emitted
    event_types = [e.type for e in received]
    assert EPISODE_TRANSITION in event_types
    assert EPISODE_STARTED in event_types

    trans_events = [e for e in received if e.type == EPISODE_TRANSITION]
    assert len(trans_events) == 1
    assert trans_events[0].payload["from_episode_id"] == "episode-01"
    assert trans_events[0].payload["to_episode_id"] == "episode-02"

    started_events = [e for e in received if e.type == EPISODE_STARTED]
    assert len(started_events) == 1
    assert started_events[0].payload["episode_id"] == "episode-02"


def test_transition_to_next_returns_none_when_no_next_episode(tmp_path):
    """When there is no next episode, transition_to_next returns None."""
    from fortress_engine.engine.episode_manager import EpisodeManager

    world = _make_two_episode_world(tmp_path)
    from fortress_engine.entities.loader import EntityLoader

    loader = EntityLoader(str(world))
    episodes = loader.load_episodes()

    bus = EventBus()
    mgr = EpisodeManager(episodes, str(world), bus)

    state = WorldState(
        entities={"hero": Entity("hero", "player", "Hero", {"max_weight": 40}, None)},
        player_controlled_entities=["hero"],
        active_protagonist_id="hero",
        current_episode_id="",
    )

    # Start episode-02 directly (which has no next episode).
    graph = mgr.start_episode("episode-02", state)

    result = mgr.transition_to_next("episode-02", state, graph)
    assert result is None


# ===================================================================
# unload_graph
# ===================================================================


def test_unload_graph_clears_internals(tmp_path):
    """unload_graph clears the graph's internal data structures."""
    from fortress_engine.engine.episode_manager import EpisodeManager

    world = _make_two_episode_world(tmp_path)
    from fortress_engine.entities.loader import EntityLoader

    loader = EntityLoader(str(world))
    episodes = loader.load_episodes()

    bus = EventBus()
    mgr = EpisodeManager(episodes, str(world), bus)

    state = WorldState(
        entities={"hero": Entity("hero", "player", "Hero", {"max_weight": 40}, None)},
        player_controlled_entities=["hero"],
        active_protagonist_id="hero",
        current_episode_id="",
    )

    graph = mgr.start_episode("episode-01", state)
    # Graph has data
    assert graph.get_edges_from_anchor("room_a") != []

    mgr.unload_graph(graph)

    # After unload, graph internals are empty
    assert graph.get_edges_from_anchor("room_a") == []
    # Hyper edges also gone
    assert graph.get_hyper_edges_for_verb("coger") == []


# ===================================================================
# Episode isolation (tdd.md §3.5, rules E3 and E4)
# ===================================================================


def _started(tmp_path, *, carry, entities=()):
    """Start episode-01 with two protagonists; return (mgr, state, graph)."""
    from fortress_engine.engine.episode_manager import EpisodeManager
    from fortress_engine.entities.loader import EntityLoader

    world = _make_two_episode_world(tmp_path)
    # episode-02 reuses two ids from episode-01 for different entities.
    for kind, eid, name, anchor in (
        ("rooms", "room_a", "Another A", "null"),
        ("items", "rusty_key", "Another Key", "room_b"),
    ):
        _write_yaml(
            world / "episode-02" / kind / f"{eid}.yaml",
            f'entity_id: {eid}\ntype: x\nname: "{name}"\n'
            f"components: {{}}\nspatial_anchor: {anchor}\n",
        )
    episodes = EntityLoader(str(world)).load_episodes()
    episodes[0].carry_over = carry
    mgr = EpisodeManager(episodes, str(world), EventBus())
    state = WorldState(
        entities={
            "hero": Entity("hero", "player", "Hero", {}, None),
            "ally": Entity("ally", "player", "Ally", {}, "room_a"),
        },
        player_controlled_entities=["hero", "ally"],
        active_protagonist_id="hero",
    )
    graph = mgr.start_episode("episode-01", state)
    return mgr, state, graph


def test_transition_inherits_nothing_implicitly(tmp_path):
    mgr, state, graph = _started(tmp_path, carry=CarryOver([], []))
    state.entities["leftover"] = Entity("leftover", "item", "Left", {}, "room_a")
    state.get_entity("rusty_key").spatial_anchor = "hero"
    state.opened_passages.add("some_door")

    mgr.transition_to_next("episode-01", state, graph)

    assert set(state.entities) == {"hero", "ally", "room_a", "room_b", "rusty_key", "magic_blade"}
    assert state.get_entity("room_a").name == "Another A"
    assert state.get_entity("rusty_key").name == "Another Key"
    assert state.get_entity("rusty_key").spatial_anchor == "room_b"
    assert state.opened_passages == set()


def test_carried_item_wins_over_homonym_and_keeps_its_contents(tmp_path):
    mgr, state, graph = _started(tmp_path, carry=CarryOver(["rusty_key"], []))
    state.get_entity("rusty_key").spatial_anchor = "ally"
    state.entities["tag"] = Entity("tag", "item", "Tag", {}, "rusty_key")

    mgr.transition_to_next("episode-01", state, graph)

    assert state.get_entity("rusty_key").name == "Rusty Key"
    assert state.get_entity("rusty_key").spatial_anchor == "ally"
    assert state.get_entity("tag").spatial_anchor == "rusty_key"


def test_carry_over_applies_to_every_protagonist(tmp_path):
    mgr, state, graph = _started(tmp_path, carry=CarryOver([], []))
    state.entities["coin"] = Entity("coin", "item", "Coin", {}, "ally")

    mgr.transition_to_next("episode-01", state, graph)

    assert "coin" not in state.entities


def test_all_protagonists_arrive_at_the_next_start_anchor(tmp_path):
    """Even if their old anchor id also exists in the next episode."""
    mgr, state, graph = _started(tmp_path, carry=CarryOver([], []))

    mgr.transition_to_next("episode-01", state, graph)

    assert state.get_entity("hero").spatial_anchor == "room_b"
    assert state.get_entity("ally").spatial_anchor == "room_b"


def test_idle_protagonist_keeps_a_valid_anchor_on_first_start(tmp_path):
    mgr, state, _ = _started(tmp_path, carry=CarryOver([], []))
    state.get_entity("ally").spatial_anchor = "room_a"

    mgr.start_episode("episode-02", state)

    assert state.get_entity("hero").spatial_anchor == "room_b"
    assert state.get_entity("ally").spatial_anchor == "room_a"


def test_entity_reached_twice_is_kept_once(tmp_path):
    """A protagonist carried by another protagonist does not loop."""
    mgr, state, _ = _started(tmp_path, carry=CarryOver([], []))
    state.get_entity("ally").spatial_anchor = "hero"

    mgr.start_episode("episode-02", state)

    assert state.get_entity("ally").spatial_anchor == "hero"


def test_goal_evaluator_for_is_fresh_and_bound_without_mutation(tmp_path, capsys):
    from dataclasses import asdict
    from fortress_engine.engine.episode_manager import EpisodeManager
    from fortress_engine.engine.goal_evaluator import GoalEvaluator
    from fortress_engine.entities.loader import EntityLoader

    world = _make_two_episode_world(tmp_path)
    episodes = EntityLoader(str(world)).load_episodes()
    definitions_before = [asdict(ep) for ep in episodes]
    bus = EventBus()
    received = []
    bus.subscribe("*", received.append)
    mgr = EpisodeManager(episodes, str(world), bus)
    available_before = mgr.get_available_episodes()
    state = WorldState(current_episode_id="episode-01", turn_number=7)
    state.set_flag("won_ep1", True)
    state_before = state.to_dict()

    first = mgr.goal_evaluator_for("episode-01")
    again = mgr.goal_evaluator_for("episode-01")
    second = mgr.goal_evaluator_for("episode-02")
    assert isinstance(first, GoalEvaluator)
    assert isinstance(again, GoalEvaluator)
    assert isinstance(second, GoalEvaluator)
    assert first is not again
    assert first is not second
    assert again is not second
    assert first.output == again.output == "You completed Part One!"
    assert second.output == "You completed Part Two!"
    assert first.side_effects == again.side_effects == second.side_effects == []
    assert first.check(state) is True
    assert again.check(state) is True
    assert second.check(state) is False
    assert state.to_dict() == state_before

    state.set_flag("won_ep1", False)
    state.set_flag("won_ep2", True)
    updated_before = state.to_dict()
    assert first.check(state) is False
    assert again.check(state) is False
    assert second.check(state) is True
    assert state.to_dict() == updated_before
    assert [asdict(ep) for ep in episodes] == definitions_before
    assert mgr.get_available_episodes() == available_before
    assert len(available_before) == 1
    assert available_before[0] is next(ep for ep in episodes if ep.id == "episode-01")
    assert received == []
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", "")


@pytest.mark.parametrize("unknown_id", ["missing-episode", ""])
def test_goal_evaluator_for_unknown_id_is_exact_and_nonmutating(tmp_path, capsys, unknown_id):
    from dataclasses import asdict
    from fortress_engine.engine.episode_manager import EpisodeManager
    from fortress_engine.entities.loader import EntityLoader

    world = _make_two_episode_world(tmp_path)
    episodes = EntityLoader(str(world)).load_episodes()
    before = [asdict(ep) for ep in episodes]
    bus = EventBus()
    received = []
    bus.subscribe("*", received.append)
    mgr = EpisodeManager(episodes, str(world), bus)
    available = mgr.get_available_episodes()

    with pytest.raises(KeyError) as error:
        mgr.goal_evaluator_for(unknown_id)

    assert error.value.args == (unknown_id,)
    assert [asdict(ep) for ep in episodes] == before
    assert mgr.get_available_episodes() == available
    assert received == []
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", "")

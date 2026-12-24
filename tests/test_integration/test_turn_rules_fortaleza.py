"""Turn and state rules (tdd.md §4.1, §3.5) checked through the real parser and world."""

from pathlib import Path

import pytest

from fortress_engine.autoplay.runtime import GameRuntime

_WORLD = Path(__file__).resolve().parents[2] / "worlds" / "fortaleza"


@pytest.fixture
def rt():
    runtime = GameRuntime(_WORLD, "episode-01")
    runtime.state.get_entity("hero").spatial_anchor = "biblioteca"
    for item in ("espada", "maza"):
        runtime.state.get_entity(item).spatial_anchor = "hero"
    return runtime


@pytest.mark.parametrize("command", ["matar ciclope con espada", "matar ciclope"])
def test_carrying_the_right_weapon_without_naming_it_does_not_kill(rt, command):
    before = rt.state_key()

    result = rt.step(command)

    assert result.ok is False
    assert result.error_code == "no_action"
    assert rt.state_key() == before


def test_naming_the_right_weapon_kills(rt):
    result = rt.step("matar ciclope con maza")

    assert result.ok is True
    assert rt.state.get_flag("ciclope_muerto") is True


def test_gift_needs_its_real_recipient_to_be_named(rt):
    """The right NPC being in the room is not enough to receive a gift."""
    rt.state.get_entity("crunch").spatial_anchor = "biblioteca"
    rt.state.get_entity("pastel_cerezas").spatial_anchor = "hero"

    wrong = rt.step("dar pastel de cerezas a ciclope")

    assert (wrong.ok, wrong.error_code) == (False, "no_action")
    assert rt.state.get_entity("pastel_cerezas").spatial_anchor == "hero"
    assert rt.step("dar pastel de cerezas a crunch").ok is True
    assert rt.state.get_entity("pastel_cerezas").spatial_anchor != "hero"


def test_part_two_does_not_inherit_part_one():
    """Both parts reuse ids for different rooms and items (rule E3)."""
    from fortress_engine.engine.episode_manager import EpisodeManager
    from fortress_engine.engine.state import WorldState
    from fortress_engine.entities.entity import Entity
    from fortress_engine.entities.loader import EntityLoader
    from fortress_engine.events.event_bus import EventBus

    loader = EntityLoader(str(_WORLD))
    manager = EpisodeManager(loader.load_episodes(), str(_WORLD), EventBus())
    state = WorldState(
        entities={"hero": Entity("hero", "player", "Hero", {}, None)},
        player_controlled_entities=["hero"],
        active_protagonist_id="hero",
    )
    graph = manager.start_episode("episode-01", state)
    assert state.get_entity("maza").components["weight"] == 39

    manager.transition_to_next("episode-01", state, graph)

    authored = {
        e.entity_id: e
        for e in loader.load_rooms("episode-02")
        + loader.load_items("episode-02")
        + loader.load_npcs("episode-02")
    }
    assert {k: v for k, v in state.entities.items() if k != "hero"} == authored
    assert state.get_entity("maza").components["weight"] == 37

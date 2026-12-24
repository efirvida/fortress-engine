"""Capacity follows world data, consistently across interactive and solver runtimes."""

from pathlib import Path

import pytest
import yaml

from fortress_engine.autoplay.explorer import BlindExplorer
from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.cli.main import _build_engine
from fortress_engine.events.event_types import ERROR_OUTPUT, TURN_ENDED


@pytest.mark.parametrize("capacity", [{}, {"max_weight": None}, {"max_weight": False}])
@pytest.mark.parametrize("entry", ["runtime", "explorer", "cli"])
def test_unlimited_capacity_through_real_turns(solver_happy: Path, capacity, entry):
    player = solver_happy / "shared" / "player.yaml"
    definition = yaml.safe_load(player.read_text())
    definition["components"] = capacity
    player.write_text(yaml.safe_dump(definition))
    item = solver_happy / "episode-01" / "items" / "rusty_key.yaml"
    definition = yaml.safe_load(item.read_text())
    definition["components"] = {"weight": 10001}
    item.write_text(yaml.safe_dump(definition))
    if entry == "runtime":
        runner = GameRuntime(solver_happy, "episode-01")
        state, bus = runner.state, runner.bus
        execute = lambda: runner.step("coger rusty key")
    elif entry == "explorer":
        runner = BlindExplorer(solver_happy, "episode-01")
        state, bus = runner.state, runner.bus
        execute = lambda: runner._take_if_present("rusty_key")
    else:
        runner = _build_engine(str(solver_happy))
        state, bus = runner.state, runner.event_bus
        execute = lambda: runner.orchestrator.execute_turn("coger rusty key")
    events = []
    bus.subscribe("*", events.append)
    execute()
    assert state.get_entity("rusty_key").spatial_anchor == "hero"
    assert state.get_inventory_weight("hero") == 10001
    assert [event.payload for event in events if event.type == ERROR_OUTPUT] == []
    assert len([event for event in events if event.type == TURN_ENDED]) == 1


@pytest.mark.parametrize("entry", ["runtime", "explorer", "cli"])
def test_generated_player_has_no_numeric_capacity(solver_happy: Path, entry):
    (solver_happy / "shared" / "player.yaml").unlink()
    if entry == "runtime":
        state = GameRuntime(solver_happy, "episode-01").state
    elif entry == "explorer":
        state = BlindExplorer(solver_happy, "episode-01").state
    else:
        state = _build_engine(str(solver_happy)).state
    assert state.get_entity(state.active_protagonist_id).components == {}


@pytest.mark.parametrize("capacity, expected", [(None, None), (False, None), (0, 0), (7, 7)])
def test_explorer_capacity_interpretation(solver_happy: Path, capacity, expected):
    player = solver_happy / "shared" / "player.yaml"
    definition = yaml.safe_load(player.read_text())
    definition["components"] = {"max_weight": capacity}
    player.write_text(yaml.safe_dump(definition))
    explorer = BlindExplorer(solver_happy, "episode-01")
    assert explorer._max_weight() == expected

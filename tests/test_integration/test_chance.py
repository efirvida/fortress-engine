"""Luck that can be repeated (tdd.md §3.4): a die on a table."""

import pytest

from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.autoplay.solver import Solver
from fortress_engine.cli import main as cli
from fortress_engine.engine.session import build_session
from fortress_engine.engine.state import WorldState
from fortress_engine.entities.loader import EntityLoader
from fortress_engine.persistence.sqlite_repository import (
    SQLiteWorldStateRepository,
)
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    world,
)

ROLL = {"type": "FLAG", "flag": "dado", "roll": 6}


@pytest.fixture
def table(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [
        action("Sale {flag:dado}.", verb="usar", target="@none", operators=[ROLL]),
        action("", verb="abrir", target="@none", operators=[
            ROLL, {"type": "TRANSFER", "entity": "pala", "from_container": "casa",
                   "to_container": "player"}]),
        {**action("¡Seis!", verb="mirar", target="@none", operators=[
            {"type": "FLAG", "flag": "fin", "value": True}]),
         "when": [{"type": "flag_compare", "flag": "dado", "op": "eq", "value": 6}]},
    ])
    return world


def game(world, seed, repository=None):  # noqa: F811
    said = []
    session = build_session(world.path, output=said.append, seed=seed,
                            repository=repository)

    def play(*commands):
        said.clear()
        for command in commands:
            session.orchestrator.execute_turn(command)
        return list(said)

    return session, play


def test_the_same_seed_the_same_luck(table):
    def rolls(seed):
        return game(table, seed)[1](*["usar"] * 12)

    assert rolls(1) == rolls(1)
    assert len({tuple(rolls(seed)) for seed in range(8)}) == 8


def test_the_numbers_are_fair():
    state = WorldState(chance="7")
    rolled = [state.roll(6) for _ in range(6000)]
    assert set(rolled) == {1, 2, 3, 4, 5, 6}
    assert all(900 < rolled.count(side) < 1100 for side in range(1, 7))
    assert state.roll(1) == 1


def test_undo_and_again_gives_the_same_number(table):
    session, play = game(table, 3)
    play("usar")
    first = play("usar")
    assert session.orchestrator.undo() is True
    assert play("usar") == first


def test_a_saved_game_keeps_its_luck(table, tmp_path):
    repository = SQLiteWorldStateRepository(tmp_path / "saves.db")
    session, play = game(table, 3, repository)
    play("usar", "usar")
    assert session.orchestrator.save_game("1") is True
    left = session.state.chance
    after = play("usar", "usar", "usar")
    other, replay = game(table, 99, repository)
    assert other.orchestrator.load_game("1") is True
    assert other.state.chance == left
    assert replay("usar", "usar", "usar") == after


def test_the_event_carries_the_number(table):
    session, play = game(table, 3)
    events = []
    session.event_bus.subscribe("flag_set", events.append)
    play("usar")
    assert events[0].payload == {
        "flag_name": "dado", "old_value": False, "hyper_edge_id": None,
        "new_value": session.state.get_flag("dado"),
        "chance": session.state.chance,
    }


def test_a_failed_action_does_not_roll(table):
    session, play = game(table, 3)
    assert play("abrir") == ["No está donde lo buscas."]
    assert session.state.chance == "3"
    assert session.state.get_flag("dado") is False


def test_luck_survives_as_data():
    state = WorldState(chance="5")
    state.roll(6)
    data = state.to_dict()
    assert WorldState.from_dict(data).chance == state.chance
    del data["chance"]  # a snapshot from before
    assert WorldState.from_dict(data).chance == "0"


@pytest.mark.parametrize("operator, problem", [
    ({"roll": 0}, "FLAG 'roll' must be a whole number from 1"),
    ({"roll": True}, "FLAG 'roll' must be a whole number from 1"),
    ({"roll": 2.5}, "FLAG 'roll' must be a whole number from 1"),
    ({"roll": 6, "add": 1}, "FLAG either rolls or sets a value, not both"),
    ({"roll": 6, "value": 1}, "FLAG either rolls or sets a value, not both"),
])
def test_the_world_is_checked(table, operator, problem):
    table.write("episode-01/actions/b.yaml", [
        {**action("", verb="tomar", target="vela", operators=[
            {"type": "FLAG", "flag": "x", **operator}]), "hyper_edge_id": "x"}])
    assert table.problems() == [f"Episode 'episode-01': action 'x': {problem}"]


def test_the_robots_try_their_luck(table):
    loader = EntityLoader(str(table.path))
    verdict = Solver(loader, loader.load_episodes()[0]).solve(max_turns=500)
    assert verdict.completable
    runtime = GameRuntime(table.path, "episode-01")
    for command in verdict.walkthrough:
        runtime.step(command)
    assert runtime.state.get_flag("dado") == 6


@pytest.mark.parametrize("options, seed", [([], 1234), (["--seed", "5"], 5)])
def test_playing_starts_with_a_new_luck(table, monkeypatch, tmp_path, options, seed):
    given = []
    real = cli.build_session
    monkeypatch.setattr(cli, "build_session", lambda *a, **k: (
        given.append(k["seed"]), real(*a, **k))[1])
    monkeypatch.setattr(cli.secrets, "randbits", lambda bits: 1234)
    monkeypatch.setattr("builtins.input", lambda *_: "quit")
    monkeypatch.setattr("sys.argv", [
        "fortress-engine", "run", str(table.path),
        "--saves", str(tmp_path / "s.db"), *options])
    with pytest.raises(SystemExit) as ended:
        cli.main()
    assert (ended.value.code, given) == (0, [seed])

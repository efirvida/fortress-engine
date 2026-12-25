"""Rule T12 (tdd.md §4.1): undoing turns, through the engine a player uses."""

from unittest.mock import patch

import pytest

from fortress_engine.cli.main import main
from fortress_engine.engine.session import build_session
from fortress_engine.entities.loader import EntityLoader
from fortress_engine.persistence import SQLiteWorldStateRepository
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    passage,
    thing,
    world,
)
from tests.test_integration.test_save_and_load import (
    FARO,
    WORLDS,
    Game,
    assert_replay_matches,
    commands,
)

MINE = WORLDS / "la_mina"
CREAK = "Algo cruje en la oscuridad."


@pytest.fixture
def db(tmp_path):
    return tmp_path / "games.db"


@pytest.fixture
def game(db) -> Game:
    return Game(FARO, db)


def test_each_undo_takes_back_one_turn_that_changed_something(game):
    start = game.state.to_dict()
    game.say("tomar llave")
    with_key = game.state.to_dict()
    game.say("tomar trapo", "mirar", "bailar", "inventario", "grupo")
    assert game.say("deshacer") == "Deshecho: «tomar trapo»."
    assert game.state.to_dict() == with_key
    assert game.say("undo") == "Deshecho: «tomar llave»."
    assert game.state.to_dict() == start
    assert game.say("deshacer") == "No hay nada que deshacer."
    assert game.error()["error_code"] == "nothing_to_undo"
    assert game.state.to_dict() == start


def test_undoing_a_move_or_a_switch_says_where_you_are(game):
    game.say("tomar llave", "ir puerta")
    assert game.say("deshacer") == "Deshecho: «ir puerta».\nEntras en la playa."
    game.say("cambiar a bruno")
    assert game.say("deshacer") == (
        "Deshecho: «cambiar a bruno».\nEntras en la playa."
    )
    assert game.state.active_protagonist_id == "nadia"


def test_the_event_and_the_log(game):
    game.say("tomar llave", "tomar trapo", "deshacer")
    [event] = [e for e in game.events if e.type == "turn_undone"]
    assert event.payload == {"command": "tomar trapo", "turn_number": 1}
    assert_replay_matches(game)


def test_only_the_last_turns_are_remembered(game):
    game.session.orchestrator.undo_levels = 2
    game.say("tomar llave", "tomar trapo", "tomar cuaderno", "deshacer", "deshacer")
    assert game.say("deshacer") == "No hay nada que deshacer."
    assert game.state.get_entity("llave").spatial_anchor == "nadia"


def test_undoing_past_a_save_opens_a_branch(game, db):
    game.say("tomar llave", "tomar trapo", "guardar 1")
    game.say("deshacer", "tomar cuaderno", "guardar 2")
    branch = game.state.to_dict()
    assert game.say("deshacer", "deshacer", "guardar 3") == (
        "Partida guardada en la ranura 3."
    )

    def held(slot: int) -> set[str]:
        other = Game(FARO, db)
        other.say(f"cargar {slot}")
        if slot == 2:
            assert other.state.to_dict() == branch
        return {e.entity_id for e in other.state.get_player_inventory("nadia")}

    assert held(1) == {"llave", "trapo"}
    assert held(2) == {"llave", "cuaderno"}
    assert held(3) == set()


def test_loading_forgets_the_past(game):
    game.say("tomar llave", "guardar", "tomar trapo", "cargar")
    assert game.session.orchestrator.can_undo is False
    assert game.say("deshacer") == "No hay nada que deshacer."


def test_a_question_does_not_survive_an_undo(world):  # noqa: F811
    world.write("episode-01/items/i.yaml", [
        thing("k1", "casa", "Llave roja"), thing("k2", "casa", "Llave azul"),
    ])
    world.write("episode-01/actions/a.yaml", [
        action("Usada.", target="*", operators=[{"type": "FLAG", "flag": "n", "add": 1}]),
    ])
    assert world.play("usar vela", "usar llave", "deshacer", "roja") == [
        "Usada.", "¿A cuál te refieres: Llave roja, Llave azul?",
        "Deshecho: «usar vela».", "No conozco la palabra «roja».",
    ]


def test_undoing_the_step_into_the_next_episode():
    session = build_session(WORLDS / "fortaleza")
    session.orchestrator.undo_levels = 1
    for command in commands(WORLDS / "fortaleza", "walkthrough-1.txt"):
        first_graph = session.orchestrator._graph
        before = session.state.to_dict()
        session.orchestrator.execute_turn(command)
    assert session.state.current_episode_id == "episode-02"
    assert session.orchestrator.undo() is True
    assert session.state.to_dict() == before
    assert session.state.current_episode_id == "episode-01"
    assert session.orchestrator._graph is first_graph
    session.orchestrator.execute_turn(command)
    assert session.state.current_episode_id == "episode-02"


def test_a_world_may_not_allow_it(world):  # noqa: F811
    config = {"world_id": "m", "name": "M", "protagonists": ["ana"], "undo_levels": 0}
    world.write("world.yaml", config)
    assert world.play("deshacer") == ["No conozco la palabra «deshacer»."]
    assert world.session.orchestrator.can_undo is False
    world.write("world.yaml", {**config, "undo_levels": -1})
    with pytest.raises(ValueError, match="undo_levels"):
        world.problems()
    assert EntityLoader(str(WORLDS / "fortaleza")).load_world_config()["undo_levels"] == 0


def _run(world_path, lines, capsys) -> list[str]:
    with patch("sys.argv", ["fortress-engine", "run", str(world_path)]), \
         patch("builtins.input", side_effect=[*lines, EOFError]) as read, \
         pytest.raises(SystemExit) as exit_info:
        main()
    assert exit_info.value.code == 0
    _run.read = read.call_count
    return capsys.readouterr().out.splitlines()


def test_death_can_be_undone_in_a_session(capsys):
    said = _run(MINE, ["ir sendero", *["mirar"] * 4, "deshacer", "ir sendero"], capsys)
    assert said[-6:] == [
        CREAK,
        "Das un paso en falso y ya no sabes volver. La abuela te encontrará por la mañana.",
        "Fin del juego.",
        "(Escribe DESHACER para volver atrás.)",
        "Deshecho: «mirar».",
        "Entras en la cabaña.",
    ]


@pytest.mark.parametrize("words, offer", [(["back", "u"], ["Say BACK."]), ([], [])])
def test_a_world_offers_it_in_its_own_words(world, capsys, words, offer):  # noqa: F811
    world.write("shared/vocabulary.yaml", {
        **VOCABULARY,
        "system_commands": {"undo": words},
        "messages": {"system_message.undo_offered": "Say {undo}."},
    })
    world.write("episode-01/actions/a.yaml", [
        action("Boom.", verb="tomar", target="vela", operators=[
            {"type": "FLAG", "flag": "dead", "value": True}])])
    world.write("world.yaml", {
        "world_id": "m", "name": "M", "protagonists": ["ana"], "defeat_flag": "dead"})
    said = _run(world.path, ["tomar vela"], capsys)
    assert said[said.index("Boom."):] == ["Boom.", "Fin del juego.", *offer]


@pytest.mark.parametrize("own, left, reads", [
    ({}, [], 1), ({"quit": ["partir"]}, ["No conozco la palabra «exit»."], 2)])
def test_a_world_may_have_its_own_words_to_leave(world, capsys, own, left, reads):  # noqa: F811
    world.write("shared/vocabulary.yaml", {**VOCABULARY, "system_commands": own})
    said = _run(world.path, ["exit", "partir", "mirar"], capsys)
    assert _run.read == reads
    assert [line for line in said if "exit" in line] == left


def test_leaving_still_ends_the_session(capsys):
    said = _run(MINE, ["tomar farol", "terminar", "mirar"], capsys)
    assert _run.read == 2
    assert not any("DESHACER" in line for line in said)

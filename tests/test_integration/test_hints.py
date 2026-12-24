"""Hints (tdd.md §3.8), asked for through the engine a player uses."""

from pathlib import Path

import pytest

from fortress_engine.engine.session import build_session
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    thing,
    world,
)

WORLDS_DIR = Path(__file__).resolve().parents[2] / "worlds"
NONE = "No hay pistas para este momento."


def episode(*hints, **changes) -> dict:
    return {
        "id": "episode-01", "name": "Uno", "order": 1, "start_anchor": "casa",
        "goal": {"conditions": [{"type": "flag_is_set", "flag": "fin"}]},
        "carry_over": {}, "hints": list(hints), **changes,
    }


HERE = {
    "when": [{"type": "entity_in_room", "entity": "vela", "room": "@anchor"}],
    "texts": ["Mira bien.", "Hay una vela.", "USAR VELA."],
}


def test_each_time_it_says_a_bit_more(world):  # noqa: F811
    world.write("episodes/uno.yaml", episode(HERE, {"texts": ["Vuelve a casa."]}))
    assert world.play("pista", "pista", "hint", "pista", "ir puerta", "pista") == [
        "Mira bien.", "Hay una vela.", "USAR VELA.", "USAR VELA.",
        "Entras en sotano.", "Vuelve a casa.",
    ]
    given = [e.payload for e in world.events if e.type == "hint_given"]
    assert given[1] == {
        "text": "Hay una vela.", "level": 2, "levels": 3, "protagonist_id": "ana",
    }
    assert [p["level"] for p in given] == [1, 2, 3, 3, 1]


def test_asking_changes_nothing(world):  # noqa: F811
    world.write("episodes/uno.yaml", episode(HERE))
    world.play()
    before = world.state.to_dict()
    world.session.orchestrator.execute_turn("pista")
    assert world.state.to_dict() == before
    assert world.session.orchestrator.can_undo is False


def test_when_no_hint_applies(world):  # noqa: F811
    world.write("episodes/uno.yaml", episode(HERE))
    assert world.play("ir puerta", "pista") == ["Entras en sotano.", NONE]
    [error] = [e for e in world.events if e.type == "error_output"]
    assert error.payload == {"error_code": "no_hint", "data": {}, "protagonist_id": "ana"}


def test_a_world_without_hints_has_no_such_command(world):  # noqa: F811
    assert world.play("pista") == ["No conozco la palabra «pista»."]


def test_each_episode_has_its_own(world):  # noqa: F811
    world.write("episodes/uno.yaml", episode({"texts": ["Uno A.", "Uno B."]}))
    world.write("episodes/dos.yaml", episode(
        {"texts": ["Dos A.", "Dos B."]}, id="episode-02", name="Dos", order=2,
        requires=["episode-01"], start_anchor="patio",
        goal={"conditions": [{"type": "flag_is_set", "flag": "fin2"}]},
    ))
    world.write("episode-02/sitios/s.yaml", [thing("patio", None)])
    world.write("episode-01/actions/a.yaml", [
        action("Fin.", target="vela", operators=[{"type": "FLAG", "flag": "fin", "value": True}]),
    ])
    said = world.play("pista", "usar vela", "pista")
    assert (said[0], said[2]) == ("Uno A.", "Dos A.")


def test_mistakes_in_a_hint_are_found(world):  # noqa: F811
    world.write("episodes/uno.yaml", episode(
        HERE, {"when": [{"type": "entity_dead", "entity": "oro"}], "texts": ["x"]}
    ))
    assert world.problems() == [
        "Episode 'episode-01': hint 2 condition 'entity_dead' entity 'oro' "
        "does not exist"
    ]


@pytest.mark.parametrize("hint", [{"texts": []}, {}, {"texts": ["x"], "cuando": []}])
def test_a_hint_must_say_something(world, hint):  # noqa: F811
    world.write("episodes/uno.yaml", episode(hint))
    with pytest.raises(ValueError, match="hints.0"):
        world.problems()


def test_the_mine_can_be_won_by_following_its_hints():
    texts: list[str] = []
    orchestrator = build_session(
        WORLDS_DIR / "la_mina", output=texts.append
    ).orchestrator

    def ask() -> str:
        texts.clear()
        orchestrator.execute_turn("pista")
        return texts[-1]

    for vague, commands in [
        ("La abuela sabe más de lo que cuenta.", ["hablar a abuela"]),
        ("Esa llave abrirá algo.", [
            "abrir cofre con llave", "tomar cuerda", "tomar aceitera",
            "tomar farol", "ir sendero",
        ]),
        ("Ese crujido no augura nada bueno. No te quedes a oscuras.", ["encender farol"]),
        ("El pozo es hondo, pero hay un gancho en el borde.", [
            "atar cuerda a gancho", "tomar cristal azul", "meter cristal azul en vagoneta",
        ]),
        ("A la llama le queda poco.", ["llenar farol con aceitera"]),
        ("La losa espera peso en la vagoneta.", [
            "ir pozo", "tomar cristal rojo", "ir cuerda", "meter cristal rojo en vagoneta",
        ]),
        ("Con dos cristales, la losa ya cede.", [
            "ir losa", "tomar cristal verde", "ir losa", "meter cristal verde en vagoneta",
        ]),
    ]:
        assert ask() == vague
        for command in commands:
            texts.clear()
            orchestrator.execute_turn(command)
    assert texts[-1] == "Has completado la aventura."

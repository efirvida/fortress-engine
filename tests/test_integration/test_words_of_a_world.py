"""Verbs of several words, directions and other names (tdd.md §4.15).

Aboard a ship, where one moves to «proa» and «babor».
"""

import pytest

from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.autoplay.solver import Solver
from fortress_engine.entities.loader import EntityLoader
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    passage,
    thing,
    world,
)

SHIP = {
    **VOCABULARY,
    "verbs": {
        "ir": ["ir", "andar"], "tomar": ["tomar"], "echar": ["echar"],
        "echar abajo": ["derribar", "tirar todo abajo"],
        "echar fuera": ["echar por la borda"],
    },
    "directions": {"proa": ["p"], "babor": ["b"]},
}


@pytest.fixture
def ship(world):  # noqa: F811
    world.write("shared/vocabulary.yaml", SHIP)
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "proa", requires_item="pala"), passage("p2", "Escotilla"),
    ])
    world.write("episode-01/actions/a.yaml", [
        action("abajo {said_target}", verb="echar abajo", target="*"),
        action("fuera {said_target}", verb="echar fuera", target="*"),
        action("echar {said_target}", verb="echar", target="*"),
        action("Por ahí no.", verb="ir", target="@absent"),
    ])
    return world


def test_verbs_of_several_words(ship):
    assert ship.play(
        "echar abajo la vela", "echar la vela abajo", "echar vela fuera",
        "tirar todo abajo vela", "derribar vela", "echar vela",
        "echar por la borda vela", "echar vela por la borda",
    ) == [
        "abajo vela", "abajo vela", "fuera vela", "abajo vela", "abajo vela",
        "echar vela", "fuera vela", "fuera vela",
    ]


def test_a_verb_of_several_words_alone(ship):
    assert ship.play("echar abajo") == ["Falta decir qué quieres echar abajo."]


@pytest.mark.parametrize("command", ["proa", "p", "P", "ir p", "andar a proa", "ir proa"])
def test_a_direction_is_moving(ship, command):
    if command == "andar a proa":
        ship.write("shared/vocabulary.yaml", {
            **SHIP, "stopwords": ["a"], "prepositions": {"instrument": ["con"]}})
    assert ship.play(command) == ["Entras en sotano."]


@pytest.mark.parametrize("command", ["dentro", "ir dentro", "en", "ir en"])
def test_a_direction_may_be_a_preposition_or_a_stopword(ship, command):
    ship.write("shared/vocabulary.yaml", {
        **SHIP, "stopwords": ["en"],
        "prepositions": {"instrument": ["con"], "recipient": ["dentro"]},
        "directions": {"proa": ["dentro", "en"]},
    })
    assert ship.play(command) == ["Entras en sotano."]


def test_the_way_keeps_its_conditions(ship):
    ship.write("episode-01/cosas/pala.yaml", thing("pala", "casa"))
    assert ship.play("p") == ["No puedes pasar por proa aún."]
    assert ship.where("ana") == "casa"


def test_no_way_there(ship):
    assert ship.play("babor", "b", "ir b") == ["Por ahí no."] * 3


def test_a_direction_is_not_a_thing(ship):
    ship.write("episode-01/cosas/vela.yaml", thing("vela", "casa", "vela de proa"))
    assert ship.play("p") == ["Entras en sotano."]


def test_directions_need_a_way_to_move(ship):
    ship.write("shared/vocabulary.yaml", {**SHIP, "movement_verbs": []})
    with pytest.raises(ValueError, match="directions need a movement verb"):
        EntityLoader(str(ship.path)).load_vocabulary()


def test_other_names(ship):
    ship.write("episode-01/cosas/vela.yaml", thing(
        "vela", "casa", "vela mayor", aliases=["trapo", "Lona blanca"]))
    ship.write("episode-01/cosas/saco.yaml", thing(
        "saco", "casa", aliases=["Trapo", "bulto de lona gris"]))
    ship.write("episode-01/actions/a.yaml", [action("{name}", verb="tomar", target="*")])
    assert ship.play(
        "tomar mayor", "tomar lona blanca", "tomar lona", "tomar gris",
        "tomar saco", "tomar cabo",
    ) == ["vela mayor", "vela mayor", "vela mayor", "saco", "saco", "No ves «cabo» por aquí."]
    assert ship.play("tomar trapo", "mayor") == [
        "¿A cuál te refieres: saco, vela mayor?", "vela mayor",
    ]


def test_the_nearest_alias_wins(ship):
    for name, where in (("vela", "casa"), ("saco", "ana")):
        ship.write(f"episode-01/cosas/{name}.yaml", thing(name, where, aliases=["trapo"]))
    ship.write("episode-01/actions/a.yaml", [action("{name}", verb="tomar", target="*")])
    assert ship.play("tomar trapo") == ["vela"]


def test_the_first_that_fits_looks_at_other_names(ship):
    ship.write("shared/vocabulary.yaml", {**SHIP, "name_choice": "first"})
    ship.write("episode-01/cosas/vela.yaml", thing("vela", "casa", aliases=["trapo"]))
    ship.write("episode-01/actions/a.yaml", [action("{name}", verb="tomar", target="*")])
    assert ship.play("tomar trapo", "p") == ["vela", "Entras en sotano."]


def test_other_names_are_a_list(ship):
    ship.write("episode-01/cosas/vela.yaml", thing("vela", "casa", aliases="trapo"))
    with pytest.raises(ValueError, match="'aliases' must be a list of names"):
        EntityLoader(str(ship.path)).load_entities("episode-01")


def test_the_robots_speak_it(ship):
    ship.write("episode-01/actions/a.yaml", [
        action("cae", verb="echar abajo", target="vela", operators=[
            {"type": "FLAG", "flag": "fin", "value": True}]),
    ])
    loader = EntityLoader(str(ship.path))
    verdict = Solver(loader, loader.load_episodes()[0]).solve(max_turns=500)
    assert verdict.walkthrough == ["echar abajo vela"]
    assert GameRuntime(ship.path, "episode-01").step("ir proa").ok

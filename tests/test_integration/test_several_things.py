"""One command about several things (tdd.md §4.15).

A workshop: a saw, a hammer, nails that cannot be lifted.
"""

import pytest

from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    thing,
    world,
)

GO = [{"type": "TRANSFER", "entity": "*", "to_container": "player"}]


@pytest.fixture
def shop(world):  # noqa: F811
    world.write("shared/vocabulary.yaml", {
        **VOCABULARY, "conjunctions": ["y", ","], "all_words": ["todo"],
        "pronouns": ["eso"],
    })
    for name in ("sierra", "martillo"):
        world.write(f"episode-01/cosas/{name}.yaml", thing(name, "casa", loose=True))
    world.write("episode-01/cosas/yunque.yaml", thing("yunque", "casa", portable=False))
    world.write("episode-01/actions/a.yaml", [
        action("Tuyo.", verb="tomar", target="*", operators=GO),
        action("No hay nada suelto.", verb="tomar", target="@all"),
        action("Dejado.", verb="dejar", target="*", operators=[
            {"type": "TRANSFER", "entity": "*", "to_container": "@anchor"}]),
        action("Golpeas con {said_instrument}.", verb="usar", target="*",
               instrument="*"),
        action("Tic.", verb="@tick"),
    ])
    return world


EACH = {**action("", verb="@each tomar", target="*"), "when": [
    {"type": "entity_has_component", "entity": "@target", "component": "loose",
     "value": True},
    {"type": "entity_not_in_room", "entity": "@target", "room": "player"}]}


def test_each_has_its_answer_and_time_passes_once(shop):
    assert shop.play("tomar sierra y martillo") == ["sierra: Tuyo.|martillo: Tuyo.|Tic."]
    ended = [e.payload for e in shop.events if e.type == "turn_ended"]
    assert len(ended) == 1 and ended[0]["actions_resolved"] == 2
    assert shop.where("sierra") == shop.where("martillo") == "ana"


def test_one_failing_does_not_stop_the_others(shop):
    assert shop.play("tomar yunque, luna y sierra") == [
        "yunque: Usted no puede cargar con eso.|luna: No ves «luna» por aquí."
        "|sierra: Tuyo.|Tic.",
    ]


def test_nothing_answers(shop):
    assert shop.play("tomar luna y sol") == [
        "luna: No ves «luna» por aquí.|sol: No ves «sol» por aquí.",
    ]


def test_a_dangling_word_is_a_single_thing(shop):
    assert shop.play("tomar sierra y", "dejar , sierra", "tomar y") == [
        "Tuyo.|Tic.", "Dejado.|Tic.", "Falta decir qué quieres tomar.",
    ]


def test_a_name_with_the_word_is_one_thing(shop):
    shop.write("episode-01/cosas/sierra.yaml", thing("sierra", "casa", "pan y queso"))
    assert shop.play("tomar pan y queso") == ["Tuyo.|Tic."]


def test_the_instrument_is_for_all_of_them(shop):
    assert shop.play("usar sierra y yunque con pala") == [
        "sierra: Golpeas con pala.|yunque: Golpeas con pala.|Tic.",
    ]


def test_an_ambiguous_one_can_be_cleared_up(shop):
    shop.write("episode-01/cosas/sierra.yaml", thing("sierra", "casa", "sierra vieja"))
    shop.write("episode-01/cosas/vela.yaml", thing("vela", "casa", "vela vieja"))
    assert shop.play("tomar martillo y vieja", "vela") == [
        "martillo: Tuyo.|vieja: ¿A cuál te refieres: sierra vieja, vela vieja?|Tic.",
        "Tuyo.|Tic.",
    ]


def test_defeat_stops_the_rest(shop):
    shop.write("episode-01/actions/b.yaml", [
        action("Explota.", verb="tomar", target="sierra", priority=9, operators=[
            {"type": "FLAG", "flag": "player_dead", "value": True}])])
    assert shop.play("tomar sierra y martillo") == ["sierra: Explota.|Fin del juego."]
    assert shop.where("martillo") == "casa"


def test_everything_one_by_one(shop):
    shop.write("episode-01/actions/b.yaml", [EACH])
    assert shop.problems() == []
    assert shop.play("tomar todo", "tomar todo", "dejar sierra", "dejar martillo",
                     "tomar todo") == [
        "martillo: Tuyo.|sierra: Tuyo.|Tic.", "No hay nada suelto.|Tic.",
        "Dejado.|Tic.", "Dejado.|Tic.", "martillo: Tuyo.|sierra: Tuyo.|Tic.",
    ]


def test_everything_may_be_one(shop):
    shop.write("episode-01/actions/b.yaml", [EACH])
    assert shop.play("tomar sierra", "tomar todo")[1] == "martillo: Tuyo.|Tic."


def test_without_rules_everything_is_as_before(shop):
    assert shop.play("tomar todo") == ["No hay nada suelto.|Tic."]


def test_undo_takes_them_all_back(shop):
    shop.play("tomar sierra y martillo")
    assert shop.session.orchestrator.undo() is True
    assert shop.where("sierra") == shop.where("martillo") == "casa"

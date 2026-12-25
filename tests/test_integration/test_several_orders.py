"""Several orders at once, repetition and pronouns (tdd.md §4.15).

A kitchen: a pot, a spoon and one who keeps the time.
"""

import pytest

from fortress_engine.entities.loader import EntityLoader
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    passage,
    thing,
    world,
)

WORDS = {
    **VOCABULARY,
    "order_separators": ["luego", "."],
    "repeat_words": ["otra", "Otra vez"],
    "pronouns": ["lo", "Ésa"],
}


@pytest.fixture
def kitchen(world):  # noqa: F811
    world.write("shared/vocabulary.yaml", WORDS)
    world.write("episode-01/cosas/olla.yaml", thing("olla", "casa", "olla de cobre"))
    world.write("episode-01/actions/a.yaml", [
        action("Tomas {name}.", verb="tomar", target="*", operators=[
            {"type": "TRANSFER", "entity": "*", "to_container": "player"}]),
        action("Dejas {said_target}.", verb="dejar", target="*", operators=[
            {"type": "TRANSFER", "entity": "*", "to_container": "@anchor"}]),
        action("Golpe {flag:golpes}.", verb="usar", target="@none", operators=[
            {"type": "FLAG", "flag": "golpes", "add": 1}]),
        action("Usas {said_instrument} en {name}.", verb="usar", target="*",
               instrument="*"),
        action("Rompes el mundo.", verb="abrir", target="olla", operators=[
            {"type": "FLAG", "flag": "fin", "value": True}]),
    ])
    world.write("episode-01/macros/m.yaml", [passage("p1", "abajo")])
    return world


def test_one_turn_for_each_order(kitchen):
    assert kitchen.play("tomar vela luego usar. tomar olla LUEGO ir abajo") == [
        "Tomas vela.|Golpe 1.|Tomas olla de cobre.|Entras en sotano.",
    ]
    assert [e.type for e in kitchen.events].count("turn_ended") == 4


def test_a_word_is_not_cut_in_the_middle(kitchen):
    kitchen.write("episode-01/cosas/olla.yaml", thing("olla", "casa", "luegote"))
    assert kitchen.play("tomar luegote") == ["Tomas luegote."]


def test_empty_orders_do_not_count(kitchen):
    assert kitchen.play(". usar . . luego usar.") == ["Golpe 1.|Golpe 2."]
    assert kitchen.play(" . ") == ["No conozco la palabra «.»."]


def test_what_fails_stops_the_rest(kitchen):
    assert kitchen.play("usar. tomar luna. usar", "usar") == [
        "Golpe 1.|No ves «luna» por aquí.", "Golpe 2.",
    ]


def test_the_end_stops_the_rest(kitchen):
    said = kitchen.play("abrir olla. usar")
    assert said[0].startswith("Rompes el mundo.") and "Golpe" not in said[0]


def test_the_same_again(kitchen):
    assert kitchen.play("usar", "otra", " OTRA VEZ ", "tomar vela. otra") == [
        "Golpe 1.", "Golpe 2.", "Golpe 3.", "Tomas vela.|Tomas vela.",
    ]


def test_nothing_to_repeat(kitchen):
    assert kitchen.play("otra") == ["No conozco la palabra «otra»."]


def test_undo_takes_back_one_order(kitchen):
    kitchen.play("usar. usar")
    assert kitchen.session.orchestrator.undo() is True
    assert kitchen.state.get_flag("golpes") == 1


def test_a_pronoun_is_the_last_thing_named(kitchen):
    assert kitchen.play(
        "tomar cobre", "dejar lo", "tomar vela", "usar", "dejar esa",
        "usar pala con lo",
    ) == [
        "Tomas olla de cobre.", "Dejas olla de cobre.", "Tomas vela.",
        "Golpe 1.", "Dejas vela.", "Usas vela en pala.",
    ]


def test_a_pronoun_out_of_reach(kitchen):
    assert kitchen.play("tomar lo") == ["No ves «lo» por aquí."]
    assert kitchen.play("dejar olla", "ir abajo", "tomar lo") == [
        "Dejas olla.", "Entras en sotano.", "No ves «lo» por aquí.",
    ]


def test_without_the_words_nothing_changes(kitchen):
    kitchen.write("shared/vocabulary.yaml", VOCABULARY)
    assert kitchen.play("usar", "otra", "tomar vela. usar") == [
        "Golpe 1.", "No conozco la palabra «otra».",
        "No ves «vela. usar» por aquí.",
    ]


def test_a_pronoun_cannot_be_a_stopword(kitchen):
    kitchen.write("shared/vocabulary.yaml", {**WORDS, "stopwords": ["lo", "la"]})
    with pytest.raises(ValueError, match=r"pronouns that are stopwords: \['lo'\]"):
        EntityLoader(str(kitchen.path)).load_vocabulary()

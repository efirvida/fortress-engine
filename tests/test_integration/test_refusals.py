"""What a passage says when it does not let through (tdd.md §3.3)."""

import pytest

from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    passage,
    world,
)


def gated(**fields):
    return passage("p1", "tunel", **fields)


@pytest.mark.parametrize("gate", [
    {"requires_item": "vela"},
    {"forbids_item": "pala"},
    {"requires_flag": "permiso"},
    {"when": [{"type": "flag_is_set", "flag": "permiso"}]},
])
def test_its_own_words(world, gate):  # noqa: F811
    world.write("episode-01/macros/m.yaml", [
        gated(refusal="El {túnel} es estrecho.", **gate)])
    assert world.play("ir tunel") == ["El {túnel} es estrecho."]
    assert world.where("ana") == "casa"


def test_the_general_message_without_them(world):  # noqa: F811
    world.write("episode-01/macros/m.yaml", [gated(requires_flag="permiso")])
    assert world.play("ir tunel") == ["No puedes pasar por tunel aún."]


def test_not_told_when_it_lets_through(world):  # noqa: F811
    world.write("episode-01/macros/m.yaml", [
        gated(refusal="No.", requires_item="pala")])
    assert world.play("ir tunel") == ["Entras en sotano."]


def test_a_deadly_passage_kills_all_the_same(world):  # noqa: F811
    world.write("episode-01/macros/m.yaml", [
        gated(refusal="No.", requires_item="vela", death_message="Te hundes.")])
    assert world.play("ir tunel") == ["Te hundes.\nFin del juego."]


def test_words_still_open_a_closed_passage(world):  # noqa: F811
    world.write("episode-01/macros/m.yaml", [
        gated(refusal="No.", open=False, requires_text="luz")])
    assert world.play("ir tunel") == ["tunel está cerrada."]

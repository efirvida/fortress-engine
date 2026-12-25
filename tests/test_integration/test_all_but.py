"""«Everything but this» (tdd.md §4.15)."""

import pytest

from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    thing,
    world,
)

ALL = {"type": "TRANSFER", "entity": "@all", "from_container": "@anchor",
       "to_container": "player"}


@pytest.fixture
def attic(world):  # noqa: F811
    world.write("shared/vocabulary.yaml", {
        **VOCABULARY, "conjunctions": ["y"], "except_words": ["menos"]})
    for name in ("copa", "gato"):
        world.write(f"episode-01/cosas/{name}.yaml", thing(name, "casa"))
    world.write("episode-01/actions/a.yaml", [
        action("Todo.", 1, [ALL], verb="tomar", target="@all"),
        action("Usas {name}.", target="*"),
        action("", verb="@each usar", target="*"),
        action("Nada.", target="@all"),
    ])
    return world


def test_what_is_left_out_stays(attic):
    assert attic.play("tomar todo menos la vela y el gato") == ["Todo."]
    assert [attic.where(t) for t in ("vela", "gato", "copa")] == [
        "casa", "casa", "ana"]


def test_one_by_one(attic):
    assert attic.play("usar todo menos la vela y la pala") == [
        "copa: Usas copa.|gato: Usas gato."]
    assert attic.play("usar todo menos vela y pala y copa y gato") == ["Nada."]


def test_what_is_not_here_needs_no_leaving_out(attic):
    assert attic.play("tomar todo menos el unicornio", "tomar todo menos") == [
        "Todo.", "No tienes nada."]
    assert attic.where("vela") == "ana"


def test_only_after_everything(attic):
    assert attic.play("tomar menos vela") == ["No ves «menos vela» por aquí."]

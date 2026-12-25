"""Whoever acts by themselves can use the place where they are (tdd.md, T11)."""

import pytest

from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    thing,
    world,
)
from tests.test_integration.test_tick_rules import tick

GIVE = {"type": "TRANSFER", "entity": "moneda", "to_container": "@subject_anchor"}
TAKE = {"type": "TRANSFER", "entity": "@all", "from_container": "@subject_anchor",
        "to_container": "saco"}


@pytest.fixture
def magpie(world):  # noqa: F811
    """A magpie in the cellar while the protagonist stays in the house."""
    world.write("episode-01/cosas/urraca.yaml",
                thing("urraca", "sotano", portable=False))
    world.write("episode-01/cosas/moneda.yaml", thing("moneda", "urraca"))
    world.write("episode-01/cosas/saco.yaml", thing("saco", "casa"))
    world.write("episode-01/actions/a.yaml", [action("Miras.", target="@none")])
    return world


def places(world, *ids):
    return [world.state.get_entity(i).spatial_anchor for i in ids]


def test_it_is_the_place_of_the_subject(magpie):
    magpie.write("episode-01/actions/b.yaml", [tick("", [GIVE], subject="urraca")])
    assert magpie.problems() == []
    assert magpie.play("usar") == ["Miras."]
    assert places(magpie, "moneda", "ana") == ["sotano", "casa"]


def test_everything_there(magpie):
    magpie.write("episode-01/cosas/hoja.yaml", thing("hoja", "sotano"))
    magpie.write("episode-01/actions/b.yaml", [tick("", [TAKE], subject="urraca")])
    magpie.play("usar")
    assert places(magpie, "hoja", "urraca", "vela") == ["saco", "saco", "casa"]


def test_without_a_subject_it_is_the_protagonists(magpie):
    magpie.write("episode-01/actions/b.yaml", [tick("", [GIVE])])
    assert magpie.problems() == []
    magpie.play("usar")
    assert places(magpie, "moneda") == ["casa"]


def test_the_place_does_not_change_while_it_acts(magpie):
    leave = {"type": "TRANSFER", "entity": "urraca", "to_container": "casa"}
    magpie.write("episode-01/actions/b.yaml",
                 [tick("Llega {name}.", [leave, GIVE], subject="urraca")])
    assert magpie.play("usar") == ["Miras.|Llega urraca."]
    assert places(magpie, "urraca", "moneda") == ["casa", "sotano"]


def test_only_rules_of_the_turn_have_it(magpie):
    magpie.write("episode-01/actions/b.yaml",
                 [action("x", verb="tomar", target="vela", operators=[GIVE])])
    assert magpie.problems() == [
        "Episode 'episode-01': action 'x': TRANSFER to_container "
        "'@subject_anchor' names nobody for sure"]



def test_undoing_it(magpie):
    magpie.write("episode-01/actions/b.yaml", [tick("", [GIVE], subject="urraca")])
    magpie.play("usar")
    assert places(magpie, "moneda") == ["sotano"]
    magpie.session.orchestrator.execute_turn("deshacer")
    assert places(magpie, "moneda") == ["urraca"]

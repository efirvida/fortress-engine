"""Is anything of that kind in there? (tdd.md §4.5): a basket of apples."""

import pytest

from fortress_engine.engine.conditions import holds
from fortress_engine.entities.entity import GoalCondition
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    thing,
    world,
)

NO_RIPE = {"type": "container_has_none", "room": "@target",
           "component": "madura", "value": True}


@pytest.fixture
def orchard(world):  # noqa: F811
    world.write("episode-01/cosas/cesta.yaml", thing("cesta", "casa"))
    world.write("episode-01/cosas/verde.yaml",
                thing("verde", "cesta", madura=False))
    world.write("episode-01/cosas/roja.yaml", thing("roja", "ana", madura=True))
    world.write("episode-01/actions/a.yaml", [
        {**action("Ninguna madura.", priority=2, target="*"), "when": [NO_RIPE]},
        action("Alguna madura.", target="*"),
        action("Dentro.", verb="mirar", target="@none", operators=[
            {"type": "TRANSFER", "entity": "roja", "to_container": "cesta"}]),
    ])
    return world


def test_it_looks_at_what_is_there(orchard):
    assert orchard.problems() == []
    assert orchard.play("usar cesta", "mirar", "usar cesta", "usar vela") == [
        "Ninguna madura.", "Dentro.", "Alguna madura.", "Ninguna madura.",
    ]


def test_not_inside_other_things(orchard):
    orchard.play("mirar")
    ripe = {"room": "casa", "component": "madura", "value": True}
    assert holds(GoalCondition("container_has_none", ripe), orchard.state)


def test_an_incomplete_question_never_holds(orchard):
    orchard.play("mirar")
    asked = GoalCondition("container_has_none", {"room": "vela"})
    assert holds(asked, orchard.state) is False


@pytest.mark.parametrize("missing", ["room", "component", "value"])
def test_it_needs_everything(orchard, missing):
    condition = {k: v for k, v in NO_RIPE.items() if k != missing}
    orchard.write("episode-01/actions/b.yaml", [
        {**action("x", verb="tomar", target="*"), "when": [condition]}])
    assert orchard.problems() == [
        "Episode 'episode-01': action 'x' condition 'container_has_none' "
        f"lacks '{missing}'"]

"""``entity: "@anchor"`` is the place where the protagonist is (tdd.md §3.4)."""

import pytest

from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.autoplay.solver import Solver
from fortress_engine.entities.loader import EntityLoader
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    passage,
    thing,
    world,
)

PAINT = {"type": "TRANSFORM", "entity": "@anchor", "component": "color",
         "old_value": "gris", "new_value": "azul"}


@pytest.fixture
def house(world):  # noqa: F811
    for place in ("casa", "sotano"):
        world.write(f"episode-01/sitios/{place}.yaml", thing(place, None, color="gris"))
    world.write("episode-01/macros/m.yaml", [passage("p1", "abajo")])
    world.write("episode-01/actions/a.yaml", [
        action("Ahora es {color}.", verb="usar", target="@none", operators=[PAINT]),
        action("{color}", verb="mirar", target="@none"),
        action("Pintas al caer.", verb="abrir", target="@none", operators=[
            {"type": "TELEPORT", "entity": "player", "to_anchor": "sotano"}, PAINT]),
    ])
    return world


def test_the_place_changes_and_only_it(house):
    assert house.play("usar", "mirar", "ir abajo", "mirar") == [
        "Ahora es azul.", "azul", "Entras en sotano.", "gris",
    ]


def test_it_is_the_place_at_that_moment(house):
    house.play("abrir")
    assert [e.payload["entity_id"] for e in house.events
            if e.type == "entity_transformed"] == ["sotano"]


def test_validate_and_the_robots_agree(house):
    house.write("episodes/uno.yaml", {
        "id": "episode-01", "name": "Uno", "order": 1, "start_anchor": "casa",
        "goal": {"conditions": [{
            "type": "entity_has_component", "entity": "sotano",
            "component": "color", "value": "azul"}]},
        "carry_over": {},
    })
    assert house.problems() == []
    loader = EntityLoader(str(house.path))
    verdict = Solver(loader, loader.load_episodes()[0]).solve(max_turns=500)
    assert verdict.completable
    runtime = GameRuntime(house.path, "episode-01")
    for command in verdict.walkthrough:
        runtime.step(command)
    assert runtime.state.get_entity("sotano").components["color"] == "azul"

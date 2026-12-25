"""Containers that hold up to a weight (tdd.md §4.1): a crate of apples."""

import pytest

from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    thing,
    world,
)

PUT = action("Dentro.", target="*", context="*", operators=[
    {"type": "TRANSFER", "entity": "*", "to_container": "@context"}])


@pytest.fixture
def orchard(world):  # noqa: F811
    def put(name, where="casa", **components):
        world.write(f"episode-01/cosas/{name}.yaml", thing(name, where, **components))

    world.put = put
    put("caja", weight=1, max_weight=5, reach_inside=True)
    put("bolsa", weight=1, reach_inside=True)
    put("manzana", weight=3)
    put("pera", weight=2)
    put("uva", weight=1)
    world.write("episode-01/actions/a.yaml", [
        PUT,
        action("La tienes.", verb="tomar", target="*", operators=[
            {"type": "TRANSFER", "entity": "*", "to_container": "player"}]),
    ])
    return world


def failure(world):
    (event,) = [e for e in world.events if e.type == "error_output"]
    return event.payload["data"]


def test_it_holds_up_to_its_limit(orchard):
    assert orchard.play(
        "usar manzana a caja", "usar pera a caja", "usar uva a caja",
    ) == ["Dentro.", "Dentro.", "No cabe."]
    assert [orchard.where(x) for x in ("manzana", "pera", "uva")] == [
        "caja", "caja", "casa"]
    assert failure(orchard) == {
        "op_code": "no_room", "entity_id": "uva", "container_id": "caja",
        "current_weight": 5, "item_weight": 1, "max_capacity": 5}


def test_what_a_thing_holds_counts(orchard):
    orchard.put("pera", "bolsa", weight=2)
    assert orchard.play(
        "usar manzana a caja", "usar bolsa a caja") == ["Dentro.", "No cabe."]


def test_what_is_already_inside_counts_once(orchard):
    orchard.put("bolsa", "caja", weight=1, reach_inside=True)
    orchard.put("manzana", "bolsa", weight=3)
    assert orchard.play("usar manzana a caja") == ["Dentro."]
    assert orchard.where("manzana") == "caja"


def test_a_carried_container_has_its_own_limit(orchard):
    assert orchard.play(
        "tomar caja", "usar manzana a caja", "usar bolsa a caja",
        "usar pera a caja",
    ) == ["La tienes.", "Dentro.", "Dentro.", "No cabe."]


@pytest.mark.parametrize("limit", [None, False])
def test_without_limit_everything_fits(orchard, limit):
    orchard.put("caja", weight=1, max_weight=limit)
    orchard.put("manzana", weight=3000)
    assert orchard.play("usar manzana a caja") == ["Dentro."]


def test_nothing_with_weight_fits_in_zero(orchard):
    orchard.put("caja", weight=1, max_weight=0)
    assert orchard.play("usar uva a caja") == ["No cabe."]


def test_weights_must_be_numbers(orchard):
    orchard.put("uva", weight="poco")
    orchard.put("caja", weight=1.5, max_weight=True)
    orchard.write("shared/ana.yaml", thing("ana", None, max_weight=[3]))
    assert orchard.problems() == [
        "Shared entity 'ana' has max_weight [3]: it must be a number",
        "Episode 'episode-01': entity 'caja' has max_weight True: "
        "it must be a number",
        "Episode 'episode-01': entity 'uva' has weight 'poco': "
        "it must be a number",
    ]

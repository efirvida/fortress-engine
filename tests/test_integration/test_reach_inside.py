"""Things inside things: seen and used only while they are open (tdd.md §4.4).

A sewing room: a basket in the room, a box in the basket, a button in the box.
"""

import pytest

from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.autoplay.solver import Solver
from fortress_engine.engine.graph import DualGraphEngine
from fortress_engine.engine.perception import perceive
from fortress_engine.engine.state import WorldState
from fortress_engine.entities.entity import Entity
from fortress_engine.entities.loader import EntityLoader
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    thing,
    world,
)

TAKE = action("Lo tienes.", verb="tomar", target="*", operators=[
    {"type": "TRANSFER", "entity": "*", "to_container": "player"}])
PUT = action("Dentro.", target="*", context="*", operators=[
    {"type": "TRANSFER", "entity": "*", "to_container": "@context"}])


def lid(verb, opened):
    return action("Dentro: {inside}.", verb=verb, target="*", priority=2, operators=[
        {"type": "TRANSFORM", "entity": "*", "component": "reach_inside",
         "old_value": not opened, "new_value": opened}])


@pytest.fixture
def sewing(world):  # noqa: F811
    world.write("shared/vocabulary.yaml", {
        **VOCABULARY,
        "verbs": {v: [v] for v in (*VOCABULARY["verbs"], "destapar", "tapar")},
    })
    world.write("shared/ana.yaml", thing("ana", None, max_weight=10))
    world.write("episode-01/cosas/cesta.yaml", thing("cesta", "casa", weight=1, reach_inside=False))
    world.write("episode-01/cosas/caja.yaml", thing("caja", "cesta", weight=1, reach_inside=False))
    world.write("episode-01/cosas/boton.yaml", thing("boton", "caja", weight=3))
    world.write("episode-01/actions/a.yaml", [
        TAKE, PUT, lid("destapar", True), lid("tapar", False),
        action("{contents}", verb="mirar", target="@none"),
    ])
    return world


def test_it_opens_layer_by_layer(sewing):
    assert sewing.play(
        "tomar caja", "destapar cesta", "tomar boton", "destapar caja", "mirar",
        "tomar boton", "tapar caja",
    ) == [
        "No ves «caja» por aquí.", "Dentro: caja.", "No ves «boton» por aquí.",
        "Dentro: boton.", "cesta, vela, Puerta de madera", "Lo tienes.", "Dentro: .",
    ]
    assert sewing.where("boton") == "ana"


def test_closing_hides_it_again(sewing):
    assert sewing.play("destapar cesta", "tapar cesta", "tomar caja") == [
        "Dentro: caja.", "Dentro: caja.", "No ves «caja» por aquí.",
    ]


def test_the_first_name_looks_inside_too(sewing):
    sewing.write("shared/vocabulary.yaml", {
        **VOCABULARY, "name_choice": "first",
        "verbs": {v: [v] for v in (*VOCABULARY["verbs"], "destapar", "tapar")},
    })
    assert sewing.play("tomar caja", "destapar cesta", "tomar caja") == [
        "No ves «caja» por aquí.", "Dentro: caja.", "Lo tienes.",
    ]


def test_what_it_holds_weighs(sewing):
    # The spade weighs 2; basket, box and button, 5.
    assert sewing.play("tomar cesta", "inventario") == [
        "Lo tienes.", "Tienes: pala, cesta.",
    ]
    listed = [e.payload for e in sewing.events if e.type == "inventory_listed"]
    assert listed[-1]["weight"] == 7


def test_a_bag_is_no_way_around_the_limit(sewing):
    sewing.write("shared/ana.yaml", thing("ana", None, max_weight=7))
    sewing.write("episode-01/cosas/vela.yaml", thing("vela", "casa", weight=1))
    assert sewing.play(
        "tomar cesta",
        "usar vela a cesta",  # picking it up, only not with the hand
        "usar pala a cesta",  # already carried
        "destapar cesta", "tomar pala",  # and back to the hand
    ) == [
        "Lo tienes.", "Sería demasiado peso.", "Dentro.", "Dentro: caja, pala.",
        "Lo tienes.",
    ]


def test_the_hand_reaches_into_what_is_carried(sewing):
    sewing.write("episode-01/actions/b.yaml", [
        action("Con {said_instrument}.", verb="abrir", instrument_any=True)])
    assert sewing.play(
        "tomar cesta", "abrir puerta con caja", "destapar cesta", "abrir con caja",
    )[2:] == ["Dentro: caja.", "Con caja."]


def test_nobody_gives_access_to_what_they_carry():
    state = WorldState(
        entities={e.entity_id: e for e in (
            Entity("room", "x", "Room", {}, None),
            Entity("a", "x", "A", {}, "room"),
            Entity("b", "x", "B", {"reach_inside": True}, "room"),
            Entity("ring", "x", "Ring", {}, "b"),
            Entity("knot", "x", "Knot", {"reach_inside": True}, "room"),
        )},
        player_controlled_entities=["a", "b"], active_protagonist_id="a",
    )
    assert [e.entity_id for e in state.within_reach("room")] == ["a", "b", "knot"]
    graph = DualGraphEngine()
    assert [p.entity_id for p in perceive(state, graph).around] == ["b", "knot"]


def test_things_in_a_knot_are_seen_once():
    state = WorldState(entities={
        "x": Entity("x", "t", "X", {"reach_inside": True, "weight": 1}, "y"),
        "y": Entity("y", "t", "Y", {"reach_inside": True, "weight": 1}, "x"),
    })
    assert [e.entity_id for e in state.within_reach("x")] == ["y", "x"]
    assert state.holds("nowhere", "x") is False


def test_a_rule_of_the_turn_sees_what_is_inside(sewing):
    sewing.write("episode-01/actions/t.yaml", [
        action("Suena el botón.", verb="@tick", subject="boton")])
    assert sewing.play("destapar cesta", "destapar caja") == [
        "Dentro: caja.", "Dentro: boton.|Suena el botón.",
    ]


def test_the_robots_open_it(sewing):
    sewing.write("episodes/uno.yaml", {
        "id": "episode-01", "name": "Uno", "order": 1, "start_anchor": "casa",
        "goal": {"conditions": [
            {"type": "entity_in_room", "entity": "boton", "room": "player"}]},
        "carry_over": {},
    })
    loader = EntityLoader(str(sewing.path))
    verdict = Solver(loader, loader.load_episodes()[0]).solve(max_turns=3000)
    assert verdict.completable
    runtime = GameRuntime(sewing.path, "episode-01")
    for command in verdict.walkthrough:
        runtime.step(command)
    assert runtime.state.get_entity("boton").spatial_anchor == "ana"

"""A place without light: only what is carried can be used (tdd.md §4.4).

A cellar with a match and a sack; the hero may bring a candle.
"""

import pytest

from fortress_engine.engine.graph import DualGraphEngine
from fortress_engine.engine.perception import perceive
from fortress_engine.engine.state import WorldState
from fortress_engine.entities.entity import Entity
from fortress_engine.entities.loader import EntityLoader
from fortress_engine.autoplay.graph_audit import GraphAudit
from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.autoplay.solver import Solver
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    passage,
    thing,
    world,
)

BLACK = {"type": "is_dark", "room": "@anchor"}


def light(verb, on, **clique):
    return action(f"{verb}.", verb=verb, target="vela", priority=2, operators=[
        {"type": "TRANSFORM", "entity": "vela", "component": "light",
         "old_value": not on, "new_value": on}], **clique)


@pytest.fixture
def cellar(world):  # noqa: F811
    world.write("episode-01/sitios/sotano.yaml", thing("sotano", None, dark=True))
    world.write("episode-01/cosas/vela.yaml", thing("vela", "ana", light=False))
    world.write("episode-01/cosas/oro.yaml", thing("oro", "sotano"))
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "abajo"),
        passage("p2", "arriba", "casa", from_anchor="sotano"),
    ])
    world.write("episode-01/actions/a.yaml", [
        {**action("Todo negro.", verb="mirar", target="@none", priority=5),
         "when": [BLACK]},
        action("{contents}", verb="mirar", target="@none"),
        action("Tuyo.", verb="tomar", target="*", operators=[
            {"type": "TRANSFER", "entity": "*", "to_container": "player"}]),
        action("Todo tuyo.", verb="tomar", target="@all", operators=[
            {"type": "TRANSFER", "entity": "@all", "from_container": "@anchor",
             "to_container": "player"}]),
        action("Dejado.", verb="dejar", target="*", operators=[
            {"type": "TRANSFER", "entity": "*", "to_container": "@anchor"}]),
        light("abrir", True), light("usar", False),
    ])
    return world


def test_nothing_is_seen_until_there_is_light(cellar):
    assert cellar.play(
        "ir abajo", "mirar", "tomar oro", "tomar todo", "abrir vela", "mirar",
        "tomar oro", "usar vela", "mirar", "ir arriba", "mirar",
    ) == [
        "Entras en sotano.", "Todo negro.", "No ves «oro» por aquí.",
        "No tienes nada.", "abrir.", "oro, Arriba", "Tuyo.", "usar.",
        "Todo negro.", "Entras en casa.", "Abajo",
    ]


def test_a_light_left_there_still_shines(cellar):
    assert cellar.play(
        "abrir vela", "ir abajo", "dejar vela", "mirar", "usar vela", "mirar",
        "abrir vela",
    ) == [
        "abrir.", "Entras en sotano.", "Dejado.", "oro, vela, Arriba", "usar.",
        "Todo negro.", "No ves «vela» por aquí.",
    ]


def test_things_happen_in_the_dark(cellar):
    cellar.write("episode-01/actions/t.yaml", [
        {**action("Algo gruñe.", verb="@tick"), "when": [BLACK]},
        action("El oro tintinea.", verb="@tick", subject="oro"),
    ])
    said = cellar.play("mirar", "ir abajo")
    assert said[0] == "Abajo"
    assert sorted(said[1].split("|")) == [
        "Algo gruñe.", "El oro tintinea.", "Entras en sotano.",
    ]


def test_who_brings_light():
    def dark(*things, party=("a",)):
        state = WorldState(
            entities={e.entity_id: e for e in (
                Entity("pit", "x", "Pit", {"dark": True}, None),
                Entity("a", "x", "A", {}, "pit"), *things)},
            player_controlled_entities=list(party), active_protagonist_id="a",
        )
        view = perceive(state, DualGraphEngine())
        assert (view.around == ()) or not state.is_dark("pit")
        return state.is_dark("pit")

    def lamp(where):
        return Entity("lamp", "x", "Lamp", {"light": True}, where)

    def box(**components):
        return Entity("box", "x", "Box", components, "pit")

    friend = Entity("b", "x", "B", {}, "pit")
    assert dark() is True
    assert dark(lamp("pit")) is False
    assert dark(lamp("a")) is False
    assert dark(friend, lamp("b"), party=("a", "b")) is False
    assert dark(friend, lamp("b")) is True  # not one of the party
    assert dark(box(), lamp("box")) is True
    assert dark(box(reach_inside=True), lamp("box")) is False
    assert dark(lamp(None)) is True


def test_nowhere_is_not_dark():
    assert WorldState().is_dark(None) is False
    assert WorldState().is_dark("nowhere") is False


def test_the_world_is_checked(cellar):
    cellar.write("episode-01/actions/b.yaml", [
        {**action("x"), "when": [{"type": "is_dark"}]},
        {**action("y", verb="mirar", priority=9), "when": [{"type": "is_dark", "room": "luna"}]},
    ])
    assert cellar.problems() == [
        "Episode 'episode-01': action 'x' condition 'is_dark' lacks 'room'",
        "Episode 'episode-01': action 'y' condition 'is_dark' room 'luna' does not exist",
    ]


def test_the_robots_bring_a_light(cellar):
    cellar.write("episodes/uno.yaml", {
        "id": "episode-01", "name": "Uno", "order": 1, "start_anchor": "casa",
        "goal": {"conditions": [
            {"type": "entity_in_room", "entity": "oro", "room": "player"}]},
        "carry_over": {},
    })
    loader = EntityLoader(str(cellar.path))
    episode = loader.load_episodes()[0]
    findings = GraphAudit(loader, episode).run().findings
    # Things without ways are taken for rooms; the dark cellar is fine.
    assert {(f.category, f.location) for f in findings} == {
        (category, f"room:{name}")
        for category in ("isolated_room", "unreachable_room")
        for name in ("oro", "pala", "vela")
    }
    verdict = Solver(loader, episode).solve(max_turns=2000)
    assert verdict.completable and "abrir vela" in verdict.walkthrough
    runtime = GameRuntime(cellar.path, "episode-01")
    for command in verdict.walkthrough:
        runtime.step(command)
    assert runtime.state.get_entity("oro").spatial_anchor == "ana"

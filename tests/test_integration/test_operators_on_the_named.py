"""Operators acting on whatever the command names (tdd.md §3.2).

A kitchen: one rule puts anything into anything.
"""

import pytest

from fortress_engine.autoplay.domain import ActionDomain
from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.persistence.sqlite_repository import SQLiteWorldStateRepository
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    thing,
    world,
)

PUT = action("Hecho.", target="*", context="*", operators=[
    {"type": "TRANSFER", "entity": "*", "from_container": "player",
     "to_container": "@context"},
])


@pytest.fixture
def kitchen(world):  # noqa: F811
    for name in ("caja", "saco"):
        world.write(f"episode-01/cosas/{name}.yaml", thing(name, "ana"))
    return world


def test_one_rule_puts_anything_into_anything(kitchen):
    kitchen.write("episode-01/actions/a.yaml", [PUT])
    assert kitchen.play(
        "usar pala a caja", "usar caja a saco", "deshacer", "usar caja a vela",
    ) == ["Hecho.", "Hecho.", "Deshecho: «usar caja a saco».", "Hecho."]
    assert [kitchen.where(e) for e in ("pala", "caja", "saco")] == [
        "caja", "vela", "ana",
    ]
    moved = [e.payload for e in kitchen.events if e.type == "entity_transferred"]
    assert [m["to_container_id"] for m in moved] == ["caja", "saco", "vela"]


def test_nothing_ends_up_inside_itself(kitchen):
    kitchen.write("episode-01/actions/a.yaml", [PUT])
    assert kitchen.play("usar caja a caja") == ["Nada cabe dentro de sí mismo."]
    assert kitchen.where("caja") == "ana"


def test_not_even_through_something_else(kitchen):
    kitchen.write("episode-01/actions/a.yaml", [
        action("Hecho.", target="caja", operators=[
            {"type": "TRANSFER", "entity": "caja", "to_container": "saco"},
            {"type": "TRANSFER", "entity": "saco", "to_container": "caja"},
        ]),
    ])
    assert kitchen.play("usar caja") == ["Nada cabe dentro de sí mismo."]
    assert [kitchen.where("caja"), kitchen.where("saco")] == ["ana", "ana"]


def test_a_world_already_in_a_knot_does_not_hang(kitchen):
    for name, inside in (("caja", "saco"), ("saco", "caja")):
        kitchen.write(f"episode-01/cosas/{name}.yaml", thing(name, inside))
    kitchen.write("episode-01/actions/a.yaml", [
        action("Hecho.", target="pala", operators=[
            {"type": "TRANSFER", "entity": "pala", "to_container": "caja"}]),
    ])
    assert kitchen.play("usar pala") == ["Hecho."]


def test_everything_goes_into_one_of_them(kitchen):
    kitchen.write("episode-01/actions/a.yaml", [
        action("Todo dentro.", target="@all", context="*", operators=[
            {"type": "TRANSFER", "entity": "@all", "from_container": "player",
             "to_container": "@context"}]),
    ])
    assert kitchen.play("usar todo a caja") == ["Todo dentro."]
    assert [kitchen.where(e) for e in ("pala", "saco", "caja")] == [
        "caja", "caja", "ana",
    ]


def test_both_roles_in_other_operators(kitchen):
    kitchen.write("episode-01/actions/a.yaml", [
        action("{sucio}", target="*", context="*", operators=[
            {"type": "TRANSFORM", "entity": "@target", "component": "sucio",
             "new_value": "sí"},
            {"type": "TRANSFORM", "entity": "@context", "component": "limpio",
             "new_value": "no"}]),
    ])
    assert kitchen.play("usar pala a caja") == ["sí"]
    assert kitchen.state.get_entity("caja").components["limpio"] == "no"


def test_a_saved_game_rebuilds_it(kitchen, tmp_path):
    kitchen.write("episode-01/actions/a.yaml", [PUT])
    from fortress_engine.engine.session import build_session

    db = str(tmp_path / "s.db")
    first = build_session(kitchen.path, output=lambda _: None,
                          repository=SQLiteWorldStateRepository(db))
    for command in ("usar pala a caja", "guardar 1"):
        first.orchestrator.execute_turn(command)
    second = build_session(kitchen.path, output=lambda _: None,
                           repository=SQLiteWorldStateRepository(db))
    second.orchestrator.execute_turn("cargar 1")
    assert second.state.get_entity("pala").spatial_anchor == "caja"


@pytest.mark.parametrize("rule, field, role", [
    ({"target": "*"}, "to_container", "@context"),
    ({"target": "*", "context": "@absent"}, "to_container", "@context"),
    ({"context": "*"}, "entity", "@target"),
    ({"target": "@all"}, "entity", "@target"),
    ({"verb": "@tick"}, "to_container", "@context"),
])
def test_a_role_nobody_fills_is_a_problem(kitchen, rule, field, role):
    operator = {"type": "TRANSFER", "entity": "pala", "to_container": "casa"}
    kitchen.write("episode-01/actions/a.yaml", [
        action("x", operators=[{**operator, field: role}], **rule),
    ])
    assert kitchen.problems() == [
        f"Episode 'episode-01': action 'x': TRANSFER {field} '{role}' "
        "names nobody for sure"
    ]


def test_what_is_made_is_never_a_role(kitchen):
    kitchen.write("episode-01/actions/a.yaml", [
        action("x", target="*", operators=[
            {"type": "COMBINE", "input_entities": ["pala"],
             "output_entity": "@target"}]),
    ])
    assert kitchen.problems() == [
        "Episode 'episode-01': action 'x': COMBINE output_entity '@target' "
        "names nobody for sure"
    ]


def test_the_solver_knows_where_things_end_up(kitchen):
    kitchen.write("episode-01/actions/a.yaml", [PUT])
    domain = ActionDomain(GameRuntime(kitchen.path, "episode-01"))
    (into,) = [
        a for a in domain.actions
        if (a.spec.target, a.spec.context) == ("pala", "caja")
    ]
    assert into.add == {("loc", "pala", "caja")}
    assert ("loc", "pala", "ana") in into.pre and ("here", "caja") in into.pre

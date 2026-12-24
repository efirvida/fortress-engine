"""Counting: numbers in flags and components, and conditions that compare."""

import pytest

from fortress_engine.autoplay.domain import ActionDomain
from fortress_engine.autoplay.graph_audit import GraphAudit
from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.engine.conditions import holds
from fortress_engine.engine.operators import execute_operator_sequence, operator_from_dict
from fortress_engine.engine.session import build_session
from fortress_engine.engine.state import WorldState
from fortress_engine.entities.entity import Entity, GoalCondition
from fortress_engine.entities.loader import EntityLoader
from fortress_engine.persistence.sqlite_repository import SQLiteWorldStateRepository
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    thing,
    world,
)


@pytest.fixture
def state() -> WorldState:
    return WorldState(
        entities={"torch": Entity("torch", "x", "Torch", {"oil": 2, "lit": True}, None)},
        flag_book={"coins": 5, "open": True, "name": "Ana"},
    )


def run(state: WorldState, **op):
    return execute_operator_sequence(state, [op], "nobody", None)[0]


@pytest.mark.parametrize("flag,add,old,new", [
    ("coins", 3, 5, 8), ("coins", -7, 5, -2), ("unset", 1, False, 1), ("coins", 0.5, 5, 5.5),
])
def test_adding_to_a_flag(state, flag, add, old, new):
    result = run(state, type="FLAG", flag=flag, add=add)
    assert result.events_payload == {"flag_name": flag, "old_value": old, "new_value": new}
    assert state.get_flag(flag) == new


def test_adding_to_a_component(state):
    result = run(state, type="TRANSFORM", entity="torch", component="oil", add=-1)
    assert result.events_payload == {
        "entity_id": "torch", "component_key": "oil", "old_value": 2, "new_value": 1,
    }
    assert state.get_entity("torch").components["oil"] == 1


@pytest.mark.parametrize("op,data", [
    ({"type": "FLAG", "flag": "open"}, {"flag": "open"}),
    ({"type": "FLAG", "flag": "name"}, {"flag": "name"}),
    ({"type": "TRANSFORM", "entity": "torch", "component": "lit"},
     {"entity_id": "torch", "component": "lit"}),
    ({"type": "TRANSFORM", "entity": "torch", "component": "wax"},
     {"entity_id": "torch", "component": "wax"}),
])
def test_only_numbers_can_be_added_to(state, op, data):
    before = state.to_dict()
    result = run(state, **op, add=1)
    assert (result.success, result.code, result.data) == (False, "not_a_number", data)
    assert state.to_dict() == before


@pytest.mark.parametrize("op,message", [
    ({"type": "FLAG", "flag": "x", "add": "1"}, "FLAG 'add' must be a number"),
    ({"type": "FLAG", "flag": "x", "add": True}, "FLAG 'add' must be a number"),
    ({"type": "FLAG", "flag": "x", "add": 1, "value": 2},
     "FLAG either adds or sets a value, not both"),
    ({"type": "TRANSFORM", "entity": "e", "component": "c", "add": 1, "old_value": 0},
     "TRANSFORM either adds or sets a value, not both"),
])
def test_a_wrong_add_is_rejected(op, message):
    with pytest.raises(ValueError) as error:
        operator_from_dict(op)
    assert str(error.value) == message


@pytest.mark.parametrize("flag,op,value,expected", [
    ("coins", "eq", 5, True), ("coins", "ne", 5, False), ("coins", "lt", 5, False),
    ("coins", "lte", 5, True), ("coins", "gt", 4, True), ("coins", "gte", 6, False),
    ("unset", "eq", 0, True), ("unset", "lt", 1, True),
    ("name", "eq", "Ana", True), ("name", "gt", 1, False), ("coins", "gt", "1", False),
    ("open", "gte", 1, False), ("coins", "about", 5, False),
])
def test_comparing_a_flag(state, flag, op, value, expected):
    atom = GoalCondition("flag_compare", {"flag": flag, "op": op, "value": value})
    assert holds(atom, state) is expected


@pytest.mark.parametrize("entity,component,op,value,expected", [
    ("torch", "oil", "gte", 2, True), ("torch", "oil", "gt", 2, False),
    ("torch", "wax", "lt", 1, False), ("torch", "wax", "ne", 1, False),
    ("nobody", "oil", "eq", 2, False),
])
def test_comparing_a_component(state, entity, component, op, value, expected):
    atom = GoalCondition("component_compare", {
        "entity": entity, "component": component, "op": op, "value": value,
    })
    assert holds(atom, state) is expected


def test_a_counter_is_active_unless_it_is_zero(state):
    atom = GoalCondition("flag_is_set", {"flag": "coins"})
    assert holds(atom, state) is True
    state.set_flag("coins", 0)
    assert holds(atom, state) is False
    assert holds(GoalCondition("flag_is_not_set", {"flag": "coins"}), state) is True


@pytest.fixture
def lamp(world):  # noqa: F811
    """A lamp with oil for two uses; using it twice wins."""
    world.write("episode-01/cosas/vela.yaml", thing("vela", "ana", aceite=2))
    world.write("episode-01/actions/a.yaml", [
        action("Alumbra ({flag:usos}/2, {flag:nada}).", target="vela", operators=[
            {"type": "TRANSFORM", "entity": "vela", "component": "aceite", "add": -1},
            {"type": "FLAG", "flag": "usos", "add": 1},
        ]) | {"when": [{"type": "component_compare", "entity": "@target",
                        "component": "aceite", "op": "gt", "value": 0}]},
        action("Está seca.", priority=0, target="vela"),
    ])
    return world


def test_something_that_runs_out(lamp):
    assert lamp.play("usar vela", "usar vela", "usar vela") == [
        "Alumbra (1/2, 0).", "Alumbra (2/2, 0).", "Está seca.",
    ]


def test_a_saved_game_keeps_its_numbers(lamp, tmp_path):
    def session():
        return build_session(
            lamp.path, output=lambda _: None,
            repository=SQLiteWorldStateRepository(str(tmp_path / "games.db")),
        )

    first = session()
    for command in ("usar vela", "usar vela", "guardar"):
        first.orchestrator.execute_turn(command)
    second = session()
    second.orchestrator.execute_turn("cargar")
    assert second.state.get_flag("usos") == 2
    assert second.state.get_entity("vela").components["aceite"] == 0
    assert second.state.to_dict() == first.state.to_dict()


def test_a_wrong_comparison_is_reported(lamp):
    lamp.write("episode-01/actions/a.yaml", action("x") | {"when": [
        {"type": "flag_compare", "flag": "usos", "op": ">", "value": 1},
        {"type": "component_compare", "entity": "vela", "component": "aceite", "op": "lt"},
    ]})
    assert lamp.problems() == [
        "Episode 'episode-01': action 'x' condition 'flag_compare' op '>' "
        "is not one of eq, ne, lt, lte, gt, gte",
        "Episode 'episode-01': action 'x' condition 'component_compare' lacks 'value'",
    ]


def test_autoplay_tells_counts_apart(lamp):
    runtime = GameRuntime(str(lamp.path), "episode-01")
    keys = [runtime.state_key()]
    for _ in range(2):
        runtime.step("usar vela")
        keys.append(runtime.state_key())
    assert len(set(keys)) == 3
    added = {f for a in ActionDomain(runtime).actions for f in a.add}
    assert ("flag", "usos") in added
    assert not {f for f in added if f[0] == "comp"}


def test_the_audit_reads_the_new_conditions(lamp):
    lamp.write("episodes/uno.yaml", {
        "id": "episode-01", "name": "Uno", "order": 1, "start_anchor": "casa",
        "goal": {"conditions": [
            {"type": "flag_compare", "flag": "usos", "op": "gte", "value": 2},
            {"type": "flag_compare", "flag": "otra", "op": "gte", "value": 2},
            {"type": "component_compare", "entity": "nadie", "component": "c",
             "op": "eq", "value": 1},
        ]},
        "carry_over": {},
    })
    loader = EntityLoader(str(lamp.path))
    report = GraphAudit(loader, loader.load_episodes()[0]).run()
    assert [f.location for f in report.findings if f.location.startswith("goal:")] == [
        "goal:conditions[1].flag", "goal:conditions[2].entity",
    ]

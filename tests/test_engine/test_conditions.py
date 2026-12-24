"""The condition language shared by goals, actions and passages."""

import pytest

from fortress_engine.engine.conditions import all_hold, atoms, holds
from fortress_engine.engine.state import WorldState
from fortress_engine.entities.entity import Entity, GoalCondition


def atom(kind: str, **params) -> GoalCondition:
    return GoalCondition(kind, params)


TRUE = atom("flag_is_set", flag="on")
FALSE = atom("flag_is_set", flag="off")


@pytest.fixture
def state() -> WorldState:
    return WorldState(
        entities={
            "hero": Entity("hero", "x", "Hero", {}, "hall"),
            "rope": Entity("rope", "x", "Rope", {"wet": None}, "hero"),
            "ghost": Entity("ghost", "x", "Ghost", {}, None),
        },
        player_controlled_entities=["hero"],
        active_protagonist_id="hero",
        flag_book={"on": True, "off": False},
    )


@pytest.mark.parametrize("condition,expected", [
    (atom("entity_in_room", entity="player", room="hall"), True),
    (atom("entity_in_room", entity="rope", room="player"), True),
    (atom("entity_in_room", entity="rope", room="hall"), False),
    (atom("entity_in_room", entity="nobody", room="hall"), False),
    (atom("entity_not_in_room", entity="rope", room="hall"), True),
    (atom("entity_not_in_room", entity="rope", room="player"), False),
    (atom("entity_not_in_room", entity="nobody", room="hall"), True),
    (atom("entity_dead", entity="ghost"), True),
    (atom("entity_dead", entity="rope"), False),
    (atom("entity_dead", entity="nobody"), False),
    (atom("flag_is_set", flag="absent"), False),
    (atom("flag_is_not_set", flag="absent"), True),
    (atom("flag_is_not_set", flag="on"), False),
    (atom("entity_has_component", entity="rope", component="wet", value=None), True),
    (atom("entity_has_component", entity="rope", component="dry", value=None), False),
    (atom("no_such_thing", entity="rope"), False),
    ({"and": [TRUE, {"or": [FALSE, TRUE]}]}, True),
    ({"and": [TRUE, FALSE]}, False),
    ({"or": []}, False),
    ({"and": [TRUE], "or": [FALSE]}, False),
    ({"xor": [TRUE]}, False),
    ({}, False),
])
def test_each_condition(state, condition, expected):
    before = state.to_dict()
    assert holds(condition, state) is expected
    assert state.to_dict() == before


def test_all_must_hold(state):
    assert all_hold([], state) is True
    assert all_hold([TRUE, TRUE], state) is True
    assert all_hold([TRUE, FALSE], state) is False


def test_roles_stand_for_entities_and_never_for_values(state):
    here = atom("entity_in_room", entity="@target", room="@anchor")
    assert holds(here, state, {"@target": "hero", "@anchor": "hall"}) is True
    assert holds(here, state, {"@target": None, "@anchor": "hall"}) is False
    assert holds(here, state) is False
    state.get_entity("rope").components["owner"] = "player"
    owned = atom("entity_has_component", entity="rope", component="owner", value="player")
    assert holds(owned, state) is True


def test_atoms_finds_the_nested_ones():
    assert list(atoms([TRUE, {"or": [FALSE, {"and": [TRUE]}]}])) == [TRUE, FALSE, TRUE]

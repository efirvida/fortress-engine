"""Actions that let several turns go by (tdd.md §4.1, T11): boiling an egg."""

import pytest

from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    world,
)
from tests.test_integration.test_tick_rules import compare, count, set_flag, tick


@pytest.fixture
def kitchen(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [
        tick("", [count("minutos")], priority=2),
        tick("Hierve.", when=[compare("minutos", "eq", 5)]),
        {**action("Esperas.", target="vela"), "time_passes": 3},
        action("Miras.", target="pala"),
    ])
    return world


def minutes(world):
    return world.state.get_flag("minutos")


def test_several_turns_go_by(kitchen):
    assert kitchen.problems() == []
    assert kitchen.play("usar vela") == ["Esperas."]
    assert minutes(kitchen) == 3
    assert kitchen.state.turn_number == 1
    ended = [e for e in kitchen.events if e.type == "turn_ended"]
    assert len(ended) == 1


def test_until_something_is_told(kitchen):
    assert kitchen.play("usar vela", "usar vela", "usar vela") == [
        "Esperas.", "Esperas.|Hierve.", "Esperas.",
    ]
    assert minutes(kitchen) == 8


def test_until_the_goal_or_the_defeat(kitchen):
    for flag, left in (("fin", 1), ("player_dead", 1)):
        kitchen.write("episode-01/actions/b.yaml", [
            tick("", [set_flag(flag)], when=[compare("minutos", "eq", left)])])
        kitchen.play("usar vela")
        assert minutes(kitchen) == left


def test_the_longest_of_several_things(kitchen):
    kitchen.write("shared/vocabulary.yaml", {**VOCABULARY, "conjunctions": ["y"]})
    kitchen.play("usar pala y vela")
    assert minutes(kitchen) == 3


def test_a_number_of_turns_is_not_negative(kitchen):
    kitchen.write("episode-01/actions/b.yaml", [
        {**action("x", verb="mirar", target=None), "time_passes": -1}])
    with pytest.raises(ValueError, match="should be greater than or equal to 1"):
        kitchen.problems()


def test_rules_of_the_turn_take_no_turns(kitchen):
    kitchen.write("episode-01/actions/b.yaml", [{**tick("x"), "time_passes": 2}])
    assert kitchen.problems() == [
        "Episode 'episode-01': action 'x' is a @tick rule: "
        "it cannot have 'time_passes'"]

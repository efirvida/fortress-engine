"""Answers that take no time (tdd.md §4.1, T11): a room with a clock."""

import pytest

from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    world,
)

CLOCK = action("Tic.", verb="@tick")


@pytest.fixture
def room(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [
        CLOCK,
        {**action("¿Para qué?", target="vela"), "time_passes": False},
        action("Hecho.", target="pala"),
        {**action("Apuntado.", verb="mirar", target="@none", operators=[
            {"type": "FLAG", "flag": "notas", "add": 1}]),
         "time_passes": False},
    ])
    return world


def test_the_clock_does_not_move(room):
    assert room.problems() == []
    assert room.play("usar vela", "usar pala", "mirar") == [
        "¿Para qué?", "Hecho.|Tic.", "Apuntado.",
    ]
    assert room.state.get_flag("notas") == 1


def test_it_is_still_a_turn_of_the_game(room):
    room.play("usar vela")
    ended = [e for e in room.events if e.type == "turn_ended"]
    assert [e.payload["actions_resolved"] for e in ended] == [1]


def test_one_thing_that_takes_time_is_enough(room):
    room.write("shared/vocabulary.yaml", {**VOCABULARY, "conjunctions": ["y"]})
    assert room.play("usar vela y pala") == [
        "vela: ¿Para qué?|pala: Hecho.|Tic.",
    ]


@pytest.mark.parametrize("verb", ["@tick", "@lista"])
def test_only_actions_can_say_it(room, verb):
    room.write("episode-01/actions/b.yaml", [
        {**action("x", verb=verb, target=None), "time_passes": False}])
    assert room.problems() == [
        f"Episode 'episode-01': action 'x' is a {verb} rule: "
        "it cannot have 'time_passes'"]

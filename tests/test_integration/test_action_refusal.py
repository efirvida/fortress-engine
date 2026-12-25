"""Actions that say why they fail (tdd.md §4.1, T11): a heavy anvil."""

import pytest

from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    thing,
    world,
)
from tests.test_integration.test_tick_rules import count, set_flag, tick

LIFT = {"type": "TRANSFER", "entity": "@target", "to_container": "player"}


@pytest.fixture
def smithy(world):  # noqa: F811
    world.write("shared/ana.yaml", thing("ana", None, max_weight=10))
    world.write("episode-01/cosas/yunque.yaml", thing("yunque", "casa", weight=9))
    world.write("episode-01/actions/b.yaml", [tick("", [count("turnos")])])
    return world


def lift(world, *extra, **fields):
    world.write("episode-01/actions/a.yaml", [
        {**action("Lo levantas.", verb="tomar", target="*", operators=[LIFT]),
         **fields}, *extra])


def test_it_is_told_and_takes_its_time(smithy):
    lift(smithy, refusal="Sudas con el {name}.")
    assert smithy.problems() == []
    assert smithy.play("tomar yunque", "tomar vela") == [
        "Sudas con el yunque.", "Lo levantas."]
    assert smithy.where("yunque") == "casa"
    assert smithy.state.get_flag("turnos") == 2
    (failure,) = [e for e in smithy.events if e.type == "error_output"]
    assert failure.payload["error_code"] == "operator_failed"
    assert failure.payload["data"]["op_code"] == "too_heavy"


def test_without_it_nothing_happens(smithy):
    lift(smithy)
    assert smithy.play("tomar yunque") == ["Sería demasiado peso."]
    assert smithy.state.get_flag("turnos") is False


def test_it_takes_the_time_the_action_takes(smithy):
    lift(smithy, refusal="No.", time_passes=False)
    assert smithy.play("tomar yunque") == ["No."]
    assert smithy.state.get_flag("turnos") is False


def test_it_may_depend_on_the_state(smithy):
    tired = {**action("Uf.", 2, [LIFT], verb="tomar", target="*", flag="cansada"),
             "refusal": "Ya no puedes ni con el {name}."}
    lift(smithy, tired, action("Corres.", verb="usar", target=None,
                               operators=[set_flag("cansada")]), refusal="No.")
    assert smithy.play("tomar yunque", "usar", "tomar yunque") == [
        "No.", "Corres.", "Ya no puedes ni con el yunque."]


@pytest.mark.parametrize("verb", ["@tick", "@lista"])
def test_only_what_is_ordered_is_refused(smithy, verb):
    rule = {**action("x", verb=verb), "refusal": "No."}
    smithy.write("episode-01/actions/a.yaml", [rule])
    assert smithy.problems() == [
        "Episode 'episode-01': action 'x' is a "
        f"{verb} rule: it cannot have 'refusal'"]


def test_its_lists_are_checked(smithy):
    lift(smithy, refusal="{contents:@raro}")
    assert smithy.problems() == [
        "Episode 'episode-01': action 'Lo levantas.' lists with '@raro', "
        "which has no rules"]

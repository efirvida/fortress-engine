"""A rule that answers before a passage is crossed (tdd.md §4.2, E12)."""

import pytest

from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    passage,
    world,
)

TIED = {"type": "flag_is_set", "flag": "atada"}


def go(output, priority=0, operators=(), when=(), **clique):
    return {**action(output, priority, operators,
                     **{"verb": "ir", "target": "@passage", **clique}),
            **({"when": list(when)} if when else {})}


@pytest.fixture
def cellar(world):  # noqa: F811
    world.write("shared/vocabulary.yaml",
                {**VOCABULARY, "directions": {"norte": ["n"]}})
    world.write("episode-01/macros/m.yaml", [
        passage("n", "norte"), passage("reja", "reja", requires_flag="abierta")])
    return world


def rules(world, *some):  # noqa: F811
    world.write("episode-01/actions/a.yaml", list(some))
    assert world.problems() == []


def tie(value):
    return action("Hecho.", 0, [{"type": "FLAG", "flag": "atada", "value": value}],
                  target="vela" if value else "@none")


def test_nobody_is_stopped_without_a_rule(cellar):
    rules(cellar, tie(True))
    cellar.play("usar vela", "norte")
    assert cellar.where("ana") == "sotano"


def test_whoever_is_tied_does_not_go_until_free(cellar):
    rules(cellar, tie(True), tie(False),
          go("La cuerda te frena: no hay {name}.", when=[TIED]))
    assert cellar.play("usar vela", "norte", "n", "ir norte") == [
        "Hecho.", *["La cuerda te frena: no hay norte."] * 3]
    assert cellar.where("ana") == "casa"
    cellar.play("usar vela", "usar", "norte")
    assert cellar.where("ana") == "sotano"


def test_it_answers_for_a_closed_passage_too(cellar):
    rules(cellar, go("No te mueves."))
    assert cellar.play("ir reja") == ["No te mueves."]


def test_the_usual_order_decides_which_rule_answers(cellar):
    rules(cellar, go("No te mueves.", 1),
          action("Duermes.", 2, verb="@any", target=None))
    assert cellar.play("norte") == ["Duermes."]


def test_a_rule_may_let_one_through(cellar):
    rules(cellar, go("Sales a gatas.", operators=[
        {"type": "TELEPORT", "entity": "player", "to_anchor": "@passage"}]))
    assert cellar.play("norte") == ["Sales a gatas."]
    assert cellar.where("ana") == "sotano"


def test_looking_at_a_passage_does_not_stop_anybody(cellar):
    rules(cellar, go("Miras.", verb="usar"))
    cellar.play("norte")
    assert cellar.where("ana") == "sotano"

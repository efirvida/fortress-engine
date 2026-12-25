"""Which rule goes first when several could answer (tdd.md §4.2, rule E5)."""

import random

import pytest

from fortress_engine.engine.conditions import exclude_each_other
from fortress_engine.engine.graph import (
    Clique,
    DualGraphEngine,
    HyperEdge,
    order_conflict,
)
from fortress_engine.entities.entity import GoalCondition


def rule(edge_id: str, priority: int = 0, when: tuple = (), **clique) -> HyperEdge:
    return HyperEdge(edge_id, edge_id, priority, Clique(verb="v", **clique), when=list(when))


def flag(name: str, value: bool = True) -> GoalCondition:
    return GoalCondition("flag_is_set" if value else "flag_is_not_set", {"flag": name})


FROM_FIRST_TO_LAST = [
    rule("author says so", 1),
    rule("tool", target="troll", instrument="axe"),
    rule("bare hands", target="troll", instrument="@none"),
    rule("not that one, at night", target="troll", instrument_not="axe", flag="night"),
    rule("any tool", target="troll", instrument_any=True),
    rule("to someone", target="troll", context="ana"),
    rule("two conditions", target="troll", flag="a", when=(flag("b"),)),
    rule("one condition", target="troll", location="cave"),
    rule("plain", target="troll"),
    rule("a passage", target="@passage"),
    rule("anything", target="*"),
    rule("nothing asked"),
    rule("last resort", -1, target="troll", instrument="axe"),
]


@pytest.mark.parametrize("seed", range(5))
def test_the_specific_goes_first_whatever_the_file_order(seed, capsys):
    edges = list(FROM_FIRST_TO_LAST)
    random.Random(seed).shuffle(edges)
    graph = DualGraphEngine()
    for edge in edges:
        graph.add_hyper_edge(edge)
    assert [e.hyper_edge_id for e in graph.get_hyper_edges_for_verb("v")] == [
        e.hyper_edge_id for e in FROM_FIRST_TO_LAST
    ]
    assert capsys.readouterr() == ("", "")


def test_a_full_tie_keeps_the_order_of_arrival():
    graph = DualGraphEngine()
    for name in ("first", "second", "third"):
        graph.add_hyper_edge(rule(name, target="troll"))
    assert [e.hyper_edge_id for e in graph.get_hyper_edges_for_verb("v")] == [
        "first", "second", "third",
    ]


@pytest.mark.parametrize("a,b,conflict", [
    (rule("a", target="x"), rule("b", target="x"), True),
    (rule("a", target="x"), rule("b", target="y"), False),
    (rule("a", target="x"), rule("b", 1, target="x"), False),
    (rule("a", target="x"), rule("b", target="x", flag="f"), False),
    (rule("a", flag="f"), rule("b", flag="g"), True),
    (rule("a", flag="f"), rule("b", flag_not="f"), False),
    (rule("a", flag_not="f"), rule("b", flag="f"), False),
    (rule("a", flag="f"), rule("b", when=(flag("f", False),)), False),
    (rule("a", when=({"or": [flag("f")]},)), rule("b", flag_not="f"), True),
    (rule("a", instrument="x"), rule("b", instrument="y"), False),
    (rule("a", location="x"), rule("b", location="y"), False),
])
def test_when_nothing_decides_between_two(a, b, conflict):
    assert order_conflict(a, b) is conflict
    assert order_conflict(b, a) is conflict


def compare(op: str, value, flag: str = "n") -> GoalCondition:
    return GoalCondition("flag_compare", {"flag": flag, "op": op, "value": value})


def component(value, op: str | None = None, name: str = "c") -> GoalCondition:
    params = {"entity": "e", "component": name, "value": value}
    if op is None:
        return GoalCondition("entity_has_component", params)
    return GoalCondition("component_compare", {**params, "op": op})


@pytest.mark.parametrize("a,b,excluded", [
    (compare("eq", 0), compare("eq", 1), True),
    (compare("eq", 1), compare("eq", 1), False),
    (compare("eq", 0), compare("eq", 1, "m"), False),
    (compare("lt", 5), compare("gte", 5), True),
    (compare("lte", 5), compare("gte", 5), False),
    (compare("gt", 1), compare("lt", 2), False),
    (compare("gt", 2), compare("lt", 2), True),
    (compare("ne", 1), compare("ne", 2), False),
    (compare("ne", 1), compare("eq", 1), True),
    (compare("eq", "a"), compare("eq", "b"), True),
    (compare("eq", "a"), compare("ne", "b"), False),
    (compare("about", 1), compare("eq", 2), False),
    (flag("n"), compare("eq", 0), True),
    (flag("n"), flag("n", False), True),
    (flag("n", False), compare("lt", 3), False),
    (component(True), component(False), True),
    (component(1), component(2, "gt"), True),
    (component(1), component(2, "gt", "other"), False),
    (component(1), flag("c"), False),
    (GoalCondition("entity_dead", {"entity": "e"}), component(1), False),
    ({"and": [flag("n")]}, flag("n", False), False),
])
def test_conditions_that_exclude_each_other(a, b, excluded):
    assert exclude_each_other(a, b) is excluded
    assert exclude_each_other(b, a) is excluded


def test_who_knows_two_rules_tie_does_not_ask_again():
    plain, urgent = rule("a", target="x"), rule("b", 1, target="x")
    assert order_conflict(plain, urgent) is False
    assert order_conflict(plain, urgent, tied=True) is True


def test_adding_a_rule_warns_only_of_those_with_its_target(capsys):
    graph = DualGraphEngine()
    for name, target in (("a", "x"), ("b", "y"), ("c", "x")):
        graph.add_hyper_edge(rule(name, target=target))
    assert capsys.readouterr().err == (
        "[DualGraphEngine] Warning: duplicate priority 0 for "
        "(verb='v', target='x')\n"
    )

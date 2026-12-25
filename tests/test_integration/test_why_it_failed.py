"""Rule E6 (tdd.md §4.2): what the closest action was missing."""

import pytest

from fortress_engine.engine.graph import (
    PREDICATES, Clique, DualGraphEngine, HyperEdge,
)
from fortress_engine.engine.state import WorldState
from fortress_engine.entities.entity import Entity, ParsedCommand, ParseProblem
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    passage,
    thing,
    world,
)


@pytest.fixture
def workshop(world):  # noqa: F811
    world.write("episode-01/items/i.yaml", [
        thing(name, "casa") for name in ("caja", "sierra", "lima", "mesa", "banco")
    ])
    world.write("episode-01/macros/m.yaml", [passage("p", "Puerta_negra")])
    world.write("episode-01/actions/a.yaml", [
        action("Cortada.", target="caja", context="mesa", instrument="sierra",
               flag_not="cortada", operators=[{"type": "FLAG", "flag": "cortada", "value": True}]),
    ])
    return world


@pytest.mark.parametrize("command,code,text", [
    ("usar", "needs_target", "Falta decir qué quieres usar."),
    ("usar lima", "wrong_target", "No puedes hacer eso con lima."),
    ("usar puerta negra", "wrong_target", "No puedes hacer eso con Puerta negra."),
    ("usar caja", "needs_context", "Falta decir a quién o dónde."),
    ("usar caja a banco", "wrong_context", "Con banco eso no funciona."),
    ("usar caja a mesa", "needs_instrument", "Falta decir con qué."),
    ("usar caja a mesa con lima", "wrong_instrument", "lima no sirve para eso."),
    ("mirar caja", "no_action", "No entiendes cómo hacer 'mirar' aquí."),
    ("usar dragón", "not_in_scope", "No ves «dragon» por aquí."),
])
def test_each_failure_has_its_own_words(workshop, command, code, text):
    assert workshop.play(command) == [text]
    assert [
        e.payload["error_code"] for e in workshop.events if e.type == "error_output"
    ] == [code]


def test_the_right_things_at_the_wrong_moment(workshop):
    assert workshop.play(*["usar caja a mesa con sierra"] * 2) == [
        "Cortada.", "Ahora mismo no puedes hacer eso.",
    ]
    assert workshop.events[-2].payload["data"] == {
        "verb": "usar", "protagonist_id": "ana",
        "target": "caja", "context": "mesa", "instrument": "sierra",
    }


def test_the_closest_action_explains_whatever_its_order(world):  # noqa: F811
    world.write("episode-01/items/i.yaml", [thing("caja", "casa"), thing("lima", "casa")])
    world.write("episode-01/actions/a.yaml", [
        action("Primera.", priority=9, target="lima"),
        action("Segunda.", target="caja", instrument="lima"),
    ])
    assert world.play("usar caja") == ["Falta decir con qué."]


def failed(command: ParsedCommand, **clique) -> str | None:
    state = WorldState(
        entities={
            "h": Entity("h", "x", "H", {}, "room"),
            "a": Entity("a", "x", "A", {}, "room"),
            "b": Entity("b", "x", "B", {}, "h"),
        },
        player_controlled_entities=["h"], active_protagonist_id="h",
    )
    edge = HyperEdge("e", "e", 0, Clique(**{"subject": "player", "verb": "v", **clique}))
    graph = DualGraphEngine()
    result = graph.failed_predicate(edge, command, state)
    assert graph.validate_clique(edge, command, state) is (result is None)
    assert graph.closest_failure([edge], command, state) == result
    return result


#: The instrument is known, but nobody is there under that name.
NOBODY = (ParseProblem("not_in_scope", "instrument", "b", nobody=True),)


@pytest.mark.parametrize("command,clique,expected", [
    (ParsedCommand("h", "v", None), {}, None),
    (ParsedCommand("h", "other", None), {}, "verb"),
    (ParsedCommand("h", "v", None), {"subject": "ghost"}, "subject"),
    (ParsedCommand("h", "v", "a"), {"target": "@none"}, "wrong_target"),
    (ParsedCommand("h", "v", None), {"target": "@all"}, "needs_target"),
    (ParsedCommand("h", "v", "a", instrument="a"), {"instrument_any": True}, "wrong_instrument"),
    (ParsedCommand("h", "v", "a"), {"instrument_any": True}, "needs_instrument"),
    (ParsedCommand("h", "v", "a", instrument="b"), {"instrument_not": "b"}, "wrong_instrument"),
    (ParsedCommand("h", "v", "a", instrument="b", problems=NOBODY), {"instrument_any": True},
     "wrong_instrument"),
    (ParsedCommand("h", "v", None), {"flag": "f"}, "not_now"),
])
def test_what_each_field_reports(command, clique, expected):
    assert failed(command, **clique) == expected
    assert expected is None or expected in PREDICATES


def test_nobody_came_close():
    state = WorldState(player_controlled_entities=[], active_protagonist_id="")
    assert DualGraphEngine().closest_failure([], ParsedCommand("h", "v", None), state) is None


def test_an_action_of_somebody_else_says_nothing(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [action("Nunca.", subject="nadie")])
    world.problems = lambda: []  # a dangling subject; validate would refuse it
    assert world.play("usar") == ["No entiendes cómo hacer 'usar' aquí."]

"""Telling somebody else to do it (tdd.md §4.2, E10): a page boy with a cart."""

import pytest

from fortress_engine.autoplay.domain import candidates
from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.engine.graph import Clique, HyperEdge
from fortress_engine.entities.entity import ParsedCommand
from fortress_engine.entities.loader import EntityLoader
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    passage,
    thing,
    world,
)

WORDS = {
    **VOCABULARY,
    "verbs": {**VOCABULARY["verbs"], "tomar": ["toma"], "decir": ["di"]},
    "directions": {"norte": ["n"]},
    "conjunctions": ["y", ","],
    "address_marks": [","],
    "address_verbs": {"decir": ["que"]},
}


def told(output, priority=1, operators=(), **clique):
    return action(output, priority, operators, **{"subject": "paje", **clique})


TAKE = {"type": "TRANSFER", "entity": "@target", "from_container": "@anchor",
        "to_container": "@subject"}
GO = {"type": "TELEPORT", "entity": "@subject", "to_anchor": "@passage"}


@pytest.fixture
def inn(world):  # noqa: F811
    world.write("shared/vocabulary.yaml", WORDS)
    world.write("episode-01/cosas/paje.yaml", thing("paje", "casa"))
    world.write("episode-01/cosas/copa.yaml", thing("copa", "casa"))
    world.write("episode-01/cosas/gato.yaml", thing("gato", "casa"))
    world.write("episode-01/macros/m.yaml", [
        passage("n", "norte"),
        passage("reja", "reja", requires_flag="abierta"),
    ])
    return world


def rules(world, *some):  # noqa: F811
    world.write("episode-01/actions/a.yaml", list(some))
    assert world.problems() == []


@pytest.mark.parametrize("said", [
    "paje, toma la vela", "el paje , tomar vela", "di al paje que toma la vela",
    "di paje, toma vela",
])
def test_whoever_is_told_does_it(inn, said):
    rules(inn, action("Tomas {name}.", verb="tomar", target="*"),
          told("{said_subject} toma {name}.", 1, [TAKE], verb="tomar", target="*"))
    inn.write("shared/vocabulary.yaml", {**WORDS, "stopwords": ["el", "la", "al"]})
    assert inn.play(said, "tomar vela") == [
        "paje toma vela.", "No ves «vela» por aquí."]
    assert inn.where("vela") == "paje"


def test_between_quotes(inn):
    rules(inn, told("{said_subject} toma {name}.", 1, [TAKE], verb="tomar", target="*"),
          action("Dices «{said_target}».", verb="decir", target="@absent"))
    inn.write("shared/vocabulary.yaml", {
        **WORDS, "address_verbs": {"decir": ["que", "«", "»"]}})
    assert inn.play("di paje «toma vela»", "di paje « toma pala, toma copa »",
                    "di «hola»") == [
        "paje toma vela.", "No puedes hacer eso con pala.", "Dices ««hola»»."]


def test_what_starts_as_an_order_is_one(inn):
    rules(inn, action("Tomas {name}.", verb="tomar", target="*"),
          told("No.", verb="@any", target=None),
          action("Dices algo a {said_target}.", verb="decir", target="*"))
    assert inn.play("toma vela, copa", "decir paje") == [
        "vela: Tomas vela.|copa: Tomas copa.", "Dices algo a paje.",
    ]
    assert inn.play("norte, copa")[0] != "No."
    assert inn.play("ana, toma vela") == ["Tomas vela."]  # oneself


def test_several_things_and_everything(inn):
    rules(inn,
          told("Va.", 1, [TAKE], verb="tomar", target="*"),
          action("", verb="@each tomar", target="*"),
          told("", verb="@each tomar", target="copa"),
          told("", verb="@each tomar", target="vela"))
    assert inn.play("paje, toma vela y copa") == ["vela: Va.|copa: Va."]
    assert inn.play("paje, toma todo") == ["copa: Va.|vela: Va."]
    assert (inn.where("vela"), inn.where("copa")) == ("paje", "paje")


def test_a_rule_for_anybody_else(inn):
    rules(inn, told("{said_subject} no te hace caso.", 5, subject="*",
                    verb="@any", target=None),
          told("El paje saluda.", 5, verb="@any", target=None),
          action("Usas {name}.", target="*"))
    assert inn.play("gato, volar", "paje, usar vela", "usar vela") == [
        "gato no te hace caso.", "El paje saluda.", "Usas vela.",
    ]


def test_nobody_answers(inn):
    rules(inn, told("Zzz.", 5, subject="*", verb="@any", target=None),
          action("Usas {name}.", target="*"),
          action("", verb="@each usar", target="*"))
    said = inn.play("duende, usar vela", "duende, usar todo", "ana, usar vela")
    assert said == ["No ves «duende» por aquí.", "No ves «duende» por aquí.", "Usas vela."]
    rules(inn, action("Usas {name}.", target="*"))
    assert inn.play("paje, usar vela") == ["No entiendes cómo hacer 'usar' aquí."]


def test_going_through_a_passage(inn):
    rules(inn,
          {**told("Se va.", 1, [GO], verb="ir", target="@passage"),
           "refusal": "No puede."},
          told("¿Por dónde?", verb="ir", target="@absent"),
          told("Abre.", verb="abrir", target="@passage"))
    assert inn.play("paje, ir reja", "paje, abrir reja", "paje, ir pozo") == [
        "No puede.", "Abre.", "¿Por dónde?",
    ]
    assert (inn.where("paje"), inn.where("ana")) == ("casa", "casa")
    assert inn.play("paje, n", "paje, n") == ["Se va.", "No ves «paje» por aquí."]
    assert (inn.where("paje"), inn.where("ana")) == ("sotano", "casa")


def test_the_place_and_the_load_are_those_of_whoever_acts(inn):
    rules(inn, told("Con la pala.", verb="mirar", target=None, carries="pala"),
          told("Sin pala.", 0, verb="mirar", target=None,))
    assert inn.play("paje, mirar") == ["Sin pala."]
    inn.write("episode-01/cosas/pala.yaml", thing("pala", "paje"))
    assert inn.play("paje, mirar") == ["Con la pala."]


def test_conditions_about_who_acts(inn):
    inn.write("episode-01/cosas/paje.yaml", thing("paje", "casa", fuerte=True))
    strong = {"type": "entity_has_component", "entity": "@subject",
              "component": "fuerte", "value": True}
    rules(inn, {**told("Puede.", 2, subject="*", target=None), "when": [strong]},
          told("No puede.", subject="*", target=None))
    assert inn.play("paje, usar", "gato, usar") == ["Puede.", "No puede."]


def test_a_passage_is_a_destination_only_when_named(inn):
    inn.write("episode-01/actions/a.yaml", [told("Se va.", 1, [GO], target="vela")])
    assert inn.problems() == [
        "Episode 'episode-01': action 'Se va.': TELEPORT to_anchor '@passage' "
        "names nobody for sure",
    ]


def test_rules_of_different_people_do_not_compete(inn):
    rules(inn, told("a"), told("b", subject="gato"), action("c"))
    inn.write("episode-01/actions/a.yaml", [told("a"), told("b")])
    assert inn.problems() == [
        "Episode 'episode-01': actions 'a' and 'b' share priority 1 for "
        "(verb='usar', target=None)",
    ]


def test_the_verb_that_addresses_must_exist(inn):
    inn.write("shared/vocabulary.yaml", {**WORDS, "address_verbs": {"rogar": []}})
    with pytest.raises(ValueError, match=r"unknown address verbs: \['rogar'\]"):
        EntityLoader(str(inn.path)).load_vocabulary()


def test_the_solver_owns_up_to_what_it_does_not_order(inn):
    rules(inn, told("Va.", target="vela"), action("Usas.", target="vela"))
    found = candidates(GameRuntime(str(inn.path), "episode-01"))
    assert [r.reason for r in found.unrenderable] == ["it is an order to 'paje'"]
    assert "usar vela" in found.commands()


def test_a_rule_of_the_turn_for_somebody_who_does_not_exist(inn):
    rules(inn)
    runtime = GameRuntime(str(inn.path), "episode-01")
    ghost = HyperEdge("g", "g", 1, Clique(subject="duende", verb="@tick"), [], "")
    assert runtime.graph.failed_predicate(
        ghost, ParsedCommand("ana", "@tick", None), runtime.state
    ) == "subject"

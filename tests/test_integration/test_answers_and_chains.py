"""Answering a question of the world, and orders joined by a conjunction
(tdd.md §4.2, E11, and §4.15)."""

import pytest

from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    passage,
    thing,
    world,
)

WORDS = {**VOCABULARY, "conjunctions": ["y", ","], "address_marks": [","],
         "order_separators": ["."], "speech_verbs": ["dejar"],
         "directions": {"norte": ["n"]}}


def ask(output, link, **clique):
    return {**action(output, 0, **clique), "asks": link, "time_passes": False}


@pytest.fixture
def shed(world):  # noqa: F811
    world.write("shared/vocabulary.yaml", WORDS)
    world.write("episode-01/cosas/usar.yaml", thing("mirar", "casa"))
    world.write("episode-01/cosas/paje.yaml", thing("paje", "casa"))
    world.write("episode-01/macros/m.yaml", [passage("n", "norte")])
    world.write("episode-01/actions/a.yaml", [
        ask("¿Usar qué?", "", target="@none"),
        ask("¿Abrir con qué?", "con", verb="abrir", target="*"),
        action("Abres {name} con {said_instrument}.", 1, verb="abrir",
               target="*", instrument="*"),
        action("Usas {name}.", target="*"),
        action("Miras.", verb="mirar", target=None),
        action("No está.", verb="tomar", target="@absent"),
        action("El paje usa {name}.", subject="paje", target="*"),
        action("El paje mira.", subject="paje", verb="mirar", target=None),
        action("Dices {said}.", verb="dejar", target=None),
    ])
    return world


@pytest.mark.parametrize(("orders", "said"), [
    (["usar", "la vela"], ["¿Usar qué?", "Usas vela."]),
    (["abrir vela", "pala"], ["¿Abrir con qué?", "Abres vela con pala."]),
    (["abrir vela", "con la pala"], ["¿Abrir con qué?", "Abres vela con pala."]),
    (["usar", "ir norte"], ["¿Usar qué?", "Entras en sotano."]),
    (["usar", "duende"], ["¿Usar qué?", "No ves «duende» por aquí."]),
    (["usar", "mirar y usar pala", "vela"],
     ["¿Usar qué?", "Miras.|Usas pala.", "No conozco la palabra «vela»."]),
])
def test_the_answer_completes_the_order(shed, orders, said):
    assert shed.play(*orders) == said


def test_only_the_next_order_answers(shed):
    assert shed.play("usar", "", "vela")[2] == "No conozco la palabra «vela»."


@pytest.mark.parametrize(("order", "said"), [
    ("usar vela y ir norte", "Usas vela.|Entras en sotano."),
    ("usar vela y pala y abrir vela con pala",
     "vela: Usas vela.|pala: Usas pala.|Abres vela con pala."),
    ("usar vela, usar pala. usar vela", "Usas vela.|Usas pala.|Usas vela."),
    ("usar vela y mirar", "vela: Usas vela.|mirar: Usas mirar."),  # a thing
    ("usar duende y ir norte", "No ves «duende» por aquí."),  # it went wrong
    ("dejar esto y usar vela", "Dices dejar esto y usar vela."),
    ("paje, usar vela y mirarla", "vela: El paje usa vela.|mirarla: No ves «mirarla» por aquí."),
    ("paje, usar vela y usar gato", "El paje usa vela.|No ves «gato» por aquí."),
    ("paje, usar vela y usar vela", "El paje usa vela.|El paje usa vela."),
    ("usar vela y", "Usas vela."),
    ("usar vela y n", "Usas vela.|Entras en sotano."),
    ("usar vela y n y usar pala", "Usas vela.|Entras en sotano.|Usas pala."),
    ("n y usar pala", "Entras en sotano.|Usas pala."),
    ("usar vela y n pala", "vela: Usas vela.|n pala: No ves «n pala» por aquí."),
    ("usar y usar vela", "¿Usar qué?"),
    ("tomar duende y usar vela", "No está."),  # answered, but not done
])
def test_a_conjunction_and_a_verb_start_another_order(shed, order, said):
    assert shed.play(order) == [said]


def test_what_is_said_aloud_is_not_an_order(shed):
    shed.write("episode-01/macros/m.yaml", [
        passage("p", "puerta", requires_text="x", question="¿Clave?")])
    said = shed.play("abrir puerta diciendo usar y usar vela")
    assert "Usas vela." not in said[0]


@pytest.mark.parametrize("rule", [
    {**action("", target="@none"), "asks": ""},
    {**action("Qué.", verb="@each usar", target="*"), "asks": ""},
])
def test_a_question_needs_words_and_somebody_to_answer(shed, rule):
    shed.write("episode-01/actions/a.yaml", [
        {**rule, "hyper_edge_id": "r"}, action("Usas.", target="vela")])
    assert shed.problems() == [
        "Episode 'episode-01': action 'r' cannot have 'asks': "
        "it puts no question to anybody"]

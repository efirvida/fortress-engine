"""What the player reads when a command is not understood, and what follows."""

from pathlib import Path

import pytest

from fortress_engine.engine.perception import perceive
from fortress_engine.engine.graph import DualGraphEngine, MacroEdge
from fortress_engine.engine.state import WorldState
from fortress_engine.entities.entity import Entity, ParsedCommand, ParseProblem
from fortress_engine.entities.loader import EntityLoader
from fortress_engine.events.event_types import EngineEvent
from fortress_engine.plugins.classic_parser import ClassicParser
from fortress_engine.plugins.parser_interface import MinimalParser
from fortress_engine.plugins.template_narrator import _NO_ACTION_REASONS, TemplateNarrator
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    passage,
    thing,
    world,
)


@pytest.fixture
def keys(world):  # noqa: F811
    """Two keys, two chests and two doors that share their first word."""
    world.write("episode-01/items/keys.yaml", [
        thing("k1", "casa", "Llave roja"), thing("k2", "casa", "Llave azul"),
        thing("c1", "casa", "Cofre viejo"), thing("c2", "casa", "Cofre nuevo"),
    ])
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "Puerta_verde"), passage("p2", "Puerta negra"),
    ])
    world.write("episode-01/actions/a.yaml", [
        action("Encaja.", target="k2", instrument="c1"),
    ])
    return world


def errors(world) -> list[tuple[str, dict]]:  # noqa: F811
    return [
        (e.payload["error_code"], e.payload["data"])
        for e in world.events if e.type == "error_output"
    ]


def test_each_problem_has_its_own_words(keys):
    assert keys.play("bailar", "usar dragón", "usar llave", "ir puerta", "usar cofre viejo") == [
        "No conozco la palabra «bailar».",
        "No ves «dragon» por aquí.",
        "¿A cuál te refieres: Llave roja, Llave azul?",
        "¿A cuál te refieres: Puerta verde, Puerta negra?",
        "No puedes hacer eso con Cofre viejo.",
    ]
    assert errors(keys)[2] == ("ambiguous", {
        "verb": "usar", "protagonist_id": "ana", "phrase": "llave",
        "candidates": ["Llave roja", "Llave azul"],
    })


def test_nothing_written(keys):
    assert keys.play("   ") == ["¿Qué quieres hacer?"]


def test_answers_complete_the_command_one_question_at_a_time(keys):
    assert keys.play("usar llave con cofre", "la azul", "viejo") == [
        "¿A cuál te refieres: Llave roja, Llave azul?",
        "¿A cuál te refieres: Cofre viejo, Cofre nuevo?",
        "Encaja.",
    ]


def test_an_answer_may_pick_a_passage(keys):
    keys.play("ir puerta", "la verde")
    assert keys.where("ana") == "sotano"


@pytest.mark.parametrize("between,reads", [
    ("usar cofre viejo", "No puedes hacer eso con Cofre viejo."),
    ("esperar", None),
])
def test_any_other_command_drops_the_question(keys, between, reads):
    texts = keys.play("usar llave con cofre viejo", between, "azul")
    assert texts[-1] == "No conozco la palabra «azul»."
    if reads:
        assert texts[1] == reads


def test_an_answer_that_picks_nothing_is_a_command(keys):
    assert keys.play("usar llave con cofre viejo", "verde", "azul")[1:] == [
        "No conozco la palabra «verde».", "No conozco la palabra «azul».",
    ]


def test_a_visible_passage_was_understood(keys):
    assert keys.play("mirar puerta negra") == ["No entiendes cómo hacer 'mirar' aquí."]


def test_the_parser_reports_and_keeps_the_words():
    state = WorldState(
        entities={
            "h": Entity("h", "x", "Hero", {}, "room"),
            "a": Entity("a", "x", "Red key", {}, "room"),
            "b": Entity("b", "x", "Blue key", {}, "h"),
        },
        player_controlled_entities=["h"], active_protagonist_id="h",
    )
    parser = ClassicParser(vocabulary=VOCABULARY)
    assert parser.parse("usar key con gem a red", perceive(state)) == ParsedCommand(
        "h", "usar", "key", "a", "gem",
        problems=(
            ParseProblem("ambiguous", "target", "key", ("b", "a")),
            ParseProblem("not_in_scope", "instrument", "gem"),
        ),
        words={"target": "key", "instrument": "gem", "context": "red"},
    )
    assert parser.parse("bailar", perceive(state)).problems == (
        ParseProblem("unknown_verb", "verb", "bailar"),
    )
    assert parser.parse("usar red key", perceive(state)).problems == ()
    for some_parser in (parser, MinimalParser()):
        assert some_parser.parse(" ", perceive(state)).problems == (ParseProblem("empty", "verb"),)


def test_choosing_a_name():
    parser = ClassicParser(vocabulary=VOCABULARY)
    names = {"a": "Llave roja", "b": "Llave azul"}
    assert parser.choose("la ROJA", names) == "a"
    assert parser.choose("llave", names) is None
    assert parser.choose("verde", names) is None
    assert parser.choose("la", names) is None
    assert MinimalParser().choose("roja", names) is None


def test_a_terse_world_stays_terse():
    def say(messages: dict, code: str) -> str | None:
        event = EngineEvent.create("error_output", 0, {
            "error_code": code, "data": {"phrase": "x", "candidates": ["A", "B"]},
        })
        return TemplateNarrator(messages=messages).handle_event(event, None)

    terse = {"error_output.no_action": "¿Eh?"}
    for code in _NO_ACTION_REASONS:
        assert say(terse, code) == "¿Eh?"
    precise = {**terse, "error_output.ambiguous": "¿{candidates}?"}
    assert say(precise, "ambiguous") == "¿A, B?"
    assert say({}, "not_in_scope") == "No ves «x» por aquí."


def test_fortaleza_never_says_more_than_the_original():
    root = Path(__file__).parents[2] / "worlds" / "fortaleza"
    messages = EntityLoader(str(root)).load_vocabulary().messages
    narrator = TemplateNarrator(messages=messages)
    assert {
        narrator._messages[f"error_output.{code}"]
        for code in ("no_action", *_NO_ACTION_REASONS)
        if code != "empty"
    } == {"No le comprendo."}
    assert narrator._messages["error_output.empty"] == ""


def test_passages_named_returns_every_tie():
    graph = DualGraphEngine()
    for edge_id, name in (("1", "Puerta roja"), ("2", "Puerta azul"), ("3", "Puerta azul rota")):
        graph.add_macro_edge(MacroEdge(edge_id, "a", "b", "unidirectional", name))

    def ids(name: str) -> list[str]:
        return [e.macro_edge_id for e in graph.passages_named("a", name)]

    assert ids("puerta") == ["1", "2"]
    assert ids("puerta azul") == ["2"]
    assert ids("rota") == ["3"]
    assert ids("ventana") == ids("") == []

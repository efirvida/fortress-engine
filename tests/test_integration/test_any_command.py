"""Rules that answer whatever is ordered (tdd.md §4.2, E9): a deep sleep."""

import pytest

from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    passage,
    world,
)
from tests.test_integration.test_tick_rules import count, set_flag, tick


def anything(output, priority=5, operators=(), **clique):
    return action(output, priority, operators,
                  **{"verb": "@any", "target": None, **clique})


@pytest.fixture
def dream(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [
        action("Usas {name}.", target="vela"),
        action("Miras.", verb="mirar", target=None),
        action("Despiertas.", 9, verb="dejar", target=None),
        tick("", [count("turnos")]),
    ])
    world.write("shared/vocabulary.yaml", {
        **VOCABULARY, "conjunctions": ["y"], "order_separators": ["."]})
    world.write("episode-01/macros/m.yaml", [passage("m", "puerta")])
    return world


def rules(world, *some):
    world.write("episode-01/actions/b.yaml", list(some))
    assert world.problems() == []


def test_it_answers_whatever_is_said(dream):
    rules(dream, {**anything("«{said}»... {last_word}."), "time_passes": False})
    assert dream.play("usar  la vela", "volar alto", "usar unicornio", "mirar") == [
        "«usar la vela»... vela.", "«volar alto»... alto.",
        "«usar unicornio»... unicornio.", "«mirar»... mirar.",
    ]
    assert dream.state.get_flag("turnos") is False


def test_a_rule_that_goes_first_still_answers(dream):
    rules(dream, anything("Zzz."))
    assert dream.play("dejar", "usar vela. mirar") == ["Despiertas.", "Zzz.|Zzz."]
    rules(dream, anything("Zzz.", priority=1))
    assert dream.play("usar vela", "volar") == ["Usas vela.", "Zzz."]


def test_passages_go_first_and_silence_is_no_order(dream):
    rules(dream, anything("Zzz."))
    said = dream.play("", "ir puerta")
    assert "Zzz." not in said[0]
    assert dream.state.get_entity("ana").spatial_anchor == "sotano"


def test_it_answers_once_however_much_is_named(dream):
    rules(dream, anything("Zzz.", operators=[count("veces")]))
    assert dream.play("usar vela y pala") == ["Zzz."]
    assert dream.state.get_flag("veces") == 1
    rules(dream, anything("{name}: zzz.", target="*"))
    assert dream.play("usar vela y pala") == [
        "vela: vela: zzz.|pala: pala: zzz."]


def test_with_a_target_only_what_is_understood(dream):
    rules(dream, anything("Nada.", target="@none"), anything("Eso no.", target="*"))
    said = dream.play("mirar", "mirar vela", "volar", "volar vela", "mirar duende")
    assert said[:2] == ["Nada.", "Eso no."]
    assert not {"Nada.", "Eso no."} & set(said[2:])


def test_only_while_its_conditions_hold(dream):
    rules(dream, anything("Zzz.", flag="dormida"),
          action("Te duermes.", verb="tomar", target=None,
                 operators=[set_flag("dormida")]))
    assert dream.play("mirar", "tomar", "mirar") == ["Miras.", "Te duermes.", "Zzz."]


def test_what_can_be_done_meanwhile(dream):
    def verbs():
        graph = dream.session.orchestrator._graph
        return {a.verb for a in graph.available_actions(dream.state)}

    rules(dream, anything("Zzz.", flag="dormida"),
          action("Te duermes.", verb="tomar", target="@none",
                 operators=[set_flag("dormida")]))
    dream.play("mirar")
    assert verbs() == {"usar", "mirar", "dejar", "tomar"}
    dream.play("tomar")
    assert verbs() == {"dejar"}


def test_typing_its_name_is_not_an_order_of_its_own(dream):
    rules(dream, anything("Zzz.", priority=-1, target="@none"))
    assert "Zzz." not in dream.play("@any")[0]

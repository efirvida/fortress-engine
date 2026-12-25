"""Lists where rules of the world present each thing (tdd.md §4.16).

A museum room with a statue, a chest and what it holds.
"""

import pytest

from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.autoplay.solver import Solver
from fortress_engine.entities.loader import EntityLoader
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    thing,
    world,
)


def show(output, target="*", priority=0, verb="@sala", when=()):
    rule = action(output, verb=verb, target=target, priority=priority)
    return {**rule, "when": list(when)}


@pytest.fixture
def museum(world):  # noqa: F811
    world.write("episode-01/cosas/vela.yaml", thing("vela", "casa", position=1))
    world.write("episode-01/cosas/arca.yaml", thing(
        "arca", "casa", position=2, reach_inside=False))
    world.write("episode-01/cosas/copa.yaml", thing("copa", "arca"))
    world.write("episode-01/cosas/anillo.yaml", thing("anillo", "arca"))
    world.write("episode-01/actions/a.yaml", [
        action("{name}:\n{contents:@sala}", verb="mirar", target="@none"),
        action("Abierta.", verb="abrir", target="arca", operators=[
            {"type": "TRANSFORM", "entity": "arca", "component": "reach_inside",
             "old_value": False, "new_value": True}]),
        action("Tuyo.", verb="tomar", target="*", operators=[
            {"type": "TRANSFER", "entity": "*", "to_container": "player"}]),
        action("Dejado.", verb="dejar", target="*", operators=[
            {"type": "TRANSFER", "entity": "*", "to_container": "@anchor"}]),
        show("Hay {name}."),
        show("El arca reluce.\n{inside:@fila}", target="arca", priority=1),
        show("  - {name}", verb="@fila"),
    ])
    return world


def test_each_thing_has_its_sentence(museum):
    assert museum.play("mirar", "abrir arca", "mirar") == [
        "casa:\nHay vela.\nEl arca reluce.",
        "Abierta.",
        "casa:\nHay vela.\nEl arca reluce.\n  - anillo\n  - copa",
    ]


def test_what_moves_goes_last(museum):
    assert museum.play("tomar vela", "mirar", "dejar vela", "mirar") == [
        "Tuyo.", "casa:\nEl arca reluce.",
        "Dejado.", "casa:\nEl arca reluce.\nHay vela.",
    ]


def test_the_last_to_move_may_go_first(museum):
    museum.write("episode-01/cosas/copa.yaml", thing("copa", "casa", position=3))
    museum.write("episode-01/actions/b.yaml", [
        action("{contents:@fila|newest}", verb="usar", target="@none")])
    assert museum.play(
        "usar", "tomar copa", "dejar copa", "usar", "tomar arca", "dejar arca", "usar",
    )[::3] == [
        "  - vela\n  - arca\n  - copa",
        "  - copa\n  - vela\n  - arca",
        "  - arca\n  - copa\n  - vela",
    ]


def test_what_is_carried(museum):
    museum.write("episode-01/actions/b.yaml", [
        action("Llevas:\n{carried:@fila}", verb="usar", target="@none")])
    assert museum.play("usar", "tomar vela", "usar") == [
        "Llevas:\n  - pala", "Tuyo.", "Llevas:\n  - pala\n  - vela",
    ]


def test_an_empty_list_takes_its_line(museum):
    museum.write("episode-01/actions/a.yaml", [
        action("Nada{contents:@sala}\nfin", verb="mirar", target="@none"),
        action("Sala:\n{contents:@sala}\nfin", verb="usar", target="@none"),
        show("", target="vela"),  # it is there, but goes unsaid
    ])
    assert museum.play("mirar", "usar") == ["Nada\nfin", "Sala:\nfin"]


def test_a_list_may_start_the_text(museum):
    museum.write("episode-01/actions/a.yaml", [
        action("{contents:@sala}", verb="mirar", target="@none"),
        show("{NAME}", target="vela"),
    ])
    assert museum.play("mirar") == ["VELA"]


def test_a_rule_looks_at_the_state(museum):
    museum.write("episode-01/actions/b.yaml", [
        show("Una luz.", target="vela", priority=5, when=[
            {"type": "flag_is_set", "flag": "noche"}]),
        action("Es de noche.", verb="usar", target="@none", operators=[
            {"type": "FLAG", "flag": "noche", "value": True}]),
    ])
    assert museum.play("mirar", "usar", "mirar") == [
        "casa:\nHay vela.\nEl arca reluce.", "Es de noche.",
        "casa:\nUna luz.\nEl arca reluce.",
    ]


def test_a_list_within_the_same_list_ends(museum):
    museum.write("episode-01/actions/a.yaml", [
        action("{contents:@sala}", verb="mirar", target="@none"),
        show("{name}[{contents:@sala}]"),
    ])
    assert museum.play("mirar") == ["vela[arca[]]\narca[vela[]]"]


def test_who_looks_is_left_out(museum):
    museum.write("episode-01/actions/a.yaml", [
        action("{inside:@sala}", verb="mirar", target="@none"), show("{name}"),
    ])
    assert museum.play("mirar") == ["vela\narca"]


def test_nobody_can_type_it(museum):
    vocabulary = {**VOCABULARY, "verbs": {**VOCABULARY["verbs"], "@sala": ["sala"]}}
    museum.write("shared/vocabulary.yaml", vocabulary)
    typed = museum.play("sala vela", "@fila vela")
    assert "Hay vela." not in typed[0] and "  - vela" not in typed[1]


def test_the_world_is_checked(museum):
    assert museum.problems() == []
    museum.write("episode-01/actions/b.yaml", [
        {**show("x", priority=7), "hyper_edge_id": "x",
         "operators": [{"type": "FLAG", "flag": "f", "value": True}]},
        {**action("{contents:@nada} {inside:@tick|newest}", verb="usar", target="vela"),
         "hyper_edge_id": "y"},
    ])
    assert museum.problems() == [
        "Episode 'episode-01': action 'x' is a @sala rule: it cannot have operators",
        "Episode 'episode-01': action 'y' lists with '@nada', which has no rules",
        "Episode 'episode-01': action 'y' lists with '@tick', which has no rules",
    ]


def test_the_robots_do_not_try_them(museum):
    museum.write("episodes/uno.yaml", {
        "id": "episode-01", "name": "Uno", "order": 1, "start_anchor": "casa",
        "goal": {"conditions": [
            {"type": "entity_in_room", "entity": "copa", "room": "player"}]},
        "carry_over": {},
    })
    loader = EntityLoader(str(museum.path))
    verdict = Solver(loader, loader.load_episodes()[0]).solve(max_turns=2000)
    assert verdict.walkthrough == ["abrir arca", "tomar copa"]
    runtime = GameRuntime(museum.path, "episode-01")
    offered = runtime.graph.available_actions(runtime.state)
    assert {a.verb for a in offered} == {"mirar", "abrir", "tomar", "dejar"}


def test_what_has_nothing_to_tell_says_nothing(museum):
    # Neither the action nor the rule of the turn: the lists are empty.
    museum.write("episode-01/actions/b.yaml", [
        action("{inside:@fila}", verb="abrir", target="vela"),
        action("{contents:@nada}", verb="@tick"),
        show("Nunca.", verb="@nada", target="copa"),
    ])
    assert museum.play("abrir vela") == [""]

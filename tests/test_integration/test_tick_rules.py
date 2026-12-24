"""Rules that run by themselves every turn (tdd.md §4.1, rule T11)."""

import pytest

from fortress_engine.autoplay.domain import ActionDomain
from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.engine.graph import Clique, HyperEdge, order_conflict
from fortress_engine.engine.session import build_session
from fortress_engine.persistence.sqlite_repository import SQLiteWorldStateRepository
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    passage,
    thing,
    world,
)


def tick(output, operators=(), when=(), priority=0, **clique):
    rule = action(output, priority, operators, **{"verb": "@tick", **clique})
    if "subject" not in clique:
        del rule["clique"]["subject"]
    return rule | {"when": list(when)}


def count(flag, add=1):
    return {"type": "FLAG", "flag": flag, "add": add}


def set_flag(flag, value=True):
    return {"type": "FLAG", "flag": flag, "value": value}


def is_set(flag):
    return {"type": "flag_is_set", "flag": flag}


def compare(flag, op, value):
    return {"type": "flag_compare", "flag": flag, "op": op, "value": value}


@pytest.fixture
def clock(world):  # noqa: F811
    """A world whose clock counts turns, with a way to win, die or fail."""
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "Puerta"),
        passage("p2", "Reja", requires_item="vela"),
        passage("p3", "Arcon", requires_text="abrete", open=False),
    ])
    world.write("episode-01/cosas/roca.yaml", thing("roca", "casa", portable=False))
    world.write("episode-01/actions/a.yaml", [
        tick("", [count("turnos")]),
        action("Bien.", target="vela"),
        action("Ganas.", operators=[set_flag("fin")], target="pala"),
        action("Mueres.", operators=[set_flag("player_dead")], target="@none"),
        action("Pesa.", verb="tomar", target="roca", operators=[
            {"type": "TRANSFER", "entity": "roca", "from_container": "casa",
             "to_container": "player"},
        ]),
    ])
    return world


@pytest.mark.parametrize("command,turns", [
    ("usar vela", 1), ("ir puerta", 1), ("esperar", 1), ("abrir arcon diciendo abrete", 1),
    ("bailar", 0), ("ir reja", 0), ("tomar roca", 0), ("abrir arcon", 0), ("inventario", 0),
    ("usar pala", 0), ("usar", 0), ("@tick", 0),
])
def test_when_time_passes(clock, command, turns):
    clock.play(command)
    assert clock.state.get_flag("turnos") == turns
    assert [e.payload["turn_number"] for e in clock.events if e.type == "turn_ended"] == (
        [] if command == "inventario" else [1]
    )


def test_waiting_resolves_no_action(clock):
    clock.play("esperar")
    ended = [e.payload for e in clock.events if e.type == "turn_ended"]
    assert ended == [{"turn_number": 1, "actions_resolved": 0}]


def test_every_rule_that_applies_runs_in_order(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [
        tick("Tercera.", when=[is_set("a"), is_set("b")], priority=-1),
        tick("Primera.", [set_flag("a")], priority=2),
        tick("Segunda.", [set_flag("b")], when=[is_set("a")], priority=1),
        tick("Nunca.", when=[is_set("c")], priority=3),
    ])
    assert world.play("esperar") == ["Primera.|Segunda.|Tercera."]
    assert [
        (e.payload["hyper_edge_id"], e.payload["operators_executed"], e.payload["has_effects"])
        for e in world.events if e.type == "action_resolved"
    ] == [("Primera.", ["FLAG"], True), ("Segunda.", ["FLAG"], True), ("Tercera.", [], False)]


def test_a_deadline_kills_and_stops_the_rest(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [
        tick("", [count("turnos")], priority=3),
        tick("El techo cae.", [set_flag("player_dead")], [compare("turnos", "gte", 2)], 2),
        tick("Sigue.", priority=1),
    ])
    assert world.play("esperar", "esperar", "esperar") == [
        "Sigue.", "El techo cae.|Fin del juego.", "Fin del juego.",
    ]
    assert world.state.get_flag("turnos") == 2


def test_a_rule_can_win_the_game(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [tick("Amanece.", [set_flag("fin")])])
    world.play("esperar")
    assert [e.type for e in world.events][-3:] == [
        "episode_completed", "game_completed", "turn_ended",
    ]


@pytest.fixture
def troll(world):  # noqa: F811
    """A troll that walks between the two rooms and says so."""
    world.write("episode-01/seres/troll.yaml", thing("troll", "sotano", "Trol"))

    def walks(start, end, priority):
        return tick(
            f"{{name}} va a {end}.",
            [{"type": "TELEPORT", "entity": "troll", "to_anchor": end},
             count("pasos")],
            [{"type": "entity_in_room", "entity": "troll", "room": start},
             compare("pasos", "lt", priority)],
            subject="troll",
        ) | {"hyper_edge_id": start}

    world.write("episode-01/actions/a.yaml", [
        walks("sotano", "casa", 1), walks("casa", "sotano", 2) | {"priority": 1},
        tick("{name} gruñe.", priority=-1, subject="troll",
             when=[{"type": "entity_in_room", "entity": "player", "room": "@anchor"}]),
        action("Cae.", target="vela", operators=[
            {"type": "TRANSFER", "entity": "troll", "to_container": None},
        ]),
    ])
    return world


def test_somebody_else_acts_and_is_seen_coming_and_going(troll):
    assert troll.play("esperar", "esperar", "esperar") == [
        "Trol va a casa.|Trol gruñe.", "Trol va a sotano.", "",
    ]


def test_out_of_sight_it_acts_in_silence(troll):
    troll.write("episode-01/macros/m.yaml", [passage("p1", "Puerta", to="lejos")])
    troll.write("episode-01/sitios/lejos.yaml", thing("lejos", None))
    assert troll.play("ir puerta") == ["Entras en lejos."]
    assert troll.where("troll") == "casa"


def test_the_destroyed_do_not_act(troll):
    assert troll.play("esperar", "usar vela", "esperar") == [
        "Trol va a casa.|Trol gruñe.", "Cae.", "",
    ]


def test_a_rule_that_cannot_be_done_says_nothing(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [tick("Roba.", [
        set_flag("robado"),
        {"type": "TRANSFER", "entity": "vela", "from_container": "player",
         "to_container": "sotano"},
    ])])
    assert world.play("esperar") == [""]
    assert world.state.get_flag("robado") is False
    assert {e.type for e in world.events} == {"turn_started", "turn_ended"}


def test_saved_games_keep_what_happened_by_itself(clock, tmp_path):
    def session():
        return build_session(
            clock.path, output=lambda _: None,
            repository=SQLiteWorldStateRepository(str(tmp_path / "games.db")),
        )

    first, second = session(), session()
    for command in ("esperar", "usar vela", "guardar"):
        first.orchestrator.execute_turn(command)
    second.orchestrator.execute_turn("cargar")
    assert second.state.get_flag("turnos") == 2
    assert second.state.to_dict() == first.state.to_dict()


def test_what_a_rule_cannot_ask(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [
        tick("x", target="vela", instrument_any=True),
        tick("y", when=[{"type": "entity_dead", "entity": "@target"}]),
    ])
    assert world.problems() == [
        "Episode 'episode-01': action 'x' is a @tick rule: it cannot have 'target'",
        "Episode 'episode-01': action 'x' is a @tick rule: it cannot have 'instrument_any'",
        "Episode 'episode-01': action 'y' condition 'entity_dead' entity '@target' "
        "does not exist",
    ]


def test_equal_rules_do_not_conflict():
    a, b = (HyperEdge(i, i, 0, Clique(verb="@tick")) for i in "ab")
    assert order_conflict(a, b) is False


def test_autoplay_does_not_try_to_say_them(clock):
    domain = ActionDomain(GameRuntime(str(clock.path), "episode-01"))
    assert {a.spec.verb for a in domain.actions if a.spec.kind != "move"} == {"usar", "tomar"}


def test_what_is_carried_is_noticed(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [tick("{name} vibra.", subject="pala")])
    assert world.play("esperar") == ["pala vibra."]

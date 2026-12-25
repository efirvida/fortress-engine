"""How a world lists what it holds and what it takes the player's words for.

tdd.md §4.4 (order) and §4.15 (names).  Each rule in a tiny world of its own.
"""

from datetime import datetime
from unittest.mock import patch

import pytest
import yaml

from fortress_engine.autoplay.domain import ActionDomain
from fortress_engine.autoplay.explorer import BlindExplorer
from fortress_engine.autoplay.graph_audit import GraphAudit
from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.cli.main import main
from fortress_engine.engine.state import WorldState
from fortress_engine.entities.entity import Entity, GoalCondition
from fortress_engine.engine.conditions import holds
from fortress_engine.entities.loader import EntityLoader
from fortress_engine.events.event_types import EngineEvent
from fortress_engine.plugins.template_narrator import TemplateNarrator
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    passage,
    thing,
    world,
)

LOOK = {**action("{contents}", verb="mirar", target="@none")}
MOVES = [
    LOOK,
    action("tomado", verb="tomar", target="*", operators=[
        {"type": "TRANSFER", "entity": "*", "from_container": "@anchor",
         "to_container": "player"}]),
    action("dejado", verb="dejar", target="*", operators=[
        {"type": "TRANSFER", "entity": "*", "from_container": "player",
         "to_container": "@anchor"}]),
]


def vocabulary(world, **extra):  # noqa: F811
    world.write("shared/vocabulary.yaml", {**VOCABULARY, **extra})


# --- order ------------------------------------------------------------------


def test_things_and_passages_share_one_list(world):  # noqa: F811
    world.write("episode-01/cosas/vela.yaml", thing("vela", "casa", position=1))
    world.write("episode-01/cosas/arca.yaml", thing("arca", "casa", position=3))
    world.write("episode-01/cosas/saco.yaml", thing("saco", "casa"))
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "Puerta", position=2), passage("p2", "trampilla_vieja"),
    ])
    world.write("episode-01/actions/a.yaml", MOVES)
    assert world.play(
        "mirar", "tomar vela", "dejar pala", "mirar", "dejar vela", "mirar",
        "deshacer", "mirar",
    )[1:] == [
        "tomado", "dejado",
        "Puerta, arca, saco, pala, Trampilla vieja",
        "dejado",
        "Puerta, arca, saco, pala, vela, Trampilla vieja",
        "Deshecho: «dejar vela».",
        "Puerta, arca, saco, pala, Trampilla vieja",
    ]
    assert world.state.arrivals == ["vela", "pala"]
    again = WorldState.from_dict(world.state.to_dict())
    assert (again.arrivals, again.visited) == (["vela", "pala"], {"casa"})


def test_lines_and_capitals(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [
        action("Ves:\n{contents_lines}", verb="mirar", target="@none"),
        action('"{SAID_TARGET}" con {said_instrument} a {said_context} {NADA}'),
    ])
    assert world.play("mirar", "usar Dragón con Flor a la Luna") == [
        "Ves:\nvela\nPuerta de madera", '"DRAGON" con flor a luna {NADA}',
    ]


def test_namesakes_are_listed_once(world):  # noqa: F811
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "Puerta"), passage("p2", "Puerta", "casa"),
    ])
    world.write("episode-01/actions/a.yaml", [LOOK])
    assert world.play("mirar") == ["vela, Puerta"]


def test_the_exact_name_wins_over_a_longer_one_listed_later(world):  # noqa: F811
    """The antechamber of the Labyrinth: «Puerta» and «Puerta de madera»."""
    vocabulary(world, name_choice="first")
    world.write("episode-01/macros/m.yaml", [
        passage("p2", "Puerta de madera", "casa", position=2),
        passage("p1", "Puerta", position=0),
    ])
    assert world.play("ir puerta") == ["Entras en sotano."]


def test_what_appears_takes_its_place(world):  # noqa: F811
    world.write("episode-01/cosas/vela.yaml", thing("vela", "casa", position=2))
    world.write("episode-01/cosas/oro.yaml", thing("oro", None, position=1))
    world.write("episode-01/cosas/gato.yaml", thing("gato", None))
    world.write("episode-01/actions/a.yaml", [
        LOOK,
        action("aparece", operators=[
            {"type": "TELEPORT", "entity": e, "to_anchor": "casa"}
            for e in ("gato", "oro")
        ]),
        # The second one fails, so the first never happened.
        action("falla", verb="tomar", operators=[
            {"type": "TRANSFER", "entity": "vela", "to_container": "sotano"},
            {"type": "TRANSFER", "entity": "vela", "from_container": "player",
             "to_container": "sotano"},
        ]),
    ])
    said = world.play("tomar", "usar", "mirar")
    assert said[2] == "oro, vela, gato, Puerta de madera"
    assert world.state.arrivals == ["gato"]


def test_the_solver_goes_back_to_the_same_order(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", MOVES)
    runtime = GameRuntime(world.path, "episode-01")
    start = runtime.checkpoint()
    key = runtime.state_key()
    runtime.step("dejar pala")
    runtime.step("ir puerta")
    moved = runtime.checkpoint()
    assert (moved.arrivals, moved.visited) == (("pala",), {"casa", "sotano"})
    runtime.restore(start)
    assert (runtime.state.arrivals, runtime.state.visited) == ([], {"casa"})
    assert runtime.state_key() == key


# --- names ------------------------------------------------------------------


def named_first(world, **extra):  # noqa: F811
    vocabulary(world, name_choice="first", **extra)
    world.write("episode-01/cosas/vela.yaml", thing("vela", "casa", "Vela roja", position=0))
    world.write("episode-01/cosas/vela2.yaml", thing("vela2", "casa", "Vela", position=5))
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "Puerta vieja", position=1), passage("p2", "Puerta", position=2),
    ])


def test_the_first_name_that_fits(world):  # noqa: F811
    named_first(world)
    world.write("episode-01/actions/a.yaml", [
        action("{name}", target="*"), action("paso {name}", target="@passage"),
    ])
    assert world.play(
        "usar roja", "usar vela", "usar vieja", "usar puerta", "usar pala",
    ) == ["Vela roja", "Vela", "paso Puerta vieja", "paso Puerta", "pala"]


def test_each_verb_looks_where_it_is_told(world):  # noqa: F811
    named_first(world, scopes={
        "tomar": ["around"], "dejar": ["carried"], "@instrument": ["carried"],
        "@context": ["around"],
    })
    world.write("episode-01/actions/a.yaml", [
        *MOVES[1:],
        action("no hay {said_target}", priority=0, verb="tomar"),
        action("no llevas {said_target}", priority=9, verb="dejar", target="@absent"),
        action("sin {said_instrument}", priority=5, instrument="@absent"),
        action("nadie es {said_context}", priority=4, context="@absent"),
        action("con todo", priority=3, instrument="*", context="*"),
        action("a secas", priority=1),
    ])
    assert world.play(
        # "pala" and "vela" are also the ids of what is out of reach.
        "tomar pala", "dejar vela", "dejar pala", "tomar pala",
        "usar puerta con vela", "usar puerta a pala",
        "usar puerta con pala a vela", "usar puerta",
    ) == [
        "no hay pala", "no llevas vela", "dejado", "tomado", "sin vela", "nadie es pala",
        "con todo", "a secas",
    ]


def test_scopes_in_a_world_that_takes_the_best_name(world):  # noqa: F811
    vocabulary(world, scopes={"tomar": ["around"]})
    world.write("episode-01/actions/a.yaml", [
        *MOVES, action("no", priority=0, verb="tomar"),
    ])
    assert world.play("tomar vela", "tomar vela") == ["tomado", "no"]


def test_only_some_verbs_take_complements(world):  # noqa: F811
    vocabulary(
        world, name_choice="first", speaking_verbs=["abrir"],
        instrument_verbs=["usar"], recipient_verbs=["dejar"],
    )
    world.write("episode-01/actions/a.yaml", [
        action("{said_target}/{said_instrument}/{said_context}", verb=verb)
        for verb in ("usar", "dejar", "ir")
    ])
    assert world.play(
        "usar x con y a z", "dejar x con y a z", "ir x con y diciendo z",
    ) == ["x/y a z/", "x con y//z", "x con y diciendo z//"]


def test_scopes_name_known_verbs(world):  # noqa: F811
    vocabulary(world, scopes={"volar": ["around"], "tomar": ["carried"]})
    with pytest.raises(ValueError, match=r"scopes of unknown verbs: \['volar'\]"):
        EntityLoader(str(world.path)).load_vocabulary()


def test_the_other_one_named_and_an_empty_bag(world):  # noqa: F811
    world.write("episode-01/cosas/gato.yaml", thing("gato", "casa", vivo=True))
    alive = {"type": "entity_has_component", "entity": "@context",
             "component": "vivo", "value": True}
    world.write("episode-01/actions/a.yaml", [
        *MOVES,
        {**action("nada que dar", priority=9),
         "when": [{"type": "container_empty", "room": "player"}]},
        {**action("ronronea", priority=5), "when": [alive]},
        action("ni caso", priority=0),
    ])
    assert world.play(
        "usar pala a gato", "usar pala a vela", "usar pala", "dejar pala",
        "usar pala a gato",
    ) == ["ronronea", "ni caso", "ni caso", "dejado", "nada que dar"]


def test_container_empty():
    state = WorldState(entities={"a": Entity("a", "x", "A", {}, "caja")})
    assert [
        holds(GoalCondition("container_empty", params), state)
        for params in ({"room": "caja"}, {"room": "otra"}, {})
    ] == [False, True, True]


def test_the_audit_checks_the_container(world):  # noqa: F811
    episode = {
        "id": "episode-01", "name": "Uno", "order": 1, "start_anchor": "casa",
        "carry_over": {},
    }
    found = []
    for params in ({"room": "casa"}, {"room": "luna"}, {}):
        world.write("episodes/uno.yaml", {**episode, "goal": {"conditions": [
            {"type": "container_empty", **params}]}})
        loader = EntityLoader(str(world.path))
        report = GraphAudit(loader, loader.load_episodes()[0]).run()
        found.append(["luna" in f.message for f in report.findings if "goal" in f.location])
    assert found == [[], [True], []]


# --- closed passages --------------------------------------------------------

SPOKEN = {
    "system_message.text_spoken": "Dices {TEXT}.",
    "system_message.riddle_solved": "Acertaste.",
    "system_message.passage_one_way": "Sin vuelta.",
    "error_output.closed_on_crossing": "¡Ay!",
}


def test_closed_but_not_locked(world):  # noqa: F811
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "Puerta", open=False),
        passage("p2", "Puerta", "casa", open=False, from_anchor="sotano"),
        passage("p3", "Reja", open=False),
    ])
    assert world.play("abrir puerta", "abrir puerta", "ir puerta", "abrir puerta") == [
        "Puerta se abre.", "Puerta ya está abierta.", "Entras en sotano.",
        "Puerta ya está abierta.",
    ]
    assert world.play("ir reja") == ["Entras en sotano."]
    assert world.state.opened_passages == {"p3"}


def test_what_is_told_when_opening(world):  # noqa: F811
    vocabulary(world, messages=SPOKEN, strip_speech=True)
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "Puerta", open=False, requires_text="agua", question="¿?"),
        passage("p2", "Reja", open=False, requires_text="sal"),
        passage("p3", "Reja", "casa", open=False, requires_text="sal", from_anchor="sotano"),
    ])
    assert world.play(
        "ir puerta", "abrir puerta con vino", "abrir puerta diciendo el agua",
        "abrir reja con sal", "abrir vela con sal",
    ) == [
        "¡Ay!", "Dices VINO.|¿?", "Dices AGUA.|Acertaste.\nSin vuelta.\nPuerta se abre.",
        "Dices SAL.|Reja se abre.", "Dices SAL.|No ves «sal» por aquí.",
    ]


def test_a_name_in_reach_does_not_garble_the_password(world):  # noqa: F811
    """«con agua» is what is said, even while carrying a glass of water."""
    world.write("episode-01/cosas/vaso.yaml", thing("vaso", "ana", "Vaso de agua"))
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "Puerta", open=False, requires_text="agua"),
    ])
    assert world.play("abrir puerta con agua") == ["Puerta se abre."]


@pytest.mark.parametrize("speaking, commands", [
    ([], ["ir Puerta diciendo agua"]),
    (["abrir"], ["abrir Puerta diciendo agua", "ir Puerta"]),
    (["usar"], []),
])
def test_robots_open_doors_as_the_world_wants(world, speaking, commands):  # noqa: F811
    vocabulary(world, speaking_verbs=speaking)
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "Puerta", open=False, requires_text="agua"),
    ])
    world.write("episode-01/actions/a.yaml", [LOOK])
    runtime = GameRuntime(world.path, "episode-01")
    done = []
    while runtime.anchor() == "casa":
        found = ActionDomain(runtime).candidates()
        moves = [a.command for a in found.actions if a.spec.kind == "move"]
        if not moves:
            assert [r.reason for r in found.unrenderable] == ["no verb takes spoken text"]
            break
        done.append(moves[0])
        assert runtime.step(done[-1]).ok
    assert done == commands

    explorer = BlindExplorer(world.path, "episode-01")
    explorer.commit_hook = lambda command: committed.append(command) or True
    committed: list[str] = []
    rooms = explorer.explore()[0].visited_rooms
    assert ("sotano" in rooms) is bool(commands)
    assert [c.split()[0] for c in committed if "agua" in c] == [
        c.split()[0] for c in commands if "agua" in c
    ]


# --- what surrounds the game ------------------------------------------------


def test_progress_is_for_the_worlds_that_name_it(world):  # noqa: F811
    for place in ("casa", "sotano"):
        world.write(
            f"episode-01/sitios/{place}.yaml",
            {**thing(place, None), "type": "sitio"},
        )
    assert world.play("progreso") == ["No conozco la palabra «progreso»."]
    vocabulary(world, system_commands={"progress": ["progreso"]})
    assert world.play("progreso", "ir puerta", "progreso") == [
        "Has visitado 1 de 2 lugares.", "Entras en sotano.",
        "Has visitado 2 de 2 lugares.",
    ]
    shown = [e.payload for e in world.events if e.type == "progress_shown"]
    assert shown == [
        {"visited": 1, "total": 2, "percent": 50},
        {"visited": 2, "total": 2, "percent": 100},
    ]


def full_progress(world, places):  # noqa: F811
    path = world.path / "episodes/uno.yaml"
    episode = yaml.safe_load(path.read_text(encoding="utf-8"))
    world.write("episodes/uno.yaml", {**episode, "full_progress": places})


@pytest.mark.parametrize("whole, percents", [(8, [13, 25]), (1, [100, 200])])
def test_an_episode_says_how_many_places_are_all(world, whole, percents):  # noqa: F811
    for place in ("casa", "sotano"):
        world.write(
            f"episode-01/sitios/{place}.yaml",
            {**thing(place, None), "type": "sitio"},
        )
    vocabulary(world, system_commands={"progress": ["progreso"]})
    full_progress(world, whole)
    world.play("progreso", "ir puerta", "progreso")
    assert [
        e.payload for e in world.events if e.type == "progress_shown"
    ] == [
        {"visited": n, "total": 2, "percent": percent}
        for n, percent in enumerate(percents, start=1)
    ]


def test_the_places_that_are_all_are_one_at_least(world):  # noqa: F811
    full_progress(world, 0)
    with pytest.raises(ValueError, match=(
        r"\nfull_progress\n  Input should be greater than or equal to 1 "
    )):
        world.problems()


@pytest.mark.parametrize("hour, said", [(3, "Uno"), (6, "Uno\n\nHola."), (22, "Uno\n\nChao.")])
def test_a_greeting_for_the_hour(hour, said):
    narrator = TemplateNarrator(
        greetings={20: "Chao.", 6: "Hola."},
        clock=lambda: datetime(2000, 1, 1, hour),
    )
    event = EngineEvent.create("episode_started", 0, {"episode_name": "Uno"})
    assert narrator.handle_event(event, None) == said


def test_silence_and_special_loads():
    narrator = TemplateNarrator(templates={
        "entity_entered": "", "inventory_listed": "{items}",
        "inventory_listed.0": "{items}, y ni una más",
    })

    def say(event_type, **payload):
        return narrator.handle_event(EngineEvent.create(event_type, 0, payload), None)

    assert say("entity_entered", entity_name="Casa") is None
    assert say("inventory_listed", items="a", remaining=1) == "a"
    assert say("inventory_listed", items="a", remaining=0) == "a, y ni una más"


def test_the_world_asks_in_its_own_words(world, monkeypatch, capsys):  # noqa: F811
    world.write("world.yaml", {
        "world_id": "m", "name": "M", "protagonists": ["ana"], "prompt": "¿Y ahora?",
        "narrator": {"plugin": "template", "options": {"templates": {"entity_entered": ""}}},
    })
    asked = []

    def answer(prompt):
        asked.append(prompt)
        raise EOFError

    monkeypatch.setattr("sys.argv", [
        "fortress-engine", "run", str(world.path), "--saves", str(world.path / "s.db"),
    ])
    with patch("builtins.input", answer), pytest.raises(SystemExit) as ended:
        main()
    assert (ended.value.code, asked) == (0, ["¿Y ahora?"])
    assert capsys.readouterr().out == "Uno\n"


# --- orders with words to spare ---------------------------------------------


def test_words_to_spare_are_not_understood(world):  # noqa: F811
    unknown = "No conozco la palabra «{}»."
    assert world.play("inventario vela", "la tomar vela") == [
        unknown.format("inventario"), unknown.format("la"),
    ]


def test_loose_orders_begin_with_the_first_word_that_says_something(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", MOVES)
    vocabulary(
        world, loose_orders=True, system_commands={"inventory": ["qué llevo"]},
        messages={"error_output.empty": "¿Cómo?"},
    )
    bag, taken = world.play("qué llevo", "tomar vela")
    assert world.play(
        "qué llevo", "La  Qué  llevo vela", "qué llevos", "la tomar vela", "la la",
    ) == [bag, bag, "No conozco la palabra «que».", taken, "¿Cómo?"]


def test_a_message_without_text_says_nothing(world):  # noqa: F811
    vocabulary(world, system_commands={"progress": ["progreso"]}, messages={
        "error_output.unknown_verb": "", "system_message.progress": "",
    })
    assert world.play("saltar", "progreso") == ["", ""]


def test_a_second_preposition_is_part_of_what_is_said(world):  # noqa: F811
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "Puerta", requires_text="uno con dos", open=False),
    ])
    said = world.play("abrir puerta con uno con tres", "abrir puerta con uno con dos")
    assert [
        e.payload["text"] for e in world.events if e.type == "text_spoken"
    ] == ["uno con tres", "uno con dos"]
    assert [text.splitlines()[-1] for text in said] == [
        'Puerta sigue cerrada.', "Puerta se abre.",
    ]


@pytest.mark.parametrize("markers", [["diciendo", "con"], ["con", "diciendo"]])
def test_the_first_mark_opens_what_is_said(world, markers):  # noqa: F811
    vocabulary(world, speech_markers=markers)
    world.play("abrir puerta con hola diciendo adiós", "abrir puerta diciendo con", "abrir puerta con")
    assert [
        e.payload["text"] for e in world.events if e.type == "text_spoken"
    ] == ["hola diciendo adios", "con"]


BELOW = {"from_anchor": "sotano", "to": "casa", "open": False}


@pytest.mark.parametrize("choice, order, opened, one_way", [
    ("best", "abrir roja", {"roja", "vuelta"}, False),
    ("best", "abrir puerta", {"roja", "vuelta"}, False),
    ("first", "abrir puerta roja", {"roja", "vuelta"}, False),
    ("first", "abrir puerta", {"roja", "verde"}, False),  # the first door there
    ("first", "abrir roja", {"roja"}, False),  # it is a carpet
    ("first", "abrir la gran", {"roja"}, False),  # an alias of the carpet
    ("first", "abrir grande", {"roja"}, True),  # nothing there is called so
    ("first", "ir puerta", {"roja", "verde"}, False),
])
def test_the_other_side_is_what_fits_what_was_said(  # noqa: F811
    world, choice, order, opened, one_way
):
    vocabulary(world, name_choice=choice)
    world.write("episode-01/cosas/alfombra.yaml", thing(
        "alfombra", "sotano", "Alfombra roja", position=0, aliases=["la gran alfombra"],
    ))
    world.write("episode-01/macros/m.yaml", [
        passage("roja", "Gran puerta grande roja" if "gran" in order else "Puerta roja", open=False),
        passage("verde", "Puerta verde", position=1, **BELOW),
        passage("vuelta", "Puerta roja", position=2, **BELOW),
    ])
    world.play(order)
    assert world.state.opened_passages == opened
    (event,) = [e for e in world.events if e.type == "passage_opened"]
    assert event.payload["one_way"] is one_way


@pytest.mark.parametrize("word, opened", [("uno", {"roja"}), ("dos", {"roja", "verde"})])
def test_the_other_side_has_its_own_word(world, word, opened):  # noqa: F811
    vocabulary(world, name_choice="first")
    world.write("episode-01/macros/m.yaml", [
        passage("roja", "Puerta roja", open=False, requires_text=word),
        passage("verde", "Puerta verde", requires_text="dos", **BELOW),
    ])
    world.play(f"abrir puerta con {word}")
    assert world.state.opened_passages == opened

"""Plugins see what the protagonist perceives, and nothing else (tdd.md §4.14)."""

from dataclasses import FrozenInstanceError

import pytest

from fortress_engine.engine import session as session_module
from fortress_engine.engine.perception import (
    REMEMBERED_TEXTS,
    Percept,
    PerceptionView,
    perceive,
)
from fortress_engine.engine.state import WorldState
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    passage,
    thing,
    world,
)

ANA = Percept("ana", "ana")
CASA = Percept("casa", "casa")
PALA = Percept("pala", "pala")
VELA = Percept("vela", "vela")


@pytest.fixture
def seen(monkeypatch):
    """What each plugin call receives: ``(event type or command, view)``."""
    calls = []

    def spying(create, method, label):
        def build(*args, **kwargs):
            plugin = create(*args, **kwargs)
            real = getattr(plugin, method)

            def spy(what, view):
                if view is not None:  # its own subscription brings no view
                    calls.append((label(what), view))
                return real(what, view)

            monkeypatch.setattr(plugin, method, spy)
            return plugin

        return build

    monkeypatch.setattr(session_module, "create_parser", spying(
        session_module.create_parser, "parse", lambda text: text))
    monkeypatch.setattr(session_module, "create_narrator", spying(
        session_module.create_narrator, "handle_event", lambda event: event.type))
    return calls


def test_the_scene_and_nothing_hidden(world):  # noqa: F811
    world.write("episode-01/items/i.yaml", [
        thing("limbo", None), thing("lejos", "sotano"), thing("moneda", "pala"),
        thing("cuadro", "casa", "Cuadro", description="Un paisaje.", valor=9),
    ])
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "Puerta_de_madera", passage_description="Cerrada."),
        passage("p2", "Trampilla", revealed_by="vista"),
    ])
    world.play()
    graph = world.session.orchestrator._graph
    door = Percept("p1", "Puerta de madera", "Cerrada.")
    view = perceive(world.state, graph, ["Hola."])
    assert view.around == (VELA, Percept("cuadro", "Cuadro", "Un paisaje."))
    assert (view.protagonist_id, view.protagonist, view.place) == ("ana", ANA, CASA)
    assert (view.carried, view.passages, view.recent) == ((PALA,), (door,), ("Hola.",))
    world.state.set_flag("vista", True)
    assert perceive(world.state, graph).passages == (door, Percept("p2", "Trampilla"))
    assert perceive(world.state).passages == ()


def test_from_nowhere_only_the_bag_is_seen(world):  # noqa: F811
    world.write("episode-01/items/i.yaml", [thing("limbo", None)])
    world.play()
    world.state.get_entity("ana").spatial_anchor = None
    assert perceive(world.state, world.session.orchestrator._graph) == PerceptionView(
        "ana", protagonist=ANA, carried=(PALA,)
    )


def test_a_place_that_is_no_entity(world):  # noqa: F811
    world.play()
    world.state.get_entity("ana").spatial_anchor = "niebla"
    assert perceive(world.state).place is None


def test_nobody_perceives_nothing():
    state = WorldState(active_protagonist_id="nadie")
    assert perceive(state, recent=["x"]) == PerceptionView("nadie", recent=("x",))


def test_a_view_cannot_change_the_game(world):  # noqa: F811
    world.play()
    before = world.state.to_dict()
    view = perceive(world.state)
    with pytest.raises(FrozenInstanceError):
        view.place = None
    with pytest.raises(FrozenInstanceError):
        view.carried[0].name = "otra"
    assert world.state.to_dict() == before


def test_plugins_receive_the_view(world, seen):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [action("Luz.", target="vela")])
    assert world.play("usar vela", "ir puerta") == ["Luz.", "Entras en sotano."]
    assert {type(view) for _, view in seen} == {PerceptionView}
    views = dict(seen)
    assert views["usar vela"].recent == ("Uno", "Entras en casa.")
    assert views["ir puerta"].recent == ("Uno", "Entras en casa.", "Luz.")
    assert views["entity_entered"].place == Percept("sotano", "sotano")


def test_only_the_last_texts_are_remembered(world, seen):  # noqa: F811
    names = [f"cosa{n}" for n in range(12)]
    world.write("episode-01/items/i.yaml", [thing(name, "casa") for name in names])
    world.write("episode-01/actions/a.yaml", [
        action(f"Con {name}.", target=name) for name in names
    ])
    said = world.play(*[f"usar {name}" for name in names], "mirar")
    assert said[:12] == [f"Con {name}." for name in names]
    assert dict(seen)["mirar"].recent == tuple(said[12 - REMEMBERED_TEXTS:12])


def test_a_new_episode_is_announced_with_its_own_passages(world, seen):  # noqa: F811
    """Episodes may repeat ids: the passages must be those of the new one."""
    world.write("episode-01/actions/a.yaml", [
        action("Fin.", target="vela", operators=[{"type": "FLAG", "flag": "fin", "value": True}]),
    ])
    world.write("episodes/dos.yaml", {
        "id": "episode-02", "name": "Dos", "order": 2, "start_anchor": "casa",
        "requires": ["episode-01"], "carry_over": {},
        "goal": {"conditions": [{"type": "flag_is_set", "flag": "fin2"}]},
    })
    world.write("episode-02/sitios/s.yaml", [thing("casa", None), thing("patio", None)])
    world.write("episode-02/macros/m.yaml", [passage("q1", "Arco", to="patio")])
    world.play("usar vela")
    entered = [view.passages for what, view in seen if what == "entity_entered"]
    assert entered == [
        (Percept("p1", "Puerta de madera"),), (Percept("q1", "Arco"),),
    ]
    world.session.orchestrator.execute_turn("deshacer")
    assert seen[-1][1].passages == (Percept("p1", "Puerta de madera"),)


def test_a_thing_goes_before_a_namesake_protagonist(world):  # noqa: F811
    world.write("episode-01/items/i.yaml", [thing("retrato", "casa", "ana")])
    world.write("episode-01/actions/a.yaml", [action("Pintura.", target="retrato")])
    assert world.play("usar ana") == ["Pintura."]

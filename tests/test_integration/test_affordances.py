"""Rule E7 (tdd.md §4.2): what the active protagonist can do right now."""

from fortress_engine.engine.graph import Affordance
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    passage,
    thing,
    world,
)


def offers(world):  # noqa: F811
    return world.session.orchestrator._graph.available_actions(world.state)


def test_each_command_appears_once_with_the_action_that_answers(world):  # noqa: F811
    world.write("episode-01/items/i.yaml", [
        thing("caja", "casa"), thing("lima", "ana"), thing("lejos", "sotano"),
    ])
    world.write("episode-01/macros/m.yaml", [
        passage("p", "Puerta"), passage("oculta", "Trampilla", revealed_by="f"),
    ])
    world.write("episode-01/actions/a.yaml", [
        action("Caja.", target="caja"),
        action("Algo.", target="*", priority=0),
        action("Lima.", target="caja", instrument_any=True, instrument="lima"),
        action("Con lo que lleves.", target="caja", instrument_any=True, priority=0),
        action("A.", verb="dejar", target="caja", context="*"),
        action("Nadie.", verb="mirar", target="@none"),
        action("Pasaje.", verb="mirar", target="@passage"),
        action("Todo.", verb="tomar", target="@all"),
        action("Yo.", verb="tomar", target="player"),
        action("Aún no.", verb="abrir", flag="f"),
    ])
    world.play()
    for other in ("pala", "vela"):
        world.state.get_entity(other).spatial_anchor = "sotano"
    before = world.state.to_dict()
    assert set(offers(world)) == {
        Affordance("Caja.", "usar", "caja"),
        Affordance("Algo.", "usar", "lima"),
        Affordance("Lima.", "usar", "caja", instrument="lima"),
        Affordance("A.", "dejar", "caja", "caja"),
        Affordance("A.", "dejar", "caja", "lima"),
        Affordance("Nadie.", "mirar"),
        Affordance("Pasaje.", "mirar", "Puerta"),
        Affordance("Todo.", "tomar", "@all"),
        Affordance("Yo.", "tomar", "ana"),
    }
    assert len(offers(world)) == len(set(offers(world)))
    assert world.state.to_dict() == before
    world.state.set_flag("f", True)
    assert Affordance("Aún no.", "abrir") in offers(world)
    assert Affordance("Pasaje.", "mirar", "Trampilla") in offers(world)


def test_nobody_can_do_anything_from_nowhere(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [
        action("Sí."), action("Sola.", verb="@tick") | {"clique": {"verb": "@tick"}},
    ])
    world.play()
    assert offers(world) == [Affordance("Sí.", "usar")]
    world.state.get_entity("ana").spatial_anchor = None
    assert offers(world) == []
    world.state.active_protagonist_id = "nadie"
    assert offers(world) == []


def test_an_action_belongs_to_its_subject(world):  # noqa: F811
    """Ana cannot act through Bea, not even with what Bea has at hand."""
    world.write("world.yaml", {"world_id": "m", "name": "M", "protagonists": ["ana", "bea"]})
    world.write("shared/bea.yaml", thing("bea", "sotano"))
    world.write("episode-01/items/i.yaml", [thing("palanca", "sotano")])
    world.write("episode-01/actions/a.yaml", [
        action("Bea tira.", subject="bea", target="palanca"),
    ])
    assert world.play("usar palanca", "cambiar a bea", "usar palanca") == [
        "No ves «palanca» por aquí.", "Ahora controlas a bea.", "Bea tira.",
    ]


def test_a_general_action_that_goes_first_is_the_one_named(world):  # noqa: F811
    world.write("episode-01/actions/a.yaml", [
        action("Siempre esto.", priority=5, target="pala"),
        action("Nunca se llega.", target="pala", instrument="vela"),
    ])
    assert world.play("usar pala con vela") == ["Siempre esto."]
    assert offers(world) == [
        Affordance("Siempre esto.", "usar", "pala"),
        Affordance("Siempre esto.", "usar", "pala", instrument="vela"),
    ]

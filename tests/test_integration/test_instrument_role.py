"""The instrument is a role like the others (tdd.md §1.3, A4): a workshop."""

import pytest

from fortress_engine.autoplay.domain import ActionDomain
from fortress_engine.autoplay.runtime import GameRuntime
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    thing,
    world,
)

BLUNT = {"type": "entity_has_component", "entity": "@instrument",
         "component": "romo", "value": True}
HELD = {"type": "entity_in_room", "entity": "@instrument", "room": "player"}


@pytest.fixture
def workshop(world):  # noqa: F811
    world.write("episode-01/cosas/sierra.yaml", thing("sierra", "ana"))
    world.write("episode-01/cosas/lima.yaml", thing("lima", "ana", romo=True))
    world.write("episode-01/cosas/mazo.yaml", thing("mazo", "casa"))
    return world


def test_a_rule_asks_about_what_is_used(workshop):
    workshop.write("episode-01/actions/a.yaml", [
        {**action("Está romo.", target="*", instrument="*", priority=3),
         "when": [BLUNT]},
        {**action("Cortado.", target="*", instrument="*", priority=2),
         "when": [HELD]},
        action("No lo tienes en la mano.", target="*", instrument="*"),
    ])
    assert workshop.problems() == []
    assert workshop.play(
        "usar vela con lima", "usar vela con sierra", "usar vela con mazo",
    ) == ["Está romo.", "Cortado.", "No lo tienes en la mano."]


def test_nothing_is_used_so_nothing_holds(workshop):
    workshop.write("episode-01/actions/a.yaml", [
        {**action("Imposible.", target="*", priority=2), "when": [HELD]},
        action("Sin herramienta.", target="*"),
    ])
    assert workshop.play("usar vela") == ["Sin herramienta."]


@pytest.mark.parametrize("clique", [
    {"instrument": "*"}, {"instrument_any": True}, {"instrument": "sierra"},
])
def test_an_operator_acts_on_what_is_used(workshop, clique):
    workshop.write("episode-01/actions/a.yaml", [
        action("Se parte.", target="vela", operators=[
            {"type": "TRANSFER", "entity": "@instrument", "to_container": "casa"},
            {"type": "TRANSFORM", "entity": "@instrument", "component": "romo",
             "new_value": True}], **clique),
    ])
    assert workshop.problems() == []
    assert workshop.play("usar vela con sierra") == ["Se parte."]
    assert workshop.where("sierra") == "casa"
    assert workshop.state.get_entity("sierra").components["romo"] is True


@pytest.mark.parametrize("rule", [
    {"target": "vela"},
    {"target": "vela", "instrument": "@absent"},
    {"verb": "@tick"},
])
def test_an_operator_needs_something_used_for_sure(workshop, rule):
    workshop.write("episode-01/actions/a.yaml", [
        action("x", operators=[
            {"type": "TRANSFER", "entity": "@instrument", "to_container": "casa"},
        ], **rule)])
    assert workshop.problems() == [
        "Episode 'episode-01': action 'x': TRANSFER entity '@instrument' "
        "names nobody for sure"]


def test_a_rule_without_a_command_cannot_ask(workshop):
    workshop.write("episode-01/actions/a.yaml", [
        {**action("x", verb="@tick"), "when": [HELD]}])
    assert workshop.problems() == [
        "Episode 'episode-01': action 'x' condition 'entity_in_room' entity "
        "'@instrument' does not exist"]


def test_the_solver_understands_every_role(workshop):
    asked = {"type": "entity_in_room", "entity": "@context", "room": "player"}
    workshop.write("episode-01/actions/a.yaml", [
        {**action("Hecho.", target="vela", context="*", instrument="*",
                  operators=[{"type": "TRANSFER", "entity": "@instrument",
                              "to_container": "casa"}]),
         "when": [HELD, asked]}])
    domain = ActionDomain(GameRuntime(workshop.path, "episode-01"))
    (found,) = [
        a for a in domain.actions
        if (a.spec.context, a.spec.instrument) == ("lima", "sierra")
    ]
    assert found.add == {("loc", "sierra", "casa")}
    assert found.pre == {
        ("here", "vela"), ("here", "lima"), ("here", "sierra"),
        ("loc", "lima", "ana"), ("loc", "sierra", "ana"),
    }

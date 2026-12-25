"""Numbers a command says: ``@number`` (tdd.md §4.2 and §4.3).

A house with a safe: any number may be dialled, and only one opens it.
"""

import pytest

from fortress_engine.autoplay.solver import Solver
from fortress_engine.engine.graph import Clique, HyperEdge, rule_order
from fortress_engine.engine.operators import operator_from_dict
from fortress_engine.entities.loader import EntityLoader
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    action,
    thing,
    world,
)

WORDS = {**VOCABULARY, "verbs": {v: [v] for v in ("girar", "pulsar", "abrir")}}
DIALLED = {"type": "FLAG", "flag": "rueda", "value": "@number"}


def turning(operator=DIALLED):
    return action("La rueda marca {flag:rueda}.", verb="girar", target="caja",
                  context="@number", operators=[operator])


def safe(world, *actions):  # noqa: F811
    world.write("shared/vocabulary.yaml", WORDS)
    world.write("episode-01/cosas/caja.yaml", thing("caja", "casa"))
    world.write("episode-01/actions/a.yaml", list(actions))
    return world


def test_the_number_said_is_kept(world):  # noqa: F811
    safe(world, turning(), {
        **action("Se abre.", verb="abrir", target="caja"),
        "when": [{"type": "flag_compare", "flag": "rueda", "op": "eq",
                  "value": 776}],
    }, action("Cerrada.", verb="abrir", target="caja", priority=-1))
    assert world.play(
        "girar caja a 12", "abrir caja", "girar caja a 0776", "abrir caja"
    ) == ["La rueda marca 12.", "Cerrada.", "La rueda marca 776.", "Se abre."]


def test_only_numbers_are_numbers(world):  # noqa: F811
    safe(world, turning(), action("Eso no es un número.", verb="girar",
                                  target="caja", context="@absent"),
         action("¿A cuánto?", verb="girar", target="caja"))
    assert world.play("girar caja a rojo", "girar caja a -1", "girar caja") == [
        "Eso no es un número.", "Eso no es un número.", "¿A cuánto?"]


def test_a_thing_called_like_a_number_is_a_thing(world):  # noqa: F811
    safe(world, turning(), action("Es una ficha.", verb="girar", target="caja",
                                  context="*"))
    world.write("episode-01/cosas/ficha.yaml", thing("siete", "casa", aliases=["7"]))
    assert world.play("girar caja a 7", "girar caja a 8") == [
        "Es una ficha.", "La rueda marca 8."]


def test_within_its_limits(world):  # noqa: F811
    safe(world, {
        **turning({**DIALLED, "min": 1, "max": 8}), "refusal": "No existe."})
    assert world.play(*(f"girar caja a {n}" for n in (0, 1, 8, 9))) == [
        "No existe.", "La rueda marca 1.", "La rueda marca 8.", "No existe."]


def test_as_the_target_and_as_the_instrument(world):  # noqa: F811
    safe(world, action("Pulsas el {flag:rueda}.", verb="pulsar", target="@number",
                       operators=[DIALLED]),
         action("Con {flag:rueda}.", verb="abrir", target="caja",
                instrument="@number", operators=[DIALLED]))
    assert world.play("pulsar 5", "abrir caja con 9") == [
        "Pulsas el 5.", "Con 9."]
    assert world.play("pulsar caja", "abrir caja con vela") == [
        "No puedes hacer eso con caja.", "vela no sirve para eso."]


def test_a_number_goes_before_what_is_not_there():
    def order(context):
        return rule_order(HyperEdge("x", "x", 0, Clique(verb="girar", context=context)))

    assert order("@number") > order("@absent") > order("*") > order(None)


@pytest.mark.parametrize("fields, message", [
    ({"value": "@number", "max": "8"}, "FLAG 'max' must be a whole number"),
    ({"value": "@number", "min": True}, "FLAG 'min' must be a whole number"),
])
def test_limits_written_wrong(fields, message):
    with pytest.raises(ValueError) as error:
        operator_from_dict({"type": "FLAG", "flag": "f", **fields})
    assert str(error.value) == message


def test_the_world_is_checked(world):  # noqa: F811
    safe(world, action("Mal.", verb="girar", target="caja", operators=[DIALLED]),
         action("Peor.", verb="@tick", operators=[DIALLED]),
         action("Sola.", verb="@tick", target="@number"),
         action("Fija.", verb="abrir", operators=[
             {"type": "FLAG", "flag": "f", "value": 3, "min": 1}]))
    assert world.problems() == [
        "Episode 'episode-01': action 'Mal.': FLAG 'rueda' keeps the '@number' said, "
        "but the clique asks for none",
        "Episode 'episode-01': action 'Peor.': FLAG 'rueda' keeps the '@number' said, "
        "but the clique asks for none",
        "Episode 'episode-01': action 'Sola.' is a @tick rule: it cannot have 'target'",
        "Episode 'episode-01': action 'Fija.': 'min' and 'max' only limit the '@number' said",
    ]


def test_undoing_and_replaying_do_not_need_the_words(world):  # noqa: F811
    safe(world, turning())
    world.play("girar caja a 5", "girar caja a 6")
    kept = [e.payload["new_value"] for e in world.events if e.type == "flag_set"]
    assert kept == [5, 6]
    assert world.session.orchestrator.undo() is True
    assert world.state.get_flag("rueda") == 5


def test_no_robot_makes_a_number_up(world):  # noqa: F811
    safe(world, turning())
    world.play()
    hero = world.state.get_entity("ana")
    graph = world.session.orchestrator._graph
    assert list(graph._bindings(Clique(verb="girar", target="caja",
                                       context="@number"), hero, world.state)) == []
    world.write("episodes/uno.yaml", {
        "id": "episode-01", "name": "Uno", "order": 1, "start_anchor": "casa",
        "goal": {"conditions": [
            {"type": "flag_compare", "flag": "rueda", "op": "eq", "value": 3}]},
        "carry_over": {},
    })
    loader = EntityLoader(str(world.path))
    verdict = Solver(loader, loader.load_episodes()[0]).solve(max_turns=50)
    assert verdict.walkthrough == []

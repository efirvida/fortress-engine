"""The text of a goal takes the marks of any other text (tdd.md §4.5)."""

from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    action,
    world,
)


def test_the_goal_tells_what_the_flags_say(world):  # noqa: F811
    world.write("episodes/uno.yaml", {
        "id": "episode-01", "name": "Uno", "order": 1, "start_anchor": "casa",
        "carry_over": {},
        "goal": {
            "conditions": [{"type": "flag_is_set", "flag": "fin"}],
            "output": "Has acabado en {name} con {flag:puntos} puntos.",
            "side_effects": [{"type": "FLAG", "flag": "puntos", "value": 8}]}})
    world.write("episode-01/actions/a.yaml", [
        action("Toca.", verb="mirar", target="@none", operators=[
            {"type": "FLAG", "flag": "puntos", "value": 7},
            {"type": "FLAG", "flag": "fin", "value": True}])])
    said = world.play("mirar")
    assert said == ["Toca.|Has acabado en casa con 8 puntos.|Has completado la aventura."]

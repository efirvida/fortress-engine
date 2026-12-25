"""Action libraries: what a world imports, and how it overrides it."""

import shutil
from pathlib import Path

import pytest
import yaml

from fortress_engine.entities.loader import EntityLoader
from tests.test_integration.test_roles_and_passages import (  # noqa: F401
    VOCABULARY,
    World,
    action,
    passage,
    thing,
    world,
)

FARO = Path(__file__).parents[2] / "worlds" / "el_faro"


def importing(world: World, *names: str) -> World:  # noqa: F811
    world.write("world.yaml", {
        "world_id": "m", "name": "M", "protagonists": ["ana"], "imports": list(names),
    })
    return world


@pytest.fixture
def std(world):  # noqa: F811
    verbs = {**VOCABULARY["verbs"], "examinar": ["examinar"]}
    world.write("shared/vocabulary.yaml", {**VOCABULARY, "verbs": verbs})
    world.write("episode-01/sitios/casa.yaml", thing("casa", None, description="Un hogar."))
    world.write("episode-01/cosas/vela.yaml", thing("vela", "casa", description="De cera."))
    world.write("episode-01/macros/m.yaml", [
        passage("p1", "Puerta", passage_description="De roble."),
    ])
    return importing(world, "std/es")


def test_the_spanish_basics(std):
    assert std.play(
        "mirar", "mirar vela", "mirar puerta",
        "examinar", "examinar vela", "examinar puerta",
        "tomar", "tomar todo", "tomar vela",
        "dejar", "dejar vela", "dejar todo",
    ) == [
        "Un hogar.\nVes: vela, Puerta.", "De cera.", "De roble.",
        "¿Qué quieres examinar?", "De cera.", "De roble.",
        "¿Qué quieres tomar?", "Mejor toma las cosas de una en una.", "Tomas: vela.",
        "¿Qué quieres dejar?", "Dejas: vela.", "Dejas todo lo que llevas.",
    ]
    assert (std.where("vela"), std.where("pala")) == ("casa", "casa")


def test_the_world_goes_first(std):
    std.write("episode-01/actions/a.yaml", [
        action("Pesa demasiado poco.", priority=0, verb="tomar", target="*"),
        {**action("Te asomas.", priority=-1, verb="mirar", target="@none"),
         "hyper_edge_id": "std_mirar"},
    ])
    assert std.play("tomar vela", "mirar", "mirar vela") == [
        "Pesa demasiado poco.", "Te asomas.", "De cera.",
    ]


def test_a_folder_of_ones_own_and_the_first_import_wins(world):  # noqa: F811
    for name, text in (("a", "Una."), ("b", "Otra.")):
        world.write(f"../{name}/x.yaml", {**action(text), "hyper_edge_id": "x"})
    assert importing(world, "../b", "../a").play("usar") == ["Otra."]


@pytest.mark.parametrize("name", ["std/klingon", "../nada"])
def test_a_missing_import_is_reported(world, name):  # noqa: F811
    assert importing(world, name).problems() == [
        f"world.yaml imports '{name}', which does not exist"
    ]


def test_what_is_imported_is_validated(world):  # noqa: F811
    world.write("../lib/x.yaml", action("Usas.", target="cohete"))
    assert importing(world, "../lib").problems() == [
        "Episode 'episode-01': action 'Usas.' target 'cohete' does not exist"
    ]


def test_changing_a_library_changes_the_world(world):  # noqa: F811
    world.write("../lib/x.yaml", action("Usas."))
    loader = EntityLoader(str(importing(world, "../lib").path))
    before = loader.fingerprint()
    assert loader.fingerprint() == before
    world.write("../lib/x.yaml", action("Usas mejor."))
    assert loader.fingerprint() != before


def test_what_an_interface_keeps_there_is_not_the_world(world):  # noqa: F811
    loader = EntityLoader(str(world.path))
    before = loader.fingerprint()
    world.write("tui/skin.yaml", {"colors": {}})
    world.write("tests/a.yaml", {})
    assert loader.fingerprint() == before
    known = {before}
    for name in ("episode-01/rooms/new.yaml", "shared/new.yaml", "episodes/new.yaml"):
        world.write(name, [] if "episodes" not in name else {
            "id": "episode-07", "name": "Otro", "order": 7, "start_anchor": "casa",
            "goal": {"conditions": []}, "carry_over": {}})
        known.add(loader.fingerprint())
    assert len(known) == 4


def test_a_world_that_imports_std_can_be_copied_anywhere(tmp_path):
    copied = Path(shutil.copytree(FARO, tmp_path / "far" / "away"))
    assert yaml.safe_load((copied / "world.yaml").read_text())["imports"] == ["std/es"]
    assert EntityLoader(str(copied)).validate_world() == []

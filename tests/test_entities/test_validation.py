"""World validation: one exact message per way a world can be broken."""

import shutil
from pathlib import Path

import pytest
import yaml

from fortress_engine.entities.loader import EntityLoader

_FARO = Path(__file__).resolve().parents[2] / "worlds" / "el_faro"


@pytest.fixture
def world(tmp_path: Path) -> Path:
    return Path(shutil.copytree(_FARO, tmp_path / "w"))


def _edit(path: Path, change) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def _problems(world: Path) -> list[str]:
    return EntityLoader(str(world)).validate_world()


def test_valid_world_has_no_problems(world):
    assert _problems(world) == []


def _action(index, change):
    return "noche/actions/acciones.yaml", lambda d: change(d[index])


def _goal(*conditions):
    return "episodes/noche.yaml", lambda d: d["goal"].update(
        conditions=list(conditions)
    )


@pytest.mark.parametrize(
    "edit, expected",
    [
        (
            ("world.yaml", lambda d: d.update(protagonists=[])),
            "world.yaml declares no protagonists",
        ),
        (
            ("world.yaml", lambda d: d.update(protagonists=["nadia", "eva"])),
            "Protagonist 'eva' is not defined in shared/",
        ),
        (
            (
                "shared/protagonistas.yaml",
                lambda d: d[0].update(spatial_anchor="luna"),
            ),
            "Shared entity 'nadia' has dangling spatial_anchor 'luna'",
        ),
        (
            ("episodes/noche.yaml", lambda d: d.update(requires=["dia"])),
            "Episode 'noche' requires unknown episode 'dia'",
        ),
        (
            ("episodes/noche.yaml", lambda d: d.update(start_anchor="luna")),
            "Episode 'noche': start_anchor 'luna' does not exist",
        ),
        (
            (
                "noche/cosas/cosas.yaml",
                lambda d: d.append({**d[0], "spatial_anchor": "playa"}),
            ),
            "Episode 'noche': entity 'cuaderno' is defined 2 times",
        ),
        (
            ("noche/cosas/cosas.yaml", lambda d: d[0].update(spatial_anchor="luna")),
            "Episode 'noche': entity 'cuaderno' has dangling spatial_anchor 'luna'",
        ),
        (
            ("noche/macros/pasos.yaml", lambda d: d[3].update(requires_item="bote")),
            "Episode 'noche': passage 'playa_mar' requires_item 'bote' "
            "does not exist",
        ),
        (
            _action(0, lambda a: a["clique"].update(context="eva")),
            "Episode 'noche': action 'dar_cable' context 'eva' does not exist",
        ),
        (
            _action(4, lambda a: a.update(operators=[{"type": "EXPLODE"}])),
            "Episode 'noche': action 'encender': "
            "Unknown operator type: 'EXPLODE'",
        ),
        (
            _action(0, lambda a: a["operators"][0].update(to_container="eva")),
            "Episode 'noche': action 'dar_cable': TRANSFER to_container 'eva' "
            "does not exist",
        ),
        (
            _action(3, lambda a: a["operators"][0]["input_entities"].append("oro")),
            "Episode 'noche': action 'conectar': COMBINE input_entities 'oro' "
            "does not exist",
        ),
        (
            (
                "episodes/noche.yaml",
                lambda d: d["goal"].update(
                    side_effects=[{"type": "TELEPORT", "to_anchor": "luna"}]
                ),
            ),
            "Episode 'noche': goal side effect: TELEPORT to_anchor 'luna' "
            "does not exist",
        ),
        (
            _goal({"type": "entity_eaten", "entity": "lente"}),
            "Episode 'noche': goal has unknown condition type 'entity_eaten'",
        ),
        (
            _goal({"or": [{"type": "entity_in_room", "entity": "lente"}]}),
            "Episode 'noche': goal condition 'entity_in_room' lacks 'room'",
        ),
        (
            _goal({"type": "entity_dead", "entity": "oro"}),
            "Episode 'noche': goal condition 'entity_dead' entity 'oro' "
            "does not exist",
        ),
    ],
)
def test_each_defect_is_reported_exactly_once(world, edit, expected):
    file, change = edit
    _edit(world / file, change)
    assert _problems(world) == [expected]


def test_world_without_episodes(world):
    shutil.rmtree(world / "episodes")
    problems = _problems(world)
    assert "The world has no episodes" in problems


def test_duplicate_episode_id(world):
    shutil.copy(world / "episodes" / "noche.yaml", world / "episodes" / "z.yaml")
    assert _problems(world) == ["Duplicate episode id 'noche'"]


@pytest.mark.parametrize(
    "inventory, expected",
    [
        (["llave"], []),
        (["*"], []),
        (
            [],
            ["Episode 'dia': passage 'a_b' requires_item 'llave' does not exist"],
        ),
    ],
)
def test_references_reach_only_what_is_carried_over(world, inventory, expected):
    """An id of a previous episode is valid only if it can be carried in."""
    _edit(
        world / "episodes" / "noche.yaml",
        lambda d: d["carry_over"].update(inventory=inventory),
    )
    _write = lambda p, d: (  # noqa: E731
        p.parent.mkdir(parents=True, exist_ok=True),
        p.write_text(yaml.safe_dump(d)),
    )
    _write(
        world / "episodes" / "dia.yaml",
        {
            "id": "dia",
            "name": "Dia",
            "order": 2,
            "requires": ["noche"],
            "start_anchor": "a",
            "goal": {"conditions": []},
            "carry_over": {},
        },
    )
    _write(
        world / "dia" / "lugares" / "l.yaml",
        [{"entity_id": i, "type": "lugar", "name": i} for i in ("a", "b")],
    )
    _write(
        world / "dia" / "macros" / "m.yaml",
        {
            "macro_edge_id": "a_b",
            "from_anchor": "a",
            "to_anchor": "b",
            "direction": "unidirectional",
            "passage_name": "p",
            "requires_item": "llave",
        },
    )
    assert _problems(world) == expected

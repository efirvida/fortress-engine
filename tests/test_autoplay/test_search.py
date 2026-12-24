"""The search plays any world: the bundled ones and tiny extreme cases."""

from pathlib import Path

import pytest

from fortress_engine.autoplay import GraphAudit
from fortress_engine.autoplay.runtime import GameRuntime
from fortress_engine.autoplay.search import search
from fortress_engine.autoplay.solver import Solver
from fortress_engine.entities.loader import EntityLoader

from .test_domain import _he, build_forge, _forge_with

WORLDS = Path(__file__).resolve().parents[2] / "worlds"


@pytest.mark.parametrize("world,episode,needed", [
    # Two protagonists who must help each other.
    ("el_faro", "noche", {"cambiar a Bruno", "encender lente"}),
    # Darkness, a lamp that burns out, a chest and a counter.
    ("la_mina", "mina", {"abrir Cofre con Llave", "atar Cuerda a Gancho"}),
])
def test_bundled_worlds_are_solved(world: str, episode: str, needed: set[str]):
    loader = EntityLoader(str(WORLDS / world))
    [played] = loader.load_episodes()
    verdict = Solver(loader, played).solve()
    assert verdict.completable is True
    assert needed <= set(verdict.walkthrough)
    game = GameRuntime(WORLDS / world, episode)
    assert [game.step(c).goal_reached for c in verdict.walkthrough][-1] is True


def _goal(flag: str) -> str:
    return f"    - {{type: flag_is_set, flag: {flag}}}"


def test_waiting_is_an_option_when_time_matters(tmp_path: Path):
    world = build_forge(tmp_path, goal="    - {type: flag_compare, flag: t, op: gte, value: 3}")
    (world / "episode-01" / "actions" / "actions.yaml").write_text(
        """[{hyper_edge_id: clock, name: clock, clique: {verb: "@tick"},
             operators: [{type: FLAG, flag: t, add: 1}]}]"""
    )
    (world / "episode-01" / "macros" / "macros.yaml").write_text("[]")
    found = search(GameRuntime(world, "episode-01"), 50)
    assert found.walkthrough == ["esperar"] * 3
    assert found.turns == 3


def test_nothing_left_to_try_is_a_proof(tmp_path: Path):
    rt = _forge_with(tmp_path, _he("e", "look", None, [{"type": "FLAG", "flag": "x", "value": True}]))
    found = search(rt, 1000)
    assert found.walkthrough is None
    assert found.exhausted is True
    assert found.visited == {"hall", "vault"}
    assert found.found == {"hammer": "hall"}
    assert found.blocked == {"hall": set(), "vault": set()}
    assert found.turns < 1000


def test_what_cannot_be_typed_leaves_the_search_open(tmp_path: Path):
    rt = _forge_with(tmp_path, _he("e", "pick", "twin_b", [{"type": "FLAG", "flag": "x", "value": True}]))
    found = search(rt, 1000)
    assert (found.walkthrough, found.exhausted) == (None, False)


def test_a_protagonist_that_is_nowhere(tmp_path: Path):
    rt = GameRuntime(build_forge(tmp_path), "episode-01")
    rt.state.get_entity("avatar").spatial_anchor = None
    found = search(rt, 10)
    assert (found.turns, found.visited, found.blocked) == (0, set(), {})


def test_rooms_are_found_whatever_their_directory_is_called():
    loader = EntityLoader(str(WORLDS / "el_faro"))
    [episode] = loader.load_episodes()
    report = GraphAudit(loader, episode).run()
    assert report.declared_rooms == {
        "playa", "vestibulo", "sala_de_maquinas", "linterna", "mar",
    }
    assert report.unreachable_rooms == set()
    assert [f for f in report.findings if f.severity == "ERROR"] == []

"""An episode kept as read: used again while the world and the engine are the same."""

import pickle
from importlib import metadata
from pathlib import Path

import pytest

from fortress_engine.engine.session import build_session
from fortress_engine.entities import loader as loading
from fortress_engine.entities.loader import EntityLoader

from tests.test_entities.test_loader import _minimal_world

MINE = Path(__file__).resolve().parents[2] / "worlds" / "la_mina"


def _read(world, cache):
    loader = EntityLoader(str(world), cache)
    (episode,) = [e for e in loader.load_episodes() if e.id == "episode-01"]
    return loader.load_episode_data("episode-01", episode)


def _kept(cache):
    return sorted(path.name for path in cache.iterdir())


def test_without_a_cache_nothing_is_written(tmp_path):
    world = _minimal_world(tmp_path)
    before = sorted(tmp_path.rglob("*"))
    _read(world, None)
    assert sorted(tmp_path.rglob("*")) == before


def test_an_episode_is_kept_and_read_back_the_same(tmp_path, monkeypatch):
    world, cache = _minimal_world(tmp_path), tmp_path / "kept" / "here"
    first = _read(world, cache)
    (name,) = _kept(cache)
    assert name.startswith("test_world.episode-01.") and name.endswith(".episode")

    def no_reading(*_):
        raise AssertionError("the files of the episode were read again")

    for part in ("load_entities", "load_macro_edges", "load_hyper_edges"):
        monkeypatch.setattr(EntityLoader, part, no_reading)
    again = _read(world, cache)
    assert again == first
    assert again["entities"][0] is not first["entities"][0]


def test_a_changed_world_is_read_again_and_the_old_one_dropped(tmp_path):
    world, cache = _minimal_world(tmp_path), tmp_path / "kept"
    first = _read(world, cache)
    (old,) = _kept(cache)
    room = world / "episode-01" / "rooms" / "room_01.yaml"
    room.write_text(room.read_text().replace("A Dark Cell", "A Cellar"))
    second = _read(world, cache)
    (new,) = _kept(cache)
    assert new != old
    assert [e.name for e in second["entities"]] != [e.name for e in first["entities"]]


def test_another_engine_does_not_trust_what_this_one_kept(tmp_path, monkeypatch):
    world, cache = _minimal_world(tmp_path), tmp_path / "kept"
    _read(world, cache)
    (old,) = _kept(cache)
    monkeypatch.setattr(loading, "_engine_reads", lambda: "another")
    _read(world, cache)
    assert _kept(cache) != [old]


@pytest.mark.parametrize(
    "spoiled",
    [b"", b"not a pickle", pickle.dumps(["a", "list"]), pickle.dumps({"entities": []})],
)
def test_a_spoiled_cache_is_read_over(tmp_path, spoiled):
    world, cache = _minimal_world(tmp_path), tmp_path / "kept"
    first = _read(world, cache)
    (name,) = _kept(cache)
    (cache / name).write_bytes(spoiled)
    assert _read(world, cache) == first
    assert pickle.loads((cache / name).read_bytes()) == first


def test_a_cache_that_cannot_be_written_is_no_error(tmp_path):
    world = _minimal_world(tmp_path)
    in_the_way = tmp_path / "a_file"
    in_the_way.write_text("")
    assert _read(world, in_the_way / "kept") == _read(world, None)


def test_the_engine_is_told_apart_by_its_code_and_version(monkeypatch):
    loading._engine_reads.cache_clear()
    here = loading._engine_reads()
    assert len(here) == 64 and loading._engine_reads() == here

    def unknown(_name):
        raise metadata.PackageNotFoundError

    loading._engine_reads.cache_clear()
    monkeypatch.setattr(metadata, "version", unknown)
    not_installed = loading._engine_reads()
    assert not_installed != here

    # Packed where sources are not files, their names are all there is.
    def unreadable(_path):
        raise OSError

    loading._engine_reads.cache_clear()
    monkeypatch.setattr(Path, "read_bytes", unreadable)
    assert loading._engine_reads() not in (here, not_installed)
    loading._engine_reads.cache_clear()


def test_a_session_plays_the_same_from_the_cache(tmp_path):
    def play(**options):
        said = []
        session = build_session(MINE, output=said.append, seed=7, **options)
        for command in ("mirar", "inventario", "norte", "mirar"):
            session.orchestrator.execute_turn(command)
        return said

    plain = play()
    assert play(cache=tmp_path) == plain  # written
    assert len(_kept(tmp_path)) == 1
    assert play(cache=tmp_path) == plain  # read back

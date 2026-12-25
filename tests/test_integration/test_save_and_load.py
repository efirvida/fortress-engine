"""Saving and loading real games, through the engine a player uses."""

import copy
import json
import re
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

import pytest
import yaml

from fortress_engine.engine.session import build_session
from fortress_engine.persistence import (
    CorruptEventError,
    RepositoryError,
    SQLiteWorldStateRepository,
)

WORLDS = Path(__file__).resolve().parents[2] / "worlds"
FARO = WORLDS / "el_faro"


class Game:
    def __init__(self, world: Path, db: Path, episode_id: str | None = None):
        self.texts: list[str] = []
        self.session = build_session(
            world, episode_id, output=self.texts.append,
            repository=SQLiteWorldStateRepository(db),
        )
        self.state = self.session.state
        self.events: list = []
        self.session.event_bus.subscribe("*", self.events.append)

    def say(self, *commands: str) -> str:
        for command in commands:
            self.texts.clear()
            self.session.orchestrator.execute_turn(command)
        return "\n".join(self.texts)

    @property
    def saves(self):
        return self.session.orchestrator._save_system

    def error(self) -> dict:
        return [e.payload for e in self.events if e.type == "error_output"][-1]


def commands(world: Path, name: str) -> list[str]:
    text = (world / name).read_text(encoding="utf-8")
    return [ln for ln in text.splitlines() if ln and not ln.startswith("#")]


@pytest.fixture
def db(tmp_path):
    return tmp_path / "games.db"


def assert_replay_matches(game: Game) -> None:
    """The log alone rebuilds the state; only idle turns leave no trace."""
    replayed, _ = game.saves.replay(game.saves._unsaved)
    replayed.turn_number = game.state.turn_number
    assert replayed.to_dict() == game.state.to_dict()


def test_the_log_rebuilds_a_world_with_two_protagonists(db):
    game = Game(FARO, db)
    for command in commands(FARO, "walkthrough.txt"):
        game.say(command)
        assert_replay_matches(game)
    assert "protagonist_switched" in {e.type for e in game.events}


def test_every_point_of_a_game_can_be_continued_in_a_new_session(db):
    """Save anywhere, close, load and still win."""
    script = commands(FARO, "walkthrough.txt")
    for cut in range(len(script)):
        first = Game(FARO, db)
        first.say(*script[:cut], "guardar")
        later = Game(FARO, db)
        later.say("cargar")
        assert later.state.to_dict() == first.state.to_dict(), cut
        later.say(*script[cut:])
        assert "game_completed" in {e.type for e in later.events}, cut


@pytest.fixture
def two_parts(tmp_path) -> Path:
    """The lighthouse, and after it a second part with a map and a goal of its own."""
    path = tmp_path / "two_parts"
    shutil.copytree(FARO, path)
    (path / "episodes" / "dia.yaml").write_text(yaml.safe_dump({
        "id": "dia", "name": "El día", "order": 2, "description": "Amanece.",
        "requires": ["noche"], "start_anchor": "prado",
        "goal": {"output": "Has llegado.", "side_effects": [], "conditions": [
            {"type": "entity_in_room", "params": {"entity": "nadia", "room": "cerro"}}]},
        "carry_over": {"inventory": [], "flags": []},
    }), encoding="utf-8")
    for folder, data in {
        "rooms": [{"entity_id": i, "type": "room", "name": n} for i, n in (
            ("prado", "el prado"), ("cerro", "el cerro"))],
        "macros": [{"macro_edge_id": "loma", "passage_name": "loma", "from_anchor": "prado",
                    "to_anchor": "cerro", "direction": "bidirectional"}],
    }.items():
        (path / "dia" / folder).mkdir(parents=True)
        (path / "dia" / folder / "all.yaml").write_text(
            yaml.safe_dump(data), encoding="utf-8")
    return path


def test_a_save_from_part_two_brings_its_map_and_its_goal(db, two_parts):
    first = Game(two_parts, db)
    first.say(*commands(FARO, "walkthrough.txt"), "cambiar a nadia", "mirar")
    assert_replay_matches(first)
    first.say("guardar 3")

    later = Game(two_parts, db)
    assert later.state.current_episode_id == "noche"
    text = later.say("cargar 3")
    assert text == "Partida cargada de la ranura 3.\nEntras en el prado."
    assert later.state.current_episode_id == "dia"
    assert later.state.to_dict() == first.state.to_dict()
    later.say("ir loma")
    assert "error_output" not in {e.type for e in later.events}
    assert "game_completed" in {e.type for e in later.events}


def test_loading_forgets_what_came_after_the_save(db):
    script = commands(FARO, "walkthrough.txt")
    game = Game(FARO, db)
    game.say(*script[:3], "guardar 1")
    saved = copy.deepcopy(game.state.to_dict())
    game.say(*script[3:6], "guardar 2")
    further = copy.deepcopy(game.state.to_dict())
    assert further != saved

    game.say("cargar 1")
    assert game.state.to_dict() == saved
    game.say("cargar 2")
    assert game.state.to_dict() == further
    # A branch from the first save leaves the second one alone.
    game.say("cargar 1", "mirar", "guardar 3", "cargar 2")
    assert game.state.to_dict() == further


def test_loading_tells_where_the_player_is_and_replays_in_silence(db):
    game = Game(FARO, db)
    game.say(*commands(FARO, "walkthrough.txt")[:4], "guardar")
    game.events.clear()
    game.say("cargar")
    assert [e.type for e in game.events] == [
        "turn_started", "save_replay_started", "save_replay_ended",
        "game_loaded", "entity_entered",
    ]
    hero = game.state.active_protagonist_id
    assert game.events[-1].payload == {
        "entity_id": hero,
        "entity_name": game.state.get_entity(
            game.state.get_entity(hero).spatial_anchor
        ).name,
        "from_anchor_id": None,
        "to_anchor_id": game.state.get_entity(hero).spatial_anchor,
        "protagonist_id": hero,
    }


def test_a_protagonist_in_limbo_is_loaded_without_a_scene(db):
    game = Game(FARO, db)
    game.saves.save("1", 0)
    system = game.saves
    original = system.load

    def load_into_limbo(slot, state):
        graph = original(slot, state)
        state.get_entity(state.active_protagonist_id).spatial_anchor = None
        return graph

    system.load = load_into_limbo
    game.events.clear()
    assert game.session.orchestrator.load_game("1") is True
    assert game.events[-1].type == "game_loaded"


@pytest.mark.parametrize("command", ["guardar 4", "cargar 0", "guardar -1", "cargar maza"])
def test_only_three_slots_exist(db, command):
    game = Game(FARO, db)
    before = copy.deepcopy(game.state.to_dict())
    assert game.say(command) == "Ranura inválida. Use 1, 2 o 3."
    assert game.error()["error_code"] == "invalid_slot"
    assert game.state.to_dict() == before
    assert not db.exists()


def test_an_empty_slot_changes_nothing(db):
    game = Game(FARO, db)
    game.say(commands(FARO, "walkthrough.txt")[0])
    before = copy.deepcopy(game.state.to_dict())
    game.say("cargar 2")
    assert game.error()["error_code"] == "missing_slot"
    assert game.error()["data"] == {"slot": "2"}
    assert game.state.to_dict() == before


def test_a_failed_save_is_told_and_can_be_repeated(db, monkeypatch):
    game = Game(FARO, db)
    game.say(*commands(FARO, "walkthrough.txt")[:3])
    repo = game.saves._repository
    with monkeypatch.context() as patch:

        def full(*args):
            raise RepositoryError("disk full")

        patch.setattr(repo, "save_game", full)
        text = game.say("guardar")
    assert text == "No se pudo guardar la partida: disk full"
    assert game.error()["error_code"] == "save_failed"
    assert "game_saved" not in {e.type for e in game.events}

    game.say("guardar")
    later = Game(FARO, db)
    later.say("cargar")
    assert later.state.to_dict() == game.state.to_dict()


def test_a_save_of_another_log_version_is_refused(db):
    game = Game(FARO, db)
    game.say("guardar")
    with sqlite3.connect(db) as connection:
        connection.execute("UPDATE save_slots SET log_version = 99")
    connection.close()
    before = copy.deepcopy(game.state.to_dict())
    text = game.say("cargar")
    assert text == "Esa partida se guardó con otra versión del juego."
    assert game.error()["error_code"] == "save_incompatible"
    assert game.error()["data"] == {
        "slot": "1", "reason": "log version 99, expected 1",
    }
    assert game.state.to_dict() == before


def edited(world: Path, old: str, new: str) -> None:
    """Replace *old* in the episodes of *world*."""
    found = 0
    for path in world.glob("episodes/*.yaml"):
        text = path.read_text(encoding="utf-8")
        found += text.count(old)
        path.write_text(text.replace(old, new), encoding="utf-8")
    assert found


def test_a_game_goes_on_after_the_world_is_improved(tmp_path, db):
    """Saved at any point, over a world with other texts, and won."""
    world = tmp_path / "world"
    shutil.copytree(FARO, world)
    order = commands(FARO, "walkthrough.txt")
    old = Game(world, db)
    old.say(*order[:-1], "guardar")
    with (world / "world.yaml").open("a", encoding="utf-8") as file:
        file.write("# edited\n")
    edited(world, 'name: "La noche sin luz"', 'name: "La noche"')

    game = Game(world, db)
    assert game.say("partidas").startswith("Ranura 1: La noche, turno ")
    assert game.say("cargar").startswith("Partida cargada")
    assert game.state.to_dict() == old.state.to_dict()
    game.say(order[-1])
    assert "episode_completed" in {e.type for e in game.events}

    # Kept again, it belongs to the world of today.
    game = Game(world, db)
    game.say("cargar", "guardar")
    summary = game.saves._repository.find_save(game.saves._world_id, "1")
    assert summary.world_fingerprint == game.saves._world_fingerprint


def test_a_corrupt_event_leaves_the_game_alone(db):
    game = Game(FARO, db)
    game.say(*commands(FARO, "walkthrough.txt")[:3], "guardar")
    with sqlite3.connect(db) as connection:
        connection.execute(
            "UPDATE event_log SET payload = '{\"episode_id\": \"gone\"}'"
            " WHERE event_type = 'episode_started'"
        )
    connection.close()
    before = copy.deepcopy(game.state.to_dict())
    game.say("cargar")
    assert game.error()["error_code"] == "load_failed"
    assert game.error()["data"]["reason"].endswith(": 'gone'")
    assert game.state.to_dict() == before
    assert "save_replay_ended" in {e.type for e in game.events}


def test_a_history_that_starts_no_episode_is_corrupt(db):
    game = Game(FARO, db)
    with pytest.raises(CorruptEventError, match="^-: the history starts no episode$"):
        game.saves.replay([])


def test_without_a_repository_saving_is_unavailable():
    texts: list[str] = []
    session = build_session(FARO, output=texts.append)
    for command in ("guardar 9", "cargar 1"):
        texts.clear()
        session.orchestrator.execute_turn(command)
        assert texts == ["Guardar no está disponible."]


def test_the_saves_are_listed(db):
    game = Game(FARO, db)
    assert game.say("partidas") == "No hay partidas guardadas."
    before = datetime.now().astimezone().replace(second=0, microsecond=0)
    game.say("guardar 3", "tomar llave", "guardar 1")
    lines = game.say("partidas").splitlines()
    shape = r"Ranura (\d): La noche sin luz, turno (\d+) \((.{16})\)\."
    found = [re.fullmatch(shape, line).groups() for line in lines]
    assert [(slot, turn) for slot, turn, _ in found] == [("1", "1"), ("3", "0")]
    for _, _, date in found:
        saved = datetime.strptime(date, "%d/%m/%Y %H:%M").astimezone()
        assert before <= saved <= datetime.now().astimezone()
    [event] = [e for e in game.events if e.type == "saves_listed"]
    assert [(s["slot"], s["episode_id"], s["loadable"]) for s in event.payload["saves"]] == [
        ("1", "noche", True), ("3", "noche", True),
    ]


@pytest.mark.parametrize("history, table, change", [
    # What was carried, where one was, a door, an episode or a player is gone.
    (["tomar llave"], "entity_transferred", {"entity_id": "gone"}),
    (["tomar llave"], "entity_transferred", {"to_container_id": "gone"}),
    (["tomar llave", "ir puerta"], "entity_teleported", {"to_anchor_id": "gone"}),
    (["tomar llave", "ir puerta", "ir trampilla diciendo marea alta"], "passage_opened", {"macro_edge_ids": ["gone"]}),
    (["cambiar a bruno"], "protagonist_switched", {"to_protagonist_id": "gone"}),
    ([], "episode_started", {"episode_id": "gone"}),
])
def test_a_game_that_does_not_fit_the_world_is_refused(db, history, table, change):
    game = Game(FARO, db)
    game.say(*history, "guardar 2")
    with sqlite3.connect(db) as connection:
        [(row, payload)] = connection.execute(
            "SELECT id, payload FROM event_log WHERE event_type = ? ORDER BY id DESC LIMIT 1",
            (table,),
        ).fetchall()
        connection.execute(
            "UPDATE event_log SET payload = ? WHERE id = ?",
            (json.dumps({**json.loads(payload), **change}), row),
        )
        connection.execute("UPDATE save_slots SET world_fingerprint = 'old'")
    connection.close()
    before = copy.deepcopy(game.state.to_dict())
    assert game.say("cargar 2") == "Esa partida se guardó con otra versión del juego."
    assert game.error()["error_code"] == "save_incompatible"
    assert game.error()["data"]["reason"].startswith("world old, expected ")
    assert game.state.to_dict() == before
    assert game.say("partidas") == "Ranura 2: de otra versión del mundo, no se puede cargar."


def test_a_save_of_another_log_version_is_listed_as_such(db):
    game = Game(FARO, db)
    game.say("guardar 2")
    with sqlite3.connect(db) as connection:
        connection.execute("UPDATE save_slots SET log_version = 99")
    connection.close()
    assert game.say("partidas") == "Ranura 2: de otra versión del mundo, no se puede cargar."


def test_listing_fails_without_a_place_or_with_a_broken_one(db):
    texts: list[str] = []
    build_session(FARO, output=texts.append).orchestrator.execute_turn("partidas")
    assert texts[-1] == "Guardar no está disponible."
    db.write_text("esto no es una base de datos")
    game = Game(FARO, db)
    assert game.say("partidas") == "No se pueden leer las partidas guardadas."
    assert game.error()["error_code"] == "saves_unreadable"


def test_an_episode_the_world_no_longer_has_goes_by_its_id(db):
    manager = Game(FARO, db).session.episode_manager
    assert manager.name_of("noche") == "La noche sin luz"
    assert manager.name_of("alba") == "alba"

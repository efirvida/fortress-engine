"""The SQLite repository: an append-only log of linked events plus slots."""

import sqlite3

import pytest

from fortress_engine.events.event_types import FLAG_SET, EngineEvent
from fortress_engine.persistence import (
    CorruptEventError,
    IncompatibleSaveError,
    RepositoryError,
    SavedGame,
    SQLiteWorldStateRepository,
    WorldStateRepository,
)


def event(name: str, turn: int = 1) -> EngineEvent:
    return EngineEvent.create(
        FLAG_SET,
        turn,
        {"flag_name": name, "new_value": True},
        protagonist_id="hero",
        episode_id="episode-01",
    )


@pytest.fixture
def repo(tmp_path):
    return SQLiteWorldStateRepository(tmp_path / "saves" / "games.db")


def save(repo, events, after=None, slot="1", world="w", turn=1):
    return repo.save_game(world, slot, events, after, turn, 1, "f")


def test_the_interface_is_abstract():
    with pytest.raises(TypeError):
        WorldStateRepository()
    assert WorldStateRepository.__abstractmethods__ == {
        "save_game", "find_save", "get_history", "list_saves",
    }


def test_errors_say_what_happened():
    corrupt = CorruptEventError("e-1", "bad payload")
    assert (corrupt.event_id, corrupt.cause) == ("e-1", "bad payload")
    assert str(corrupt) == "e-1: bad payload"
    old = IncompatibleSaveError("log version", 1, 2)
    assert (old.what, old.found, old.expected) == ("log version", 1, 2)
    assert str(old) == "log version 1, expected 2"
    assert isinstance(corrupt, RepositoryError) and isinstance(old, RepositoryError)


def test_events_come_back_exactly_as_they_were(repo):
    events = [event("a"), event("ñandú", 2)]
    head = save(repo, events, turn=7)
    assert repo.find_save("w", "1") == SavedGame(head, 7, 1, "f")
    assert repo.get_history(head) == events


def test_nothing_is_written_until_the_first_save(repo, tmp_path):
    assert repo.find_save("w", "1") is None
    assert list(tmp_path.iterdir()) == []


def test_saving_again_only_appends_the_new_events(repo):
    a, b = event("a"), event("b", 2)
    first = save(repo, [a])
    second = save(repo, [b], after=first)
    assert repo.get_history(second) == [a, b]
    assert repo.get_history(first) == [a]
    assert save(repo, [], after=second, turn=9) == second
    assert repo.find_save("w", "1") == SavedGame(second, 9, 1, "f")


def test_branches_do_not_mix(repo):
    a, b, c = event("a"), event("b"), event("c")
    root = save(repo, [a], slot="1")
    left = save(repo, [b], after=root, slot="2")
    right = save(repo, [c], after=root, slot="3")
    assert repo.get_history(left) == [a, b]
    assert repo.get_history(right) == [a, c]


def test_slots_belong_to_their_world(repo):
    mine = save(repo, [event("a")], world="w")
    other = save(repo, [event("b")], world="v")
    assert repo.find_save("w", "1").head == mine
    assert repo.find_save("v", "1").head == other
    assert repo.find_save("w", "2") is None


def test_a_failed_save_changes_nothing(repo):
    a, b = event("a"), event("b")
    head = save(repo, [a])
    unstorable = event("c", turn=None)  # the column does not take NULL
    with pytest.raises(RepositoryError):
        save(repo, [b, unstorable], after=head)
    assert repo.find_save("w", "1") == SavedGame(head, 1, 1, "f")
    # `b` was not left behind either: it can still be stored.
    assert repo.get_history(save(repo, [b], after=head)) == [a, b]


def test_events_already_stored_are_not_written_twice(repo):
    a, b, c = event("a"), event("b"), event("c")
    first = save(repo, [a, b])
    assert save(repo, [a], slot="2") == first - 1
    assert repo.get_history(save(repo, [a, c], slot="3")) == [a, c]
    assert repo.get_history(first) == [a, b]


def test_a_game_without_events_is_rejected(repo):
    with pytest.raises(
        RepositoryError, match="^a game without events cannot be saved$"
    ):
        save(repo, [])


def test_an_impossible_location_is_a_repository_error(tmp_path):
    (tmp_path / "file").write_text("")
    repo = SQLiteWorldStateRepository(tmp_path / "file" / "games.db")
    with pytest.raises(RepositoryError):
        save(repo, [event("a")])


def test_a_file_that_is_not_a_database_is_a_repository_error(tmp_path):
    path = tmp_path / "games.db"
    path.write_text("this is not a database, just some long enough text" * 20)
    repo = SQLiteWorldStateRepository(path)
    with pytest.raises(RepositoryError):
        repo.find_save("w", "1")
    with pytest.raises(RepositoryError):
        save(repo, [event("a")])


def test_an_unreadable_payload_names_its_event(repo, tmp_path):
    bad = event("a")
    head = save(repo, [bad])
    with sqlite3.connect(tmp_path / "saves" / "games.db") as db:
        db.execute("UPDATE event_log SET payload = '{'")
    db.close()
    with pytest.raises(CorruptEventError) as exc_info:
        repo.get_history(head)
    assert exc_info.value.event_id == str(bad.event_id)

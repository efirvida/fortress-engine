"""SQLiteWorldStateRepository — WorldStateRepository backed by SQLite.

TDD §4.10.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import timezone
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, aliased
from sqlalchemy.pool import NullPool

from fortress_engine.events.event_types import EngineEvent, event_from_dict
from fortress_engine.persistence.models import Base, EventLog, SaveSlot
from fortress_engine.persistence.repository import (
    CorruptEventError,
    RepositoryError,
    SavedGame,
    SaveSummary,
    WorldStateRepository,
)


class SQLiteWorldStateRepository(WorldStateRepository):
    """Stores every game in one database file.

    The file and its folder are created by the first save, so playing without
    saving leaves nothing on disk.
    """

    def __init__(self, db_path: str | Path) -> None:
        self._path = Path(db_path)
        # No pool: the file is only open while it is being read or written.
        self._engine = create_engine(
            f"sqlite:///{self._path}", poolclass=NullPool
        )

    @contextmanager
    def _transaction(self) -> Iterator[Session]:
        """One transaction; any storage failure becomes a RepositoryError."""
        try:
            with Session(self._engine) as session, session.begin():
                yield session
        except SQLAlchemyError as exc:
            raise RepositoryError(str(exc)) from exc

    def save_game(
        self,
        world_id: str,
        slot: str,
        events: Sequence[EngineEvent],
        after: int | None,
        turn_number: int,
        log_version: int,
        world_fingerprint: str,
    ) -> int:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            Base.metadata.create_all(self._engine)
        except (OSError, SQLAlchemyError) as exc:
            raise RepositoryError(str(exc)) from exc

        head = after
        with self._transaction() as session:
            for event in events:
                # After an undo, events of an earlier save may come again.
                stored = session.scalar(
                    select(EventLog.id).where(
                        EventLog.event_id == str(event.event_id)
                    )
                )
                if stored is not None:
                    head = stored
                    continue
                row = EventLog(
                    parent_id=head,
                    event_id=str(event.event_id),
                    event_type=event.type,
                    turn_number=event.turn_number,
                    timestamp=event.timestamp,
                    payload=json.dumps(event.payload, ensure_ascii=False),
                    protagonist_id=event.protagonist_id,
                    episode_id=event.episode_id,
                )
                session.add(row)
                session.flush()  # assigns the id the next event points to
                head = row.id
            if head is None:
                raise RepositoryError("a game without events cannot be saved")
            session.merge(
                SaveSlot(
                    world_id=world_id,
                    slot=slot,
                    head_id=head,
                    turn_number=turn_number,
                    log_version=log_version,
                    world_fingerprint=world_fingerprint,
                )
            )
        return head

    def find_save(self, world_id: str, slot: str) -> SavedGame | None:
        if not self._path.exists():
            return None
        with self._transaction() as session:
            row = session.get(SaveSlot, (world_id, slot))
            if row is None:
                return None
            return _saved_game(row)

    def list_saves(self, world_id: str) -> list[SaveSummary]:
        if not self._path.exists():
            return []
        query = (
            select(SaveSlot, EventLog.episode_id)
            .join(EventLog, EventLog.id == SaveSlot.head_id)
            .where(SaveSlot.world_id == world_id)
            .order_by(SaveSlot.slot)
        )
        with self._transaction() as session:
            return [
                SaveSummary(
                    row.slot,
                    _saved_game(row),
                    episode_id,
                    row.saved_at.replace(tzinfo=timezone.utc),
                )
                for row, episode_id in session.execute(query)
            ]

    def get_history(self, head: int) -> list[EngineEvent]:
        chain = select(EventLog).where(EventLog.id == head).cte(recursive=True)
        previous = aliased(EventLog)
        chain = chain.union_all(
            select(previous).join(chain, previous.id == chain.c.parent_id)
        )
        with self._transaction() as session:
            # An event is always stored after the one it points to.
            rows = session.execute(select(chain).order_by(chain.c.id)).all()

        history: list[EngineEvent] = []
        for row in rows:
            try:
                payload = json.loads(row.payload)
            except json.JSONDecodeError as exc:
                raise CorruptEventError(row.event_id, str(exc)) from exc
            history.append(
                event_from_dict(
                    {
                        "event_id": row.event_id,
                        "type": row.event_type,
                        "turn_number": row.turn_number,
                        "timestamp": row.timestamp,
                        "payload": payload,
                        "protagonist_id": row.protagonist_id,
                        "episode_id": row.episode_id,
                    }
                )
            )
        return history


def _saved_game(row: SaveSlot) -> SavedGame:
    return SavedGame(
        row.head_id, row.turn_number, row.log_version, row.world_fingerprint
    )

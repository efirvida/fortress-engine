"""WorldStateRepository ABC and typed error hierarchy.

TDD §4.9 — the single persistence seam between the engine and storage.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fortress_engine.events.event_types import EngineEvent


class RepositoryError(Exception):
    """A game could not be stored or recovered."""


class CorruptEventError(RepositoryError):
    """A stored event is unreadable or no longer fits the world.

    Attributes:
        event_id: The ``event_id`` of the affected event.
        cause: What is wrong with it.
    """

    def __init__(self, event_id: str, cause: str) -> None:
        self.event_id = event_id
        self.cause = cause
        super().__init__(f"{event_id}: {cause}")


class IncompatibleSaveError(RepositoryError):
    """The save belongs to another version of the event contract or the world."""

    def __init__(self, what: str, found: object, expected: object) -> None:
        self.what = what
        self.found = found
        self.expected = expected
        super().__init__(f"{what} {found}, expected {expected}")


@dataclass(frozen=True)
class SavedGame:
    """A save slot: a pointer to the last event of a game.

    Attributes:
        head: Position of the last event in the log.
        turn_number: Turn of the episode when it was saved.  Turns without
            effects leave no event, so the log alone cannot tell it.
        log_version: Version of the event contract the game was written with.
        world_fingerprint: Hash of the world data the game was played on.
    """

    head: int
    turn_number: int
    log_version: int
    world_fingerprint: str


@dataclass(frozen=True)
class SaveSummary:
    """What a list of saves says about one slot.

    Attributes:
        slot: Name of the slot.
        game: Where the slot points.
        episode_id: Episode the game was in.
        saved_at: When it was saved, in UTC.
    """

    slot: str
    game: SavedGame
    episode_id: str | None
    saved_at: datetime


class WorldStateRepository(ABC):
    """Abstract persistence interface for the engine (PRD §10, GDD §2.6).

    The event log is append-only.  Every event knows the one before it, so a
    game is the chain that ends at its head, and loading an old save and
    playing on starts a branch without touching the other games.
    """

    @abstractmethod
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
        """Append *events* after position *after* and point *slot* at the last.

        All or nothing: on failure neither the log nor the slot change.

        Returns:
            The new head (*after* itself when there are no new events).

        Raises:
            RepositoryError: If the game could not be stored.
        """
        ...

    @abstractmethod
    def find_save(self, world_id: str, slot: str) -> SavedGame | None:
        """Return the save in *slot*, or ``None`` if it was never used."""
        ...

    @abstractmethod
    def get_history(self, head: int) -> list[EngineEvent]:
        """Return the chain of events that ends at *head*, oldest first."""
        ...

    @abstractmethod
    def list_saves(self, world_id: str) -> list[SaveSummary]:
        """Return the used slots of *world_id*, ordered by slot."""
        ...

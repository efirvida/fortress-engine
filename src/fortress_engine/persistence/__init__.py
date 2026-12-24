"""Fortress Engine persistence layer: event-sourced saved games."""

from fortress_engine.persistence.event_log import EventSourcingSaveSystem
from fortress_engine.persistence.repository import (
    CorruptEventError,
    IncompatibleSaveError,
    RepositoryError,
    SavedGame,
    SaveSummary,
    WorldStateRepository,
)
from fortress_engine.persistence.sqlite_repository import (
    SQLiteWorldStateRepository,
)

__all__ = [
    "CorruptEventError",
    "EventSourcingSaveSystem",
    "IncompatibleSaveError",
    "RepositoryError",
    "SQLiteWorldStateRepository",
    "SaveSummary",
    "SavedGame",
    "WorldStateRepository",
]

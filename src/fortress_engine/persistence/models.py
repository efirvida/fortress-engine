"""SQLAlchemy ORM models for the event log and the save slots.

TDD §5 — the log is **append-only** by contract: nothing in this package
updates or deletes its rows.
"""

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base for all persistence models."""


class EventLog(Base):
    """An event of some game, linked to the event before it."""

    __tablename__ = "event_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    parent_id = Column(Integer, ForeignKey("event_log.id"), nullable=True)
    event_id = Column(String(36), nullable=False, unique=True)
    event_type = Column(String(50), nullable=False)
    turn_number = Column(Integer, nullable=False)
    timestamp = Column(Float, nullable=False)
    payload = Column(Text, nullable=False)
    protagonist_id = Column(String(100), nullable=True)
    episode_id = Column(String(50), nullable=True)


class SaveSlot(Base):
    """A named pointer to the last event of a game."""

    __tablename__ = "save_slots"

    world_id = Column(String(100), primary_key=True)
    slot = Column(String(20), primary_key=True)
    head_id = Column(Integer, ForeignKey("event_log.id"), nullable=False)
    turn_number = Column(Integer, nullable=False)
    log_version = Column(Integer, nullable=False)
    world_fingerprint = Column(String(64), nullable=False)
    saved_at = Column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

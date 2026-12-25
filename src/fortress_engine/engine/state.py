"""WorldState — mutable global state container and serialization.

Follows world-state spec §4.4.
"""

from __future__ import annotations

import hashlib

from dataclasses import dataclass, field, fields
from typing import Any, TYPE_CHECKING, Union

from fortress_engine.entities.components import (
    DARK,
    LIGHT,
    POSITION,
    REACH_INSIDE,
    WEIGHT,
)

if TYPE_CHECKING:
    from fortress_engine.entities.entity import Entity


LIMBO_ROOM_ID: str = "_limbo"


FlagValue = Union[bool, int, float, str]


@dataclass
class WorldState:
    """Mutable global state at a point in time.

    Attributes:
        entities: entity_id → Entity mapping.
        flag_book: flag_name → value mapping: ``True``/``False``, or a
            number or text for whatever the world counts or remembers.
        player_controlled_entities: List of protagonist entity_ids (always
            list-shaped, never a singleton assumption).
        active_protagonist_id: The protagonist currently receiving input focus.
        current_episode_id: Currently active episode.
        turn_number: Turn counter within the current episode, starts at 0.
        opened_passages: Ids of the macro edges opened during play.  The
            graph only declares whether a passage STARTS open.
        arrivals: Ids of the entities moved during play, the last one last:
            they are listed after what was already there (tdd.md §4.4).
        visited: Anchors where a protagonist has been in this episode.
        chance: Where all luck comes from; each :meth:`roll` changes it.  The
            same one always gives the same numbers.
    """

    entities: dict[str, Entity] = field(default_factory=dict)
    flag_book: dict[str, FlagValue] = field(default_factory=dict)
    player_controlled_entities: list[str] = field(default_factory=list)
    active_protagonist_id: str = ""
    current_episode_id: str = ""
    turn_number: int = 0
    opened_passages: set[str] = field(default_factory=set)
    arrivals: list[str] = field(default_factory=list)
    visited: set[str] = field(default_factory=set)
    chance: str = "0"

    def roll(self, sides: int) -> int:
        """Return a number from 1 to *sides*, the next one by chance."""
        self.chance = hashlib.sha256(self.chance.encode()).hexdigest()
        return int(self.chance, 16) % sides + 1

    # -------------------------------------------------------------------
    # Entity access
    # -------------------------------------------------------------------

    def get_entity(self, entity_id: str) -> Entity:
        """Return the entity by *entity_id*.

        Raises:
            KeyError: If *entity_id* is not in ``entities``.
        """
        if entity_id not in self.entities:
            raise KeyError(f"Entity '{entity_id}' not found")
        return self.entities[entity_id]

    def entity_exists(self, entity_id: str) -> bool:
        """Return ``True`` if *entity_id* is present in ``entities``."""
        return entity_id in self.entities

    # -------------------------------------------------------------------
    # Flags
    # -------------------------------------------------------------------

    def set_flag(self, flag: str, value: FlagValue) -> None:
        """Set (or overwrite) a global flag value."""
        self.flag_book[flag] = value

    def get_flag(self, flag: str) -> FlagValue:
        """Return the flag value, ``False`` if the flag is not set."""
        return self.flag_book.get(flag, False)

    # -------------------------------------------------------------------
    # Container queries
    # -------------------------------------------------------------------

    def get_entities_in_container(self, container_id: str) -> list[Entity]:
        """Return what *container_id* holds, in the order it is listed."""
        held = [
            e
            for e in self.entities.values()
            if e.spatial_anchor == container_id
        ]
        return sorted(held, key=self.listing_order)  # stable

    def within_reach(self, container_id: str) -> list[Entity]:
        """Return what *container_id* holds and what can be used through it.

        Each thing is followed by what it holds, if it lets reach inside.
        Nobody the player controls gives access to what they carry.
        """
        found: dict[str, Entity] = {}

        def add(inside: str) -> None:
            for entity in self.get_entities_in_container(inside):
                if entity.entity_id in found:
                    continue
                found[entity.entity_id] = entity
                if (
                    entity.components.get(REACH_INSIDE) is True
                    and entity.entity_id not in self.player_controlled_entities
                ):
                    add(entity.entity_id)

        add(container_id)
        return list(found.values())

    def is_dark(self, place_id: str | None) -> bool:
        """Tell whether nothing can be made out in *place_id*.

        A ``dark`` place needs something with ``light`` in it, or on one of
        the protagonists there; what is shut away gives none.
        """
        place = self.entities.get(place_id or "")
        if place is None or place.components.get(DARK) is not True:
            return False
        near = self.within_reach(place.entity_id)
        carriers = [
            e.entity_id for e in near
            if e.entity_id in self.player_controlled_entities
        ]
        return not any(
            e.components.get(LIGHT) is True
            for e in (*near, *(c for p in carriers for c in self.within_reach(p)))
        )

    def seen_around(self, place_id: str) -> list[Entity]:
        """Return what can be seen and used in *place_id*: nothing in the dark."""
        return [] if self.is_dark(place_id) else self.within_reach(place_id)

    def holds(self, container_id: str, entity_id: str | None) -> bool:
        """Tell whether *entity_id* is in *container_id*, however deep."""
        seen: set[str] = set()
        while entity_id in self.entities and entity_id not in seen:
            seen.add(entity_id)
            entity_id = self.entities[entity_id].spatial_anchor
            if entity_id == container_id:
                return True
        return False

    def total_weight(self, entity_id: str) -> int:
        """Return the ``WEIGHT`` of *entity_id* and all it holds."""
        own = self.get_entity(entity_id).components.get(WEIGHT) or 0
        return own + self._weight_inside(entity_id)

    def _weight_inside(self, container_id: str) -> int:
        return sum(
            e.components[WEIGHT]
            for e in self.entities.values()
            if e.components.get(WEIGHT) and self.holds(container_id, e.entity_id)
        )

    def listing_order(self, entity: Entity) -> tuple[int, float]:
        """Return the sort key of *entity* in its place (tdd.md §4.4).

        First what has a ``position`` and never moved, then what has none,
        then what arrived, as it did.
        """
        if entity.entity_id in self.arrivals:
            return (2, self.arrivals.index(entity.entity_id))
        position = entity.components.get(POSITION)
        return (1, 0) if position is None else (0, position)

    def move(self, entity_id: str, anchor_id: str | None) -> None:
        """Put *entity_id* in *anchor_id*, behind what is already there.

        What appears out of nowhere takes its own ``position``, if it has one.
        """
        entity = self.get_entity(entity_id)
        appears = entity.spatial_anchor is None
        entity.spatial_anchor = anchor_id
        if entity_id in self.arrivals:
            self.arrivals.remove(entity_id)
        if entity_id in self.player_controlled_entities:
            if anchor_id is not None:
                self.visited.add(anchor_id)
        elif anchor_id is not None and not (
            appears and POSITION in entity.components
        ):
            self.arrivals.append(entity_id)

    def get_player_inventory(self, protagonist_id: str) -> list[Entity]:
        """Convenience: entities anchored to *protagonist_id*."""
        return self.get_entities_in_container(protagonist_id)

    def get_inventory_weight(self, protagonist_id: str) -> int:
        """Return the ``WEIGHT`` of all the protagonist carries, and of what
        that holds.  Absent ``WEIGHT`` contributes 0.
        """
        return self._weight_inside(protagonist_id)

    def replace_with(self, other: WorldState) -> None:
        """Become *other*, keeping the identity everyone holds a reference to."""
        for f in fields(self):
            setattr(self, f.name, getattr(other, f.name))

    # -------------------------------------------------------------------
    # Serialization
    # -------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Serialize the full state to a JSON-compatible dictionary."""
        return {
            "entities": {
                eid: _entity_to_dict(e)
                for eid, e in self.entities.items()
            },
            "flag_book": dict(self.flag_book),
            "player_controlled_entities": list(self.player_controlled_entities),
            "active_protagonist_id": self.active_protagonist_id,
            "current_episode_id": self.current_episode_id,
            "turn_number": self.turn_number,
            "opened_passages": sorted(self.opened_passages),
            "arrivals": list(self.arrivals),
            "visited": sorted(self.visited),
            "chance": self.chance,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WorldState:
        """Deserialize a dictionary produced by :meth:`to_dict`.

        Raises:
            ValueError: If *data* is not a dict or required keys are missing.
        """
        if not isinstance(data, dict):
            raise ValueError(f"Expected dict, got {type(data).__name__}")

        try:
            entities_raw = data["entities"]
            flag_book = data["flag_book"]
            player_controlled_entities = data["player_controlled_entities"]
            active_protagonist_id = data["active_protagonist_id"]
            current_episode_id = data["current_episode_id"]
            turn_number = data["turn_number"]
        except KeyError as exc:
            raise ValueError(f"Missing required key: {exc}") from exc

        if not isinstance(entities_raw, dict):
            raise ValueError("'entities' must be a dict")

        entities = {
            eid: _entity_from_dict(edata)
            for eid, edata in entities_raw.items()
        }

        return cls(
            entities=entities,
            flag_book=dict(flag_book),
            player_controlled_entities=list(player_controlled_entities),
            active_protagonist_id=active_protagonist_id,
            current_episode_id=current_episode_id,
            turn_number=int(turn_number),
            # Absent in snapshots written before passages were state.
            opened_passages=set(data.get("opened_passages", [])),
            arrivals=list(data.get("arrivals", [])),
            visited=set(data.get("visited", [])),
            chance=data.get("chance", "0"),
        )


# -------------------------------------------------------------------
# Internal entity serialization helpers
# -------------------------------------------------------------------

def _entity_to_dict(entity: Entity) -> dict[str, Any]:
    return {
        "entity_id": entity.entity_id,
        "type": entity.type,
        "name": entity.name,
        "components": dict(entity.components),
        "spatial_anchor": entity.spatial_anchor,
    }


def _entity_from_dict(data: dict[str, Any]) -> Entity:
    # Deferred import to avoid circular dependency at module level.
    from fortress_engine.entities.entity import Entity

    return Entity(
        entity_id=data["entity_id"],
        type=data["type"],
        name=data["name"],
        components=dict(data.get("components", {})),
        spatial_anchor=data.get("spatial_anchor"),
    )

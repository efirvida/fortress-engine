"""What the protagonist perceives: all that a plugin gets to see.

tdd.md §4.14.  Parsers and narrators receive a :class:`PerceptionView`, never
the WorldState: they cannot change the game, nor give away what is hidden.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from fortress_engine.engine.graph import MacroEdge
from fortress_engine.entities.components import ALIASES, REACH_INSIDE

if TYPE_CHECKING:
    from fortress_engine.engine.graph import DualGraphEngine
    from fortress_engine.engine.state import WorldState
    from fortress_engine.entities.entity import Entity

#: How many of the last texts read by the player a view carries.
REMEMBERED_TEXTS = 10


@dataclass(frozen=True)
class Percept:
    """Something perceived: just enough to name it and describe it."""

    entity_id: str
    name: str
    description: str = ""
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class PerceptionView:
    """The scene around the active protagonist, as they know it.

    Attributes:
        protagonist_id: Who the player controls.
        protagonist: The protagonist, or ``None`` if they do not exist.
        place: Where the protagonist is, or ``None`` when nowhere.
        around: What shares the place with the protagonist, and what can be
            used inside it.
        carried: What the protagonist carries, and what can be used inside it.
        passages: Names and descriptions of the passages in sight; whether
            they can be crossed, or what they ask for, is not told.  In the
            dark there are none, nor anything around.
        sight: Around and passages together, in the order they are listed.
        recent: The last texts the player read, oldest first.
        mentioned: The last thing a command was about; it may be gone.
    """

    protagonist_id: str
    protagonist: Percept | None = None
    place: Percept | None = None
    around: tuple[Percept, ...] = ()
    carried: tuple[Percept, ...] = ()
    passages: tuple[Percept, ...] = ()
    recent: tuple[str, ...] = ()
    sight: tuple[Percept, ...] = ()
    mentioned: str | None = None


def perceive(
    state: WorldState,
    graph: DualGraphEngine | None = None,
    recent: Iterable[str] = (),
) -> PerceptionView:
    """Return the view of *state*'s active protagonist."""
    hero = state.entities.get(state.active_protagonist_id)
    if hero is None:
        return PerceptionView(state.active_protagonist_id, recent=tuple(recent))
    here = hero.spatial_anchor
    place = state.entities.get(here) if here is not None else None
    return PerceptionView(
        protagonist_id=hero.entity_id,
        protagonist=_percept(hero),
        place=_percept(place) if place is not None else None,
        around=tuple(
            _percept(e) for e in state.seen_around(here)
            if e is not hero
        ) if here is not None else (),
        carried=tuple(
            _percept(e) for e in state.within_reach(hero.entity_id)
        ),
        passages=tuple(
            _passage(edge) for edge in graph.get_visible_edges(here, state)
        ) if graph is not None and here is not None
        and not state.is_dark(here) else (),
        sight=tuple(
            percept
            for thing in graph.sight(here, state)
            for percept in (
                (_passage(thing),) if isinstance(thing, MacroEdge)
                else map(_percept, _with_contents(thing, state))
            )
        ) if graph is not None and here is not None else (),
        recent=tuple(recent),
    )


def _with_contents(thing: Entity, state: WorldState) -> list[Entity]:
    """Return *thing* and what can be used through it."""
    opened = thing.components.get(REACH_INSIDE) is True
    return [thing, *(state.within_reach(thing.entity_id) if opened else ())]


def _passage(edge: MacroEdge) -> Percept:
    return Percept(
        edge.macro_edge_id,
        edge.passage_name.replace("_", " "),
        edge.passage_description,
    )


def _percept(entity: Entity) -> Percept:
    return Percept(
        entity.entity_id,
        entity.name,
        str(entity.components.get("description") or ""),
        tuple(map(str, entity.components.get(ALIASES) or ())),
    )

"""Engine-known component key constants and helpers.

These are CONVENIENCE string constants — the engine NEVER validates or closes
the set of valid component keys. World authors may use any key they wish.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from fortress_engine.entities.entity import Entity

# Component key constants used internally by the engine.
# World authors are free to use any additional keys.
WEIGHT: str = "weight"
MAX_WEIGHT: str = "max_weight"
# Where something is listed among what shares its place, passages included.
POSITION: str = "position"
# Other names a thing answers to.
ALIASES: str = "aliases"
# True on a place where nothing can be made out without a light, and on
# whatever gives light.
DARK: str = "dark"
LIGHT: str = "light"
# True while what is inside can be seen and used from outside.
REACH_INSIDE: str = "reach_inside"


def as_number(value: Any) -> int | float | None:
    """Return *value* if it is a number; ``True`` and ``False`` are not."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    return None


def inventory_capacity(entity: Entity) -> int | float | None:
    """Return the authored weight limit, or None for unlimited capacity.

    Missing, None and the boolean False disable the limit. Numeric zero is
    an explicit zero-capacity limit, not an unlimited-capacity marker.
    """
    value = entity.components.get(MAX_WEIGHT)
    return None if value is None or value is False else value


def has_component(entity: Entity, key: str) -> bool:
    """Return True if *entity* contains *key* in its components dict."""
    return key in entity.components

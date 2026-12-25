"""The one condition language: goals, actions and passages all speak it.

tdd.md §4.5.  A condition is an atom (:class:`GoalCondition`) or a composite
``{"and": [...]}`` / ``{"or": [...]}``.  Evaluating one never changes anything.
"""

from __future__ import annotations

import operator
from collections.abc import Callable, Iterable, Iterator, Mapping
from typing import TYPE_CHECKING, Any, Union

from fortress_engine.entities.components import as_number
from fortress_engine.entities.entity import GoalCondition

if TYPE_CHECKING:
    from fortress_engine.engine.state import WorldState

Condition = Union[GoalCondition, dict[str, Any]]

# Atomic condition types and the parameters each one needs.
CONDITION_PARAMS: dict[str, tuple[str, ...]] = {
    "entity_in_room": ("entity", "room"),
    "entity_not_in_room": ("entity", "room"),
    "entity_dead": ("entity",),
    "container_empty": ("room",),
    "container_has_none": ("room", "component", "value"),
    "is_dark": ("room",),
    "flag_is_set": ("flag",),
    "flag_is_not_set": ("flag",),
    "entity_has_component": ("entity", "component", "value"),
    "flag_compare": ("flag", "op", "value"),
    "component_compare": ("entity", "component", "op", "value"),
}
# What ``op`` may be in the comparing atoms.
COMPARISONS: dict[str, Callable[[Any, Any], bool]] = {
    "eq": operator.eq,
    "ne": operator.ne,
    "lt": operator.lt,
    "lte": operator.le,
    "gt": operator.gt,
    "gte": operator.ge,
}
# Parameters that hold an entity id and so accept a role instead.
ENTITY_PARAMS: tuple[str, ...] = ("entity", "room")

# Roles: who takes part in the moment the condition is evaluated.
PLAYER = "player"  # the active protagonist
ANCHOR = "@anchor"  # where the subject is
TARGET = "@target"  # the entity the command acts on (actions only)
CONTEXT = "@context"  # who else the command names (actions only)
INSTRUMENT = "@instrument"  # what the command is done with (actions only)
# A number the command says; an operator may keep it (tdd.md §4.3).
NUMBER = "@number"
SUBJECT = "@subject"  # who was told to do it, or the protagonist (actions only)
# In operators ANCHOR is always the protagonist's place; this one, the subject's.
SUBJECT_ANCHOR = "@subject_anchor"  # rules of the turn only


def all_hold(
    conditions: Iterable[Condition],
    state: WorldState,
    roles: Mapping[str, str | None] | None = None,
) -> bool:
    """Tell whether every condition is true."""
    return all(holds(condition, state, roles) for condition in conditions)


def holds(
    condition: Condition,
    state: WorldState,
    roles: Mapping[str, str | None] | None = None,
) -> bool:
    """Tell whether *condition* is true.

    *roles* adds or replaces what the role names stand for.  Whatever is
    unknown (a type, a composite key, an entity) never holds by accident.
    """
    if isinstance(condition, dict):
        return bool(condition) and all(
            _composite_holds(key, children, state, roles)
            for key, children in condition.items()
        )

    kind = condition.type
    if kind == "flag_is_set":
        return bool(state.get_flag(condition.params.get("flag", "")))
    if kind == "flag_is_not_set":
        return not state.get_flag(condition.params.get("flag", ""))
    if kind == "flag_compare":
        # A flag that is not set counts as 0.
        flag = state.get_flag(condition.params.get("flag", ""))
        return _compare(0 if flag is False else flag, condition.params)

    params = condition.params

    def named(name: str) -> Any:
        """Return who the parameter *name* stands for at this moment."""
        value = params.get(name)
        if roles and value in roles:
            return roles[value]
        return state.active_protagonist_id if value == PLAYER else value

    if kind == "container_empty":
        return not state.get_entities_in_container(str(named("room")))
    if kind == "container_has_none":
        kind_of = params.get("component"), params.get("value")
        wanted = has_component("@held", *kind_of)
        return kind_of[0] is not None and not any(
            holds(wanted, state, {"@held": held.entity_id})
            for held in state.get_entities_in_container(str(named("room")))
        )
    if kind == "is_dark":
        return state.is_dark(named("room"))
    entity = state.entities.get(named("entity"))
    if kind == "entity_not_in_room":
        return entity is None or entity.spatial_anchor != named("room")
    if entity is None:
        return False
    if kind == "entity_in_room":
        return entity.spatial_anchor == named("room")
    if kind == "entity_dead":
        return entity.spatial_anchor is None
    if kind == "entity_has_component":
        name = params.get("component")
        return (
            name in entity.components
            and entity.components[name] == params.get("value")
        )
    if kind == "component_compare":
        name = params.get("component")
        return name in entity.components and _compare(
            entity.components[name], params
        )
    return False


def _compare(actual: Any, params: Mapping[str, Any]) -> bool:
    """Compare *actual* with ``value``; only numbers have an order."""
    op, value = params.get("op"), params.get("value")
    if op not in COMPARISONS:
        return False
    if op not in ("eq", "ne") and None in (as_number(actual), as_number(value)):
        return False
    return COMPARISONS[op](actual, value)


def _composite_holds(
    key: str,
    children: list[Condition],
    state: WorldState,
    roles: Mapping[str, str | None] | None,
) -> bool:
    if key == "and":
        return all_hold(children, state, roles)
    if key == "or":
        return any(holds(child, state, roles) for child in children)
    return False


def atoms(conditions: Iterable[Condition]) -> Iterator[GoalCondition]:
    """Yield every atom, however deep it is nested."""
    for condition in conditions:
        if isinstance(condition, dict):
            for children in condition.values():
                yield from atoms(children)
        else:
            yield condition


def exclude_each_other(a: Condition, b: Condition) -> bool:
    """Tell whether *a* and *b* can never hold at once, as far as one can see.

    Understands atoms about the same flag or the same component; for anything
    else the answer is ``False``.
    """
    first, second = _as_comparison(a), _as_comparison(b)
    if first is None or second is None or first[0] != second[0]:
        return False
    (_, op_a, x), (_, op_b, y) = first, second
    if as_number(x) is None or as_number(y) is None:
        return op_a == op_b == "eq" and x != y
    # Both split the number line at x and y: one point per stretch will do.
    points = (min(x, y) - 1, x, (x + y) / 2, y, max(x, y) + 1)
    return not any(
        COMPARISONS[op_a](p, x) and COMPARISONS[op_b](p, y) for p in points
    )


def _as_comparison(
    condition: Condition,
) -> tuple[tuple[Any, ...], str, Any] | None:
    """Return ``(what, op, value)`` for an atom that is a comparison."""
    if isinstance(condition, dict):
        return None
    params = condition.params
    flag = ("flag", params.get("flag"))
    component = (params.get("entity"), params.get("component"))
    if condition.type == "flag_is_set":
        return flag, "ne", 0
    if condition.type == "flag_is_not_set":
        return flag, "eq", 0
    if condition.type == "entity_has_component":
        return component, "eq", params.get("value")
    if params.get("op") not in COMPARISONS:
        return None
    if condition.type == "flag_compare":
        return flag, params["op"], params.get("value")
    return component, params["op"], params.get("value")


# ---------------------------------------------------------------------------
# What the short fields of actions and passages stand for
# ---------------------------------------------------------------------------


def flag_is_set(flag: str) -> GoalCondition:
    return GoalCondition("flag_is_set", {"flag": flag})


def flag_is_not_set(flag: str) -> GoalCondition:
    return GoalCondition("flag_is_not_set", {"flag": flag})


def is_in(entity: str, place: str) -> GoalCondition:
    """*entity* is at *place*, or carried by it when it is somebody."""
    return GoalCondition("entity_in_room", {"entity": entity, "room": place})


def is_not_in(entity: str, place: str) -> GoalCondition:
    return GoalCondition("entity_not_in_room", {"entity": entity, "room": place})


def has_component(entity: str, component: str, value: Any) -> GoalCondition:
    return GoalCondition(
        "entity_has_component",
        {"entity": entity, "component": component, "value": value},
    )

"""Atomic operators — five pure functions that mutate WorldState.

Follows atomic-operators spec and tdd.md §4.3.

Operators are bus-free: they return OperatorResult with events_payload that
the TurnOrchestrator converts into state-change EngineEvents.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from typing import Any, Union, TYPE_CHECKING

from fortress_engine.engine.conditions import NUMBER
from fortress_engine.engine.state import LIMBO_ROOM_ID, FlagValue, WorldState
from fortress_engine.entities.components import WEIGHT, as_number, inventory_capacity

if TYPE_CHECKING:
    from fortress_engine.engine.graph import DualGraphEngine


# ---------------------------------------------------------------------------
# Operator dataclasses (tdd.md §3.4)
# ---------------------------------------------------------------------------

@dataclass
class TransferOp:
    """TRANSFER: move an entity between containers."""
    type: str = "TRANSFER"
    entity: str = ""
    from_container: str | None = None
    to_container: str | None = None


@dataclass
class TransformOp:
    """TRANSFORM: change a component of an entity, or *add* to a number."""
    type: str = "TRANSFORM"
    entity: str = ""
    component: str = ""
    old_value: Any = None
    new_value: Any = None
    add: int | float | None = None


@dataclass
class CombineOp:
    """COMBINE: destroy inputs, produce output."""
    type: str = "COMBINE"
    input_entities: list[str] | None = None
    output_entity: str = ""

    def __post_init__(self) -> None:
        if self.input_entities is None:
            self.input_entities = []


@dataclass
class FlagOp:
    """FLAG: set a global flag, *add* to a counter, or *roll* a number.

    *min* and *max* limit the number the command says (``@number``).
    """
    type: str = "FLAG"
    flag: str = ""
    value: FlagValue = False
    add: int | float | None = None
    roll: int | None = None
    min: int | None = None
    max: int | None = None


@dataclass
class TeleportOp:
    """TELEPORT: change spatial anchor."""
    type: str = "TELEPORT"
    entity: str = ""
    from_anchor: str | None = None
    to_anchor: str = ""


Operator = Union[TransferOp, TransformOp, CombineOp, FlagOp, TeleportOp]


# ---------------------------------------------------------------------------
# OperatorResult
# ---------------------------------------------------------------------------

@dataclass
class OperatorResult:
    """Returned by every execute_* function.

    Attributes:
        success: Whether the operator executed successfully.
        code: Machine-readable failure code (None on success).
        data: Structured failure data dict for the narrator to render.
        events_payload: Dict payload for state-change EngineEvent (see
            13-event-system.md §2.3).  ``None`` on failure.
    """
    success: bool
    code: str | None = None
    data: dict[str, object] = field(default_factory=dict)
    events_payload: dict[str, Any] | None = None


# ===================================================================
# TRANSFER (tdd.md §4.3)
# ===================================================================

def execute_transfer(
    state: WorldState, op: TransferOp, protagonist_id: str
) -> OperatorResult:
    """Move *op.entity* from *op.from_container* to *op.to_container*.

    What the protagonist picks up must be portable and not too heavy.  Any
    other container holds up to its own ``max_weight``, if it has one.

    ``to_container == "@anchor"`` resolves to the protagonist's current
    spatial anchor at execution time (used by generic ``dejar <item>``
    edges so the item lands in the room the player is standing in).
    """
    entity_id = op.entity
    to_container = op.to_container

    if to_container == "@anchor":
        protagonist = state.get_entity(protagonist_id)
        to_container = protagonist.spatial_anchor

    from_container = op.from_container
    if from_container == "@anchor":
        protagonist = state.get_entity(protagonist_id)
        from_container = protagonist.spatial_anchor

    if not state.entity_exists(entity_id):
        return OperatorResult(
            success=False,
            code="entity_not_found",
            data={"entity_id": entity_id},
        )

    entity = state.get_entity(entity_id)

    # --- container validation --------------------------------------
    if (
        from_container is not None
        and entity.spatial_anchor != from_container
    ):
        return OperatorResult(
            success=False,
            code="entity_not_in_container",
            data={"entity_id": entity_id, "container_id": from_container},
        )

    if to_container is not None and not state.entity_exists(to_container):
        return OperatorResult(
            success=False,
            code="container_not_found",
            data={"container_id": to_container},
        )

    # Nothing can end up inside itself, however deep.
    if to_container == entity_id or state.holds(entity_id, to_container):
        return OperatorResult(
            success=False,
            code="inside_itself",
            data={"entity_id": entity_id, "container_id": to_container},
        )

    # --- weight / portability validation (what the protagonist picks up) ---
    if to_container == protagonist_id or (
        state.holds(protagonist_id, to_container)
        and not state.holds(protagonist_id, entity_id)
    ):
        # Non-portable check: 'portable' defaults to True (GDD 2.3).
        if entity.components.get("portable", True) is False:
            return OperatorResult(
                success=False,
                code="not_portable",
                data={"entity_id": entity_id},
            )

        item_weight: int = state.total_weight(entity_id)

        protagonist = state.get_entity(protagonist_id)
        max_capacity = inventory_capacity(protagonist)

        # Individual weight exceeds max capacity.
        if max_capacity is not None and item_weight > max_capacity:
            return OperatorResult(
                success=False,
                code="not_portable",
                data={
                    "entity_id": entity_id,
                    "item_weight": item_weight,
                    "max_capacity": max_capacity,
                },
            )

        # Inventory capacity check.
        current_weight = state.get_inventory_weight(protagonist_id)
        if state.holds(protagonist_id, entity_id):
            current_weight -= item_weight  # it only changes hands
        if max_capacity is not None and current_weight + item_weight > max_capacity:
            return OperatorResult(
                success=False,
                code="too_heavy",
                data={
                    "entity_id": entity_id,
                    "current_weight": current_weight,
                    "item_weight": item_weight,
                    "max_capacity": max_capacity,
                },
            )

    # --- room in the container -------------------------------------
    if to_container is not None and to_container not in (
        state.player_controlled_entities
    ):
        room = inventory_capacity(state.get_entity(to_container))
        weight = state.total_weight(entity_id)
        held = state.get_inventory_weight(to_container)
        if state.holds(to_container, entity_id):
            held -= weight  # it was already inside
        if room is not None and held + weight > room:
            return OperatorResult(
                success=False,
                code="no_room",
                data={
                    "entity_id": entity_id,
                    "container_id": to_container,
                    "current_weight": held,
                    "item_weight": weight,
                    "max_capacity": room,
                },
            )

    # --- apply mutation ---
    state.move(entity_id, to_container)

    return OperatorResult(
        success=True,
        events_payload={
            "entity_id": entity_id,
            "from_container_id": from_container,
            "to_container_id": to_container,
        },
    )


# ===================================================================
# TRANSFORM (tdd.md §4.3)
# ===================================================================

def execute_transform(
    state: WorldState, op: TransformOp
) -> OperatorResult:
    """Change *op.component* from *op.old_value* to *op.new_value*.

    Fails if the entity does not exist or the current component value does not
    match *op.old_value*.  With *op.add* the component must hold a number, and
    that much is added to it.
    """
    entity_id = op.entity

    if not state.entity_exists(entity_id):
        return OperatorResult(
            success=False,
            code="entity_not_found",
            data={"entity_id": entity_id},
        )

    entity = state.get_entity(entity_id)
    current_value = entity.components.get(op.component)
    old_value, new_value = op.old_value, op.new_value

    if op.add is not None:
        number = as_number(current_value)
        if number is None:
            return OperatorResult(
                success=False,
                code="not_a_number",
                data={"entity_id": entity_id, "component": op.component},
            )
        old_value, new_value = current_value, number + op.add
    elif current_value != op.old_value:
        return OperatorResult(
            success=False,
            code="transform_component_missing",
            data={"entity_id": entity_id, "component": op.component},
        )

    entity.components[op.component] = new_value

    return OperatorResult(
        success=True,
        events_payload={
            "entity_id": entity_id,
            "component_key": op.component,
            "old_value": old_value,
            "new_value": new_value,
        },
    )


# ===================================================================
# COMBINE (tdd.md §4.3)
# ===================================================================

def execute_combine(
    state: WorldState, op: CombineOp, anchor_id: str
) -> OperatorResult:
    """Destroy *op.input_entities* and anchor *op.output_entity* at *anchor_id*.

    All input entities and the output entity must exist.
    """
    # Validate all inputs exist.
    for eid in op.input_entities:
        if not state.entity_exists(eid):
            return OperatorResult(
                success=False,
                code="combine_inputs_missing",
                data={"input_entity_id": eid},
            )

    # Validate output entity exists.
    if not state.entity_exists(op.output_entity):
        return OperatorResult(
            success=False,
            code="combine_inputs_missing",
            data={"output_entity_id": op.output_entity},
        )

    # Destroy inputs.
    for eid in op.input_entities:
        state.move(eid, None)

    # Anchor output.
    state.move(op.output_entity, anchor_id)

    return OperatorResult(
        success=True,
        events_payload={
            "input_entity_ids": list(op.input_entities),
            "output_entity_id": op.output_entity,
            "anchor_id": anchor_id,
        },
    )


# ===================================================================
# FLAG (tdd.md §4.3)
# ===================================================================

def execute_flag(state: WorldState, op: FlagOp) -> OperatorResult:
    """Set *op.flag* to *op.value*, or add *op.add* to it.

    With *op.roll* it takes a number by chance, from 1 to that one; the event
    carries the number and the luck left, so replaying does not roll again.

    Setting succeeds, unless it is a number said out of its limits.  Adding needs a number; a flag that is not set
    counts as 0.
    """
    old_value = state.get_flag(op.flag)
    new_value = op.value
    if op.add is not None:
        number = 0 if old_value is False else as_number(old_value)
        if number is None:
            return OperatorResult(
                success=False, code="not_a_number", data={"flag": op.flag}
            )
        new_value = number + op.add
    if (op.min is not None and new_value < op.min) or (
        op.max is not None and new_value > op.max
    ):
        return OperatorResult(
            success=False, code="out_of_range",
            data={"flag": op.flag, "number": new_value},
        )
    luck: dict[str, str] = {}
    if op.roll is not None:
        new_value = state.roll(op.roll)
        luck = {"chance": state.chance}
    state.set_flag(op.flag, new_value)

    return OperatorResult(
        success=True,
        events_payload={
            "flag_name": op.flag,
            "old_value": old_value,
            "new_value": new_value,
            **luck,
        },
    )


# ===================================================================
# TELEPORT (tdd.md §4.3)
# ===================================================================

def execute_teleport(state: WorldState, op: TeleportOp) -> OperatorResult:
    """Change *op.entity*'s spatial_anchor to *op.to_anchor*.

    Fails if the entity or the destination anchor does not exist.
    """
    if not state.entity_exists(op.entity):
        return OperatorResult(
            success=False,
            code="teleport_entity_not_found",
            data={"entity_id": op.entity},
        )

    if not state.entity_exists(op.to_anchor):
        return OperatorResult(
            success=False,
            code="teleport_anchor_not_found",
            data={"to_anchor": op.to_anchor},
        )

    state.move(op.entity, op.to_anchor)

    return OperatorResult(
        success=True,
        events_payload={
            "entity_id": op.entity,
            "from_anchor_id": op.from_anchor,
            "to_anchor_id": op.to_anchor,
        },
    )


# ===================================================================
# Factory & dispatcher
# ===================================================================

_OP_TO_CLASS: dict[str, type] = {
    "TRANSFER": TransferOp,
    "TRANSFORM": TransformOp,
    "COMBINE": CombineOp,
    "FLAG": FlagOp,
    "TELEPORT": TeleportOp,
}


# Fields where the special value "player" is resolved.
ENTITY_FIELDS: frozenset[str] = frozenset(
    {"entity", "from_container", "to_container", "from_anchor", "to_anchor"}
)


def bind_roles(
    data: dict[str, Any], named: Mapping[str, str | None]
) -> dict[str, Any]:
    """Return *data* with the roles in its entity fields made concrete."""
    return {
        key: named.get(value) or value
        if key in ENTITY_FIELDS and isinstance(value, str) else value
        for key, value in data.items()
    }


def bind_number(data: dict[str, Any], number: int | None) -> dict[str, Any]:
    """Return *data* with the number the command says, when it keeps it."""
    if data.get("value") != NUMBER or number is None:
        return data
    return {**data, "value": number}


def operator_from_dict(data: dict[str, Any]) -> Operator:
    """Convert a plain dict to the corresponding operator dataclass.

    The ``type`` key determines which class is instantiated.

    Raises:
        ValueError: If ``type`` is missing/unknown, or *data* contains a key
            that is not a field of the selected operator class, or ``add``
            is not a number or comes with a value to set.
    """
    op_type = data.get("type")
    cls = _OP_TO_CLASS.get(op_type)
    if cls is None:
        raise ValueError(f"Unknown operator type: {op_type!r}")

    allowed_keys = {f.name for f in fields(cls)}
    for key in data:
        if key not in allowed_keys:
            raise ValueError(
                f"Unknown key {key!r} for operator type {op_type!r}"
            )

    if "add" in data:
        if as_number(data["add"]) is None:
            raise ValueError(f"{op_type} 'add' must be a number")
        if {"value", "old_value", "new_value"} & set(data):
            raise ValueError(f"{op_type} either adds or sets a value, not both")

    if "roll" in data:
        sides = data["roll"]
        if type(sides) is not int or sides < 1:
            raise ValueError(f"{op_type} 'roll' must be a whole number from 1")
        if {"value", "add"} & set(data):
            raise ValueError(f"{op_type} either rolls or sets a value, not both")

    for limit in {"min", "max"} & set(data):
        if type(data[limit]) is not int:
            raise ValueError(f"{op_type} '{limit}' must be a whole number")

    kwargs: dict[str, Any] = {
        k: v for k, v in data.items() if k != "type"
    }

    return cls(**kwargs)  # type: ignore[call-arg]


def execute_operator(
    state: WorldState,
    op_data: dict[str, Any],
    protagonist_id: str,
    graph: DualGraphEngine | None,
) -> OperatorResult:
    """Dispatch *op_data* to the matching ``execute_*`` function.

    Args:
        state: The current world state (mutated on success).
        op_data: Plain dict with at least ``"type"``.
        protagonist_id: Needed for TRANSFER weight validation.
        graph: Optional dual-graph — reserved for future room-level
               validation directly from the graph.

    Returns:
        OperatorResult with ``success=True`` and a state-change payload, or
        ``success=False`` with an error message.
    """
    op_type = op_data.get("type", "")

    if op_type not in _OP_TO_CLASS:
        return OperatorResult(
            success=False,
            code="unknown_operator",
            data={"op_type": op_type},
        )

    # "player" names the active protagonist, as in cliques.
    bound = {
        key: protagonist_id
        if key in ENTITY_FIELDS and value == "player"
        else value
        for key, value in op_data.items()
    }
    if bound.get("entity") == "@anchor":  # the place itself
        bound["entity"] = state.get_entity(protagonist_id).spatial_anchor
    op = operator_from_dict(bound)

    if isinstance(op, TransferOp):
        return execute_transfer(state, op, protagonist_id)
    elif isinstance(op, TransformOp):
        return execute_transform(state, op)
    elif isinstance(op, CombineOp):
        # Derive anchor_id from the active protagonist's location.
        if not state.entity_exists(protagonist_id):
            return OperatorResult(
                success=False,
                code="protagonist_not_found",
                data={"entity_id": protagonist_id},
            )
        anchor_id = state.get_entity(protagonist_id).spatial_anchor
        if anchor_id is None:
            anchor_id = LIMBO_ROOM_ID
        return execute_combine(state, op, anchor_id)
    elif isinstance(op, FlagOp):
        return execute_flag(state, op)
    elif isinstance(op, TeleportOp):
        return execute_teleport(state, op)
    else:
        # Unreachable by construction: op_type was validated against
        # _OP_TO_CLASS above and operator_from_dict returns exactly one of
        # the five operator classes this isinstance chain covers.
        # Kept as a defensive fallback; excluded from coverage with
        # justification (AGENTS.md testing hard gate).
        return OperatorResult(  # pragma: no cover
            success=False,
            code="unhandled_operator",
            data={"op_type": op_type},
        )


def execute_operator_sequence(
    state: WorldState,
    operators: list[dict[str, Any]],
    protagonist_id: str,
    graph: DualGraphEngine | None,
) -> list[OperatorResult]:
    """Execute *operators* in order, all or nothing.

    Returns one successful result per operator.  When one fails, *state* is
    restored in place and the returned list holds only the failed result.
    An operator that raises also restores *state* before propagating.
    """
    # Operators only rebind anchors, component keys and flags, so shallow
    # copies are enough to undo them.
    entities = [
        (e, e.spatial_anchor, dict(e.components))
        for e in state.entities.values()
    ]
    flags = dict(state.flag_book)
    arrivals, visited = list(state.arrivals), set(state.visited)
    chance = state.chance

    results: list[OperatorResult] = []
    committed = False
    try:
        for op_data in operators:
            result = execute_operator(state, op_data, protagonist_id, graph)
            if not result.success:
                return [result]
            results.append(result)
        committed = True
        return results
    finally:
        if not committed:
            for entity, anchor, components in entities:
                entity.spatial_anchor = anchor
                entity.components.clear()
                entity.components.update(components)
            state.flag_book.clear()
            state.flag_book.update(flags)
            state.arrivals, state.visited = arrivals, visited
            state.chance = chance

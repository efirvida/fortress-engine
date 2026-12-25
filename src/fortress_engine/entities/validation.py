"""World integrity validation — catches broken worlds before they are played."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from typing import TYPE_CHECKING, Any

from fortress_engine.engine.conditions import (
    ANCHOR,
    COMPARISONS,
    CONDITION_PARAMS,
    CONTEXT,
    ENTITY_PARAMS,
    INSTRUMENT,
    SUBJECT,
    SUBJECT_ANCHOR,
    PLAYER,
    TARGET,
    Condition,
    atoms,
)
from fortress_engine.engine.graph import (
    EVERYTHING,
    ABSENT,
    NOBODY,
    NUMBER,
    PASSAGE,
    LISTING,
    ANY,
    RULE_MARK,
    TICK,
    order_conflict,
    rule_order,
)
from fortress_engine.engine.operators import ENTITY_FIELDS, operator_from_dict
from fortress_engine.entities.components import MAX_WEIGHT, WEIGHT
from fortress_engine.entities.entity import Entity, Episode

if TYPE_CHECKING:
    from fortress_engine.engine.graph import HyperEdge
    from fortress_engine.entities.loader import EntityLoader

# Values that name a role resolved during play instead of an entity.
_ROLES: frozenset[str] = frozenset(
    {"player", "*", "@anchor", NOBODY, EVERYTHING, PASSAGE, ABSENT, NUMBER}
)
# Cliques that ask for one of these name no single entity.
# Roles only a command fills.
_NAMED: tuple[str, ...] = (SUBJECT, TARGET, CONTEXT, INSTRUMENT)
_UNNAMED: frozenset[str] = frozenset(
    {NOBODY, EVERYTHING, PASSAGE, ABSENT, NUMBER}
)
# Clique fields about what the command says; a rule of the turn has none.
_SAID_BY_COMMANDS: tuple[str, ...] = (
    "target",
    "context",
    "instrument",
    "instrument_not",
    "instrument_any",
    "component",
)
# Operator fields that hold entity ids.
_OPERATOR_REFS: tuple[str, ...] = (
    "entity",
    "from_container",
    "to_container",
    "from_anchor",
    "to_anchor",
    "output_entity",
)


def validate_world(loader: EntityLoader) -> list[str]:
    """Return a message per problem found in the world."""
    config = loader.load_world_config()
    try:
        loader.imported_dirs()
    except FileNotFoundError as exc:
        return [str(exc)]  # no episode can be read without them
    episodes = loader.load_episodes()
    shared = loader.load_shared_entities()
    shared_ids = {e.entity_id for e in shared}
    problems: list[str] = []

    if not config["protagonists"]:
        problems.append("world.yaml declares no protagonists")
    for p_id in config["protagonists"]:
        if p_id not in shared_ids:
            problems.append(f"Protagonist '{p_id}' is not defined in shared/")
    if not episodes:
        problems.append("The world has no episodes")

    own_ids: dict[str, set[str]] = {}
    for ep in episodes:
        if ep.id in own_ids:
            problems.append(f"Duplicate episode id '{ep.id}'")
        own_ids[ep.id] = {e.entity_id for e in loader.load_entities(ep.id)}
    all_ids = shared_ids.union(*own_ids.values())

    for entity in shared:
        if entity.spatial_anchor not in all_ids | {None}:
            problems.append(
                f"Shared entity '{entity.entity_id}' has dangling "
                f"spatial_anchor '{entity.spatial_anchor}'"
            )
        problems.extend(f"Shared {p}" for p in _weight_problems(entity))
    for ep in episodes:
        for required in ep.requires:
            if required not in own_ids:
                problems.append(
                    f"Episode '{ep.id}' requires unknown episode '{required}'"
                )
        known = shared_ids | own_ids[ep.id] | _carried_into(ep, episodes, own_ids)
        problems.extend(
            f"Episode '{ep.id}': {problem}"
            for problem in _episode_problems(loader, ep, known)
        )
    return problems


def _carried_into(
    episode: Episode, episodes: list[Episode], own_ids: dict[str, set[str]]
) -> set[str]:
    """Return the ids previous episodes may carry into *episode*."""
    carried: set[str] = set()
    for previous in episodes:
        if previous.id in episode.requires:
            inventory = previous.carry_over.inventory
            carried |= (
                own_ids[previous.id] if inventory == ["*"] else set(inventory)
            )
    return carried


def _episode_problems(
    loader: EntityLoader, ep: Episode, known: set[str]
) -> Iterator[str]:
    """Yield the problems of one episode, whose valid ids are *known*."""
    if ep.start_anchor not in known:
        yield f"start_anchor '{ep.start_anchor}' does not exist"

    entities = loader.load_entities(ep.id)
    for entity_id, count in Counter(e.entity_id for e in entities).items():
        if count > 1:
            yield f"entity '{entity_id}' is defined {count} times"
    for entity in entities:
        if entity.spatial_anchor not in known | {None}:
            yield (
                f"entity '{entity.entity_id}' has dangling spatial_anchor "
                f"'{entity.spatial_anchor}'"
            )
        yield from _weight_problems(entity)

    for edge in loader.load_macro_edges(ep.id):
        for field in ("from_anchor", "to_anchor", "requires_item", "forbids_item"):
            value = getattr(edge, field)
            if value is not None and value not in known:
                yield (
                    f"passage '{edge.macro_edge_id}' {field} "
                    f"'{value}' does not exist"
                )
        yield from _condition_problems(
            f"passage '{edge.macro_edge_id}'",
            edge.when,
            known,
            frozenset({PLAYER, ANCHOR}),
        )

    seen: dict[tuple[Any, ...], list[HyperEdge]] = {}  # only a tie may conflict
    for he in loader.load_hyper_edges(ep.id):
        rivals = seen.setdefault(
            (he.clique.verb, he.clique.target, rule_order(he)), []
        )
        for rival in rivals:
            if order_conflict(rival, he):
                yield (
                    f"actions '{rival.hyper_edge_id}' and "
                    f"'{he.hyper_edge_id}' share priority {he.priority} for "
                    f"(verb='{he.clique.verb}', target={he.clique.target!r})"
                )
                break
        rivals.append(he)
        yield from _action_problems(he, known)
    verbs = {verb for verb, _, _ in seen}
    for he in loader.load_hyper_edges(ep.id):
        for _, verb, _ in LISTING.findall(f"{he.output}{he.refusal}"):
            if verb not in verbs - {TICK}:
                yield (
                    f"action '{he.hyper_edge_id}' lists with '{verb}', "
                    "which has no rules"
                )

    yield from _condition_problems(
        "goal", ep.goal.conditions, known, frozenset({PLAYER})
    )
    for op in ep.goal.side_effects:
        yield from _operator_problems("goal side effect", op, known)
    for number, hint in enumerate(ep.hints, start=1):
        yield from _condition_problems(
            f"hint {number}", hint.when, known, frozenset({PLAYER, ANCHOR})
        )


def _weight_problems(entity: Entity) -> Iterator[str]:
    """Yield the weights of *entity* that are not numbers."""
    for name in (WEIGHT, MAX_WEIGHT):
        value = entity.components.get(name)
        if value is True or not isinstance(value, (int, float, type(None))):
            yield (
                f"entity '{entity.entity_id}' has {name} {value!r}: "
                "it must be a number"
            )


def _action_problems(he: HyperEdge, known: set[str]) -> Iterator[str]:
    """Yield the problems of one hyper edge."""
    label = f"action '{he.hyper_edge_id}'"
    for field in (
        "subject",
        "target",
        "context",
        "instrument",
        "instrument_not",
        "location",
        "carries",
    ):
        value = getattr(he.clique, field)
        if value is not None and value not in known | _ROLES:
            yield f"{label} {field} '{value}' does not exist"
    if he.clique.verb == TICK:
        for field in _SAID_BY_COMMANDS:
            if getattr(he.clique, field) not in (None, False):
                yield f"{label} is a {TICK} rule: it cannot have '{field}'"
    lists = he.clique.verb.startswith(RULE_MARK) and he.clique.verb != ANY
    if lists and he.clique.verb != TICK and he.operators:
        yield f"{label} is a {he.clique.verb} rule: it cannot have operators"
    if lists and he.time_passes is not True:
        yield f"{label} is a {he.clique.verb} rule: it cannot have 'time_passes'"
    if lists and he.refusal is not None:
        yield f"{label} is a {he.clique.verb} rule: it cannot have 'refusal'"
    if (lists and he.asks is not None) or (he.asks is not None and not he.output):
        yield f"{label} cannot have 'asks': it puts no question to anybody"
    named = {
        role
        for role, who in (
            (TARGET, he.clique.target),
            (CONTEXT, he.clique.context),
            (INSTRUMENT, he.clique.instrument or (he.clique.instrument_any or None)),
        )
        if who is not None and who not in _UNNAMED
    } | {SUBJECT} | ({PASSAGE} if he.clique.target == PASSAGE else set())
    if he.clique.verb == TICK:
        named = {SUBJECT_ANCHOR}
    if he.clique.verb != TICK and NUMBER in (
        he.clique.target, he.clique.context, he.clique.instrument
    ):
        named |= {NUMBER}
    for op in he.operators:
        yield from _operator_problems(label, op, known, frozenset(named))
    yield from _condition_problems(
        label,
        he.when,
        known,
        frozenset(
            {PLAYER, ANCHOR}
            if he.clique.verb == TICK
            else {PLAYER, ANCHOR, *_NAMED}
        ),
    )


def _operator_problems(
    label: str,
    op: dict[str, Any],
    known: set[str],
    named: frozenset[str] = frozenset(),
) -> Iterator[str]:
    """Yield the problems of one operator, which may use the roles *named*."""
    try:
        operator_from_dict(op)
    except ValueError as exc:
        yield f"{label}: {exc}"
        return
    if op.get("value") == NUMBER:
        if NUMBER not in named:
            yield (
                f"{label}: FLAG '{op['flag']}' keeps the '{NUMBER}' said, "
                "but the clique asks for none"
            )
    elif {"min", "max"} & set(op):
        yield f"{label}: 'min' and 'max' only limit the '{NUMBER}' said"
    refs = [(field, op.get(field)) for field in _OPERATOR_REFS]
    refs += [("input_entities", value) for value in op.get("input_entities", [])]
    for field, value in refs:
        if value in (*_NAMED, SUBJECT_ANCHOR, PASSAGE):
            if field not in ENTITY_FIELDS or value not in named:
                yield (
                    f"{label}: {op['type']} {field} '{value}' "
                    "names nobody for sure"
                )
        elif value is not None and value not in known | _ROLES:
            yield f"{label}: {op['type']} {field} '{value}' does not exist"


def _condition_problems(
    label: str,
    conditions: list[Condition],
    known: set[str],
    roles: frozenset[str],
) -> Iterator[str]:
    """Yield the problems of *conditions*, which may name these *roles*."""
    for atom in atoms(conditions):
        if atom.type not in CONDITION_PARAMS:
            yield f"{label} has unknown condition type '{atom.type}'"
            continue
        for name in CONDITION_PARAMS[atom.type]:
            if name not in atom.params:
                yield f"{label} condition '{atom.type}' lacks '{name}'"
            elif name == "op" and atom.params[name] not in COMPARISONS:
                yield (
                    f"{label} condition '{atom.type}' op '{atom.params[name]}' "
                    f"is not one of {', '.join(COMPARISONS)}"
                )
            elif (
                name in ENTITY_PARAMS
                and atom.params[name] not in known | roles
            ):
                yield (
                    f"{label} condition '{atom.type}' {name} "
                    f"'{atom.params[name]}' does not exist"
                )

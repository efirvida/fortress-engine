"""What goes into the log and how replay applies it."""

import pytest

from fortress_engine.engine.state import WorldState
from fortress_engine.entities.entity import Entity
from fortress_engine.events.event_types import (
    EVENT_CATEGORIES,
    EngineEvent,
)
from fortress_engine.persistence.event_log import (
    REPLAYED_TYPES,
    apply_event,
    is_persistable,
)


def make(event_type: str, **payload) -> EngineEvent:
    return EngineEvent.create(event_type, 1, payload)


def make_state() -> WorldState:
    return WorldState(
        entities={
            i: Entity(i, "thing", i, {}, "room") for i in ("a", "b", "c", "hero")
        } | {i: Entity(i, "place", i, {}, None) for i in ("room", "attic")},
        player_controlled_entities=["hero", "a"],
        active_protagonist_id="hero",
    )


def test_only_what_changes_the_state_is_persisted():
    assert REPLAYED_TYPES == {
        "entity_transferred", "entity_transformed", "entity_combined",
        "flag_set", "entity_teleported", "passage_opened",
        "episode_started", "episode_transition", "protagonist_switched",
    }
    for event_type in {t for ts in EVENT_CATEGORIES.values() for t in ts}:
        assert is_persistable(make(event_type)) is (event_type in REPLAYED_TYPES)
    assert is_persistable(make("action_resolved", has_effects=True)) is True
    assert is_persistable(make("action_resolved", has_effects=False)) is False


def test_each_event_is_applied():
    state = make_state()
    apply_event(state, make("entity_transferred", entity_id="a", to_container_id="hero"))
    assert state.get_entity("a").spatial_anchor == "hero"
    apply_event(state, make("entity_teleported", entity_id="hero", to_anchor_id="attic"))
    assert state.get_entity("hero").spatial_anchor == "attic"
    apply_event(state, make("entity_transformed", entity_id="b", component_key="alive", new_value=False))
    assert state.get_entity("b").components == {"alive": False}
    apply_event(state, make("flag_set", flag_name="f", new_value=True))
    assert state.flag_book == {"f": True}
    apply_event(state, make("passage_opened", macro_edge_ids=["m1", "m2"]))
    assert state.opened_passages == {"m1", "m2"}
    apply_event(state, make("protagonist_switched", to_protagonist_id="a"))
    assert state.active_protagonist_id == "a"


def test_a_combination_appears_where_it_was_made():
    """The inputs were carried, but the result stays in the room."""
    state = make_state()
    state.get_entity("a").spatial_anchor = "hero"
    state.get_entity("c").spatial_anchor = None
    apply_event(state, make(
        "entity_combined", input_entity_ids=["a", "b"],
        output_entity_id="c", anchor_id="room",
    ))
    assert [state.get_entity(i).spatial_anchor for i in "abc"] == [None, None, "room"]


def test_an_unknown_event_is_rejected():
    with pytest.raises(ValueError, match="^unknown event type 'mirar'$"):
        apply_event(make_state(), make("mirar"))

"""`when`: a world asks for things the short fields cannot say."""

from pathlib import Path

import pytest
import yaml

from fortress_engine.autoplay.graph_audit import GraphAudit
from fortress_engine.engine.session import build_session
from fortress_engine.entities.loader import EntityLoader

ROPE_OR_BRIDGE = [{"or": [
    {"type": "flag_is_set", "flag": "bridge"},
    {"type": "entity_in_room", "entity": "rope", "room": "player"},
]}]


def build(
    root: Path, passage: dict | None = None, action: dict | None = None
) -> Path:
    def write(name: str, data) -> None:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(data), encoding="utf-8")

    def thing(entity_id: str, anchor: str | None, **components) -> dict:
        return {
            "entity_id": entity_id, "type": "x", "name": entity_id,
            "spatial_anchor": anchor, "components": components,
        }

    write("world.yaml", {"world_id": "w", "name": "W", "protagonists": ["hero"]})
    write("shared/hero.yaml", thing("hero", None))
    write("episodes/episode-01.yaml", {
        "id": "episode-01", "name": "E", "order": 1, "start_anchor": "bank",
        "goal": {"conditions": [{"type": "flag_is_set", "flag": "never"}]},
        "carry_over": {"inventory": [], "flags": []},
    })
    for name, anchor in (("bank", None), ("far", None), ("rope", "bank"), ("lamp", "bank")):
        write(f"episode-01/things/{name}.yaml", thing(name, anchor, lit=name == "lamp"))
    write("episode-01/macros/river.yaml", {
        "macro_edge_id": "river", "from_anchor": "bank", "to_anchor": "far",
        "direction": "unidirectional", "passage_name": "rio", **(passage or {}),
    })
    write("episode-01/actions/actions.yaml", [{
        "hyper_edge_id": "blow", "name": "Blow", "priority": 1,
        "clique": {"subject": "player", "verb": "soplar", "target": "*"},
        "operators": [{"type": "FLAG", "flag": "bridge", "value": True}],
        "output": "Fuuu.", **(action or {}),
    }])
    return root


def play(world: Path):
    session = build_session(world)
    events: list = []
    session.event_bus.subscribe("*", events.append)
    return session, events


def errors(events: list) -> list[dict]:
    return [e.payload for e in events if e.type == "error_output"]


@pytest.mark.parametrize("bridge,rope,crosses", [
    (False, False, False), (True, False, True), (False, True, True), (True, True, True),
])
def test_a_passage_with_an_alternative(tmp_path, bridge, rope, crosses):
    session, events = play(build(tmp_path, {"when": ROPE_OR_BRIDGE}))
    session.state.set_flag("bridge", bridge)
    if rope:
        session.state.get_entity("rope").spatial_anchor = "hero"
    session.orchestrator.execute_turn("ir rio")
    hero = session.state.get_entity("hero")
    assert hero.spatial_anchor == ("far" if crosses else "bank")
    assert errors(events) == ([] if crosses else [{
        "error_code": "blocked",
        "data": {"passage_name": "rio", "gate_code": "condition", "crossing": True},
        "protagonist_id": "hero",
    }])


def test_a_failed_condition_can_be_fatal(tmp_path):
    world = build(tmp_path, {"when": ROPE_OR_BRIDGE, "death_message": "Se ahoga."})
    session, events = play(world)
    session.orchestrator.execute_turn("ir rio")
    assert session.state.get_flag("player_dead") is True
    assert "game_over" in {e.type for e in events}


def test_short_fields_are_checked_before_when(tmp_path):
    session, events = play(build(tmp_path, {"when": ROPE_OR_BRIDGE, "requires_item": "lamp"}))
    session.orchestrator.execute_turn("ir rio")
    assert errors(events)[0]["data"] == {
        "passage_name": "rio", "required_item": "lamp", "gate_code": "requires_item",
        "crossing": True,
    }


def test_an_action_can_ask_about_its_target_and_its_place(tmp_path):
    session, _ = play(build(tmp_path, action={"when": [
        {"type": "entity_has_component", "entity": "@target", "component": "lit", "value": True},
        {"type": "entity_in_room", "entity": "@target", "room": "@anchor"},
    ]}))
    session.orchestrator.execute_turn("soplar rope")
    assert session.state.get_flag("bridge") is False
    session.state.get_entity("lamp").spatial_anchor = "hero"
    session.orchestrator.execute_turn("soplar lamp")
    assert session.state.get_flag("bridge") is False
    session.state.get_entity("lamp").spatial_anchor = "bank"
    session.orchestrator.execute_turn("soplar lamp")
    assert session.state.get_flag("bridge") is True


def test_broken_conditions_are_reported(tmp_path):
    world = build(
        tmp_path,
        {"when": [{"type": "entity_dead", "entity": "@target"}, {"type": "entity_in_room", "entity": "rope"}]},
        {"when": [{"or": [{"type": "raining"}, {"type": "entity_dead", "entity": "gost"}]}]},
    )
    assert EntityLoader(str(world)).validate_world() == [
        "Episode 'episode-01': passage 'river' condition 'entity_dead' entity '@target' does not exist",
        "Episode 'episode-01': passage 'river' condition 'entity_in_room' lacks 'room'",
        "Episode 'episode-01': action 'blow' has unknown condition type 'raining'",
        "Episode 'episode-01': action 'blow' condition 'entity_dead' entity 'gost' does not exist",
    ]


def test_a_misspelt_field_is_rejected(tmp_path):
    world = build(tmp_path, action={"wehn": []})
    with pytest.raises(ValueError, match="wehn"):
        EntityLoader(str(world)).load_hyper_edges("episode-01")


def test_the_audit_knows_the_flags_passages_ask_for(tmp_path):
    passage = {"when": [{"type": "flag_is_set", "flag": "never"}, ROPE_OR_BRIDGE[0]]}
    for world, expected in (
        (build(tmp_path / "a"), ["goal_unknown_entity"]),
        (build(tmp_path / "b", passage), []),
    ):
        loader = EntityLoader(str(world))
        report = GraphAudit(loader, loader.load_episodes()[0]).run()
        assert [
            f.category for f in report.findings if f.location.startswith("goal:")
        ] == expected


def test_priority_may_be_left_out(tmp_path):
    root = build(tmp_path)
    clique = {"subject": "player", "verb": "soplar"}
    (root / "episode-01/actions/actions.yaml").write_text(yaml.safe_dump([
        {"hyper_edge_id": "any", "name": "Any", "clique": {**clique, "target": "*"},
         "output": "Nada."},
        {"hyper_edge_id": "lamp", "name": "Lamp", "clique": {**clique, "target": "lamp"},
         "output": "Se apaga."},
    ]), encoding="utf-8")
    assert EntityLoader(str(root)).validate_world() == []
    session, events = play(root)
    session.orchestrator.execute_turn("soplar lamp")
    session.orchestrator.execute_turn("soplar rope")
    assert [e.payload["text"] for e in events if e.type == "action_output"] == [
        "Se apaga.", "Nada.",
    ]

"""Tests for EntityLoader — YAML loading, Pydantic validation, integrity checks.

Follows world-loading spec and tdd.md §4.12.
All tests are entity-agnostic — no entity type constants or closed sets.
"""

import pytest

from fortress_engine.entities.entity import (
    Entity, CarryOver, Episode, GoalCondition, GoalConditions,
)


# ===================================================================
# Helpers — build minimal world on disk
# ===================================================================

def _write_yaml(path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def _minimal_world(tmp_path):
    """Create a valid minimal world at tmp_path.

    Layout:
        world.yaml
        episodes/episode-01.yaml
        shared/player.yaml
        episode-01/rooms/room_01.yaml
        episode-01/items/key.yaml
        episode-01/npcs/guard.yaml
        episode-01/macros/door.yaml
        episode-01/actions/pick_up.yaml
    """
    base = tmp_path / "test_world"

    _write_yaml(
        base / "world.yaml",
        """\
world_id: "test_world"
name: "Test World"
protagonists: ["hero"]
""",
    )
    _write_yaml(
        base / "episodes" / "episode-01.yaml",
        """\
id: "episode-01"
name: "The Beginning"
order: 1
description: "You awaken in a dark room."
requires: []
start_anchor: "room_01"
goal:
  conditions:
    - type: "flag_is_set"
      params:
        flag: "escaped"
  output: "You escaped!"
  side_effects: []
carry_over:
  inventory: []
  flags: []
""",
    )
    _write_yaml(
        base / "shared" / "player.yaml",
        """\
entity_id: "hero"
type: "player"
name: "Hero"
components:
  max_weight: 20
spatial_anchor: null
""",
    )
    _write_yaml(
        base / "episode-01" / "rooms" / "room_01.yaml",
        """\
entity_id: "room_01"
type: "room"
name: "A Dark Cell"
components:
  visited: false
""",
    )
    _write_yaml(
        base / "episode-01" / "annex" / "room_02.yaml",
        """\
entity_id: "room_02"
type: "room"
name: "The Hall"
""",
    )
    _write_yaml(
        base / "episode-01" / "items" / "key.yaml",
        """\
entity_id: "rusty_key"
type: "item"
name: "Rusty Key"
components:
  weight: 1
  key_id: 15
spatial_anchor: "room_01"
""",
    )
    _write_yaml(
        base / "episode-01" / "npcs" / "guard.yaml",
        """\
entity_id: "guard"
type: "npc"
name: "Guard"
components:
  hostile: true
  combat_pattern: "troll"
spatial_anchor: "room_01"
""",
    )
    _write_yaml(
        base / "episode-01" / "macros" / "doors.yaml",
        """\
- macro_edge_id: "door_to_hall"
  from_anchor: "room_01"
  to_anchor: "room_02"
  direction: "bidirectional"
  passage_name: "north"
  passage_description: "A heavy iron door."
""",
    )
    _write_yaml(
        base / "episode-01" / "actions" / "pick_up.yaml",
        """\
- hyper_edge_id: "pick_key"
  name: "Pick up key"
  priority: 10
  clique:
    subject: "player"
    verb: "coger"
    target: "rusty_key"
  operators:
    - type: "TRANSFER"
      entity: "rusty_key"
      from_container: "room_01"
      to_container: "hero"
  output: "You pick up the rusty key."
""",
    )
    return base


# ===================================================================
# __init__ — rejects non-existent path
# ===================================================================


def test_init_rejects_missing_path(tmp_path):
    """EntityLoader.__init__ raises FileNotFoundError for non-existent path."""
    from fortress_engine.entities.loader import EntityLoader

    bad_path = tmp_path / "does_not_exist"
    with pytest.raises(FileNotFoundError, match="not found"):
        EntityLoader(str(bad_path))


# ===================================================================
# load_world_config
# ===================================================================


def test_load_world_config(tmp_path):
    """load_world_config returns world.yaml contents as dict."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    loader = EntityLoader(str(base))
    config = loader.load_world_config()

    assert config["world_id"] == "test_world"
    assert config["name"] == "Test World"
    # N3: language/parser/narrator now have defaults
    assert config["language"] == "es"
    assert config["parser"] == {"plugin": "classic", "options": {}}
    assert config["narrator"] == {"plugin": "template", "options": {}}


def test_load_world_config_rejects_bad_yaml(tmp_path):
    """load_world_config raises on malformed world.yaml."""
    from fortress_engine.entities.loader import EntityLoader

    base = tmp_path / "bad_world"
    _write_yaml(base / "world.yaml", "not: valid: yaml: [")
    loader = EntityLoader(str(base))

    with pytest.raises(ValueError, match="Invalid YAML"):
        loader.load_world_config()


# ===================================================================
# load_episodes
# ===================================================================


def test_load_episodes(tmp_path):
    """load_episodes returns list of Episode dataclasses."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    loader = EntityLoader(str(base))
    episodes = loader.load_episodes()

    assert len(episodes) == 1
    ep = episodes[0]
    assert isinstance(ep, Episode)
    assert ep.id == "episode-01"
    assert ep.name == "The Beginning"
    assert ep.order == 1
    assert ep.description == "You awaken in a dark room."
    assert ep.requires == []
    assert ep.start_anchor == "room_01"
    assert isinstance(ep.goal, GoalConditions)
    assert ep.goal.output == "You escaped!"
    assert isinstance(ep.carry_over, CarryOver)


def test_load_episodes_rejects_missing_id(tmp_path):
    """load_episodes raises on episode YAML missing 'id'."""
    from fortress_engine.entities.loader import EntityLoader

    base = tmp_path / "bad"
    _write_yaml(base / "world.yaml", "world_id: test\nname: Test\n")
    (base / "episodes").mkdir(parents=True)
    _write_yaml(
        base / "episodes" / "bad.yaml",
        """\
name: "No ID"
order: 1
start_anchor: "room_01"
goal:
  conditions: []
  output: "Win!"
carry_over:
  inventory: []
  flags: []
""",
    )
    loader = EntityLoader(str(base))
    with pytest.raises(ValueError, match="id"):
        loader.load_episodes()


def test_load_episodes_skips_answers_yaml(tmp_path):
    """episodes/answers.yaml (curated per-episode mapping) is exempted from
    EpisodeYAML validation by filename: the real episode still loads and the
    mapping file never raises (solver KB file, explorer-solver change 2.1).
    """
    from fortress_engine.entities.loader import EntityLoader

    base = tmp_path / "answers_skip"
    _write_yaml(base / "world.yaml", "world_id: test\nname: Test\n")
    (base / "episodes").mkdir(parents=True)
    _write_yaml(
        base / "episodes" / "episode-01.yaml",
        """\
id: "episode-01"
name: "Ep"
order: 1
start_anchor: "r1"
goal:
  conditions: []
  output: "Win!"
carry_over:
  inventory: []
  flags: []
""",
    )
    _write_yaml(
        base / "episodes" / "answers.yaml",
        """\
episode-01:
  passwords:
    - "abrete sesamo"
  riddle_answers:
    - "el sol"
""",
    )
    loader = EntityLoader(str(base))
    episodes = loader.load_episodes()

    assert [e.id for e in episodes] == ["episode-01"]


def test_load_episodes_answers_skip_is_filename_exact(tmp_path):
    """The exemption is filename-exact: episodes/notes.yaml is still
    validated as an EpisodeYAML and raises on an invalid shape.
    """
    from fortress_engine.entities.loader import EntityLoader

    base = tmp_path / "notes_still_validated"
    _write_yaml(base / "world.yaml", "world_id: test\nname: Test\n")
    (base / "episodes").mkdir(parents=True)
    _write_yaml(
        base / "episodes" / "episode-01.yaml",
        """\
id: "episode-01"
name: "Ep"
order: 1
start_anchor: "r1"
goal:
  conditions: []
  output: "Win!"
carry_over:
  inventory: []
  flags: []
""",
    )
    _write_yaml(
        base / "episodes" / "notes.yaml",
        "just: notes\nnot: an episode\n",
    )
    loader = EntityLoader(str(base))
    with pytest.raises(ValueError, match="Invalid episode in"):
        loader.load_episodes()


# ===================================================================
# load_shared_entities
# ===================================================================


def test_load_shared_entities(tmp_path):
    """load_shared_entities returns Entity objects from shared/."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    loader = EntityLoader(str(base))
    entities = loader.load_shared_entities()

    assert len(entities) == 1
    hero = entities[0]
    assert isinstance(hero, Entity)
    assert hero.entity_id == "hero"
    assert hero.type == "player"
    assert hero.name == "Hero"
    assert hero.components == {"max_weight": 20}
    assert hero.spatial_anchor is None


def test_load_shared_entities_empty_if_no_shared_dir(tmp_path):
    """load_shared_entities returns [] if shared/ doesn't exist."""
    from fortress_engine.entities.loader import EntityLoader

    base = tmp_path / "minimal"
    _write_yaml(base / "world.yaml", "world_id: test\nname: Test\n")
    (base / "episodes").mkdir(parents=True)
    _write_yaml(
        base / "episodes" / "ep-01.yaml",
        """\
id: "ep-01"
name: "Ep"
order: 1
start_anchor: "r1"
goal:
  conditions: []
  output: "Win!"
carry_over:
  inventory: []
  flags: []
""",
    )
    loader = EntityLoader(str(base))
    entities = loader.load_shared_entities()
    assert entities == []


def test_load_shared_entities_list_form(tmp_path):
    """A shared YAML file containing a LIST of entities loads every entry."""
    from fortress_engine.entities.loader import EntityLoader

    base = tmp_path / "shared_list_world"
    _write_yaml(base / "world.yaml", "world_id: test\nname: Test\n")
    (base / "episodes").mkdir(parents=True)
    _write_yaml(
        base / "episodes" / "ep-01.yaml",
        """\
id: "ep-01"
name: "Ep"
order: 1
start_anchor: "r1"
goal:
  conditions: []
  output: "Win!"
carry_over:
  inventory: []
  flags: []
""",
    )
    (base / "shared").mkdir(parents=True)
    _write_yaml(
        base / "shared" / "npcs.yaml",
        """\
- entity_id: "alice"
  type: "npc"
  name: "Alice"
  components: {}
  spatial_anchor: null
- entity_id: "bob"
  type: "npc"
  name: "Bob"
  components: {}
  spatial_anchor: null
""",
    )
    loader = EntityLoader(str(base))
    entities = loader.load_shared_entities()
    assert [e.entity_id for e in entities] == ["alice", "bob"]
    assert all(e.type == "npc" for e in entities)



# ===================================================================
# load_rooms
# ===================================================================


def test_load_rooms(tmp_path):
    """load_rooms returns Entity objects from episode-XX/rooms/."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    loader = EntityLoader(str(base))
    rooms = loader.load_rooms("episode-01")

    assert len(rooms) == 1
    room = rooms[0]
    assert isinstance(room, Entity)
    assert room.entity_id == "room_01"
    assert room.type == "room"
    assert room.name == "A Dark Cell"


# ===================================================================
# load_items
# ===================================================================


def test_load_items(tmp_path):
    """load_items returns Entity objects from episode-XX/items/."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    loader = EntityLoader(str(base))
    items = loader.load_items("episode-01")

    assert len(items) == 1
    item = items[0]
    assert item.entity_id == "rusty_key"
    assert item.type == "item"
    assert item.spatial_anchor == "room_01"


# ===================================================================
# load_npcs
# ===================================================================


def test_load_npcs(tmp_path):
    """load_npcs returns Entity objects from episode-XX/npcs/."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    loader = EntityLoader(str(base))
    npcs = loader.load_npcs("episode-01")

    assert len(npcs) == 1
    npc = npcs[0]
    assert npc.entity_id == "guard"
    assert npc.type == "npc"


# ===================================================================
# EntityYAML rejects missing entity_id
# ===================================================================


def test_entity_yaml_rejects_missing_entity_id(tmp_path):
    """EntityYAML rejects YAML missing entity_id field."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    _write_yaml(
        base / "episode-01" / "items" / "bad_item.yaml",
        """\
type: "item"
name: "Bad Item"
""",
    )
    loader = EntityLoader(str(base))

    with pytest.raises(ValueError, match="entity_id"):
        loader.load_items("episode-01")


# ===================================================================
# load_macro_edges
# ===================================================================


def test_load_macro_edges(tmp_path):
    """load_macro_edges returns MacroEdge objects (bidirectional expands)."""
    from fortress_engine.entities.loader import EntityLoader
    from fortress_engine.engine.graph import MacroEdge

    base = _minimal_world(tmp_path)
    loader = EntityLoader(str(base))
    edges = loader.load_macro_edges("episode-01")

    # door_to_hall is bidirectional -> forward + reverse.
    assert len(edges) == 2
    edge = next(e for e in edges if e.macro_edge_id == "door_to_hall")
    assert isinstance(edge, MacroEdge)
    assert edge.requires_text is None
    assert edge.from_anchor == "room_01"
    assert edge.to_anchor == "room_02"
    reverse = next(e for e in edges if e.macro_edge_id == "door_to_hall_reverse")
    assert reverse.from_anchor == "room_02"
    assert reverse.to_anchor == "room_01"


def test_load_macro_edges_rejects_legacy_connection_type(tmp_path):
    """A world YAML that still writes connection_type FAILS loudly at load
    time instead of being silently dropped."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    _write_yaml(
        base / "episode-01" / "macros" / "legacy_door.yaml",
        """\
- macro_edge_id: "legacy_door"
  connection_type: "password"
  from_anchor: "room_01"
  to_anchor: "room_02"
  direction: "bidirectional"
  passage_name: "north"
  password: "ábrete sésamo"
  open: false
""",
    )
    loader = EntityLoader(str(base))

    with pytest.raises(ValueError, match="connection_type"):
        loader.load_macro_edges("episode-01")


def test_load_macro_edges_maps_generic_predicates(tmp_path):
    """MacroEdgeYAML maps the generic predicate fields onto the dataclass."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    _write_yaml(
        base / "episode-01" / "macros" / "gated_door.yaml",
        """\
- macro_edge_id: "gated_door"
  from_anchor: "room_01"
  to_anchor: "room_02"
  direction: "bidirectional"
  passage_name: "este"
  question: "¿Qué es?"
  requires_text: "el sol"
  requires_item: "antorcha"
  forbids_item: "espada"
  requires_flag: "knows_secret"
  forbids_flag: "darkness_remains"
  death_message: "Has muerto."
  open: false
""",
    )
    loader = EntityLoader(str(base))
    edges = loader.load_macro_edges("episode-01")

    gated = [e for e in edges if e.macro_edge_id == "gated_door"]
    assert len(gated) == 1
    edge = gated[0]
    assert edge.question == "¿Qué es?"
    assert edge.requires_text == "el sol"
    assert edge.requires_item == "antorcha"
    assert edge.forbids_item == "espada"
    assert edge.requires_flag == "knows_secret"
    assert edge.forbids_flag == "darkness_remains"
    assert edge.death_message == "Has muerto."
    assert edge.open is False


def test_load_macro_edges_expands_bidirectional(tmp_path):
    """A bidirectional edge yields a reverse copy with swapped anchors and
    copied predicates/outcomes (TDD:198 / GDD:261 semantics)."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    _write_yaml(
        base / "episode-01" / "macros" / "bi_door.yaml",
        """\
- macro_edge_id: "bi_door"
  from_anchor: "room_01"
  to_anchor: "room_02"
  direction: "bidirectional"
  passage_name: "pasillo"
  requires_text: "el sol"
  open: false
""",
    )
    loader = EntityLoader(str(base))
    edges = loader.load_macro_edges("episode-01")

    forward = [e for e in edges if e.macro_edge_id == "bi_door"]
    reverse = [e for e in edges if e.macro_edge_id == "bi_door_reverse"]
    assert len(forward) == 1
    assert len(reverse) == 1

    fwd = forward[0]
    rev = reverse[0]
    assert rev.from_anchor == fwd.to_anchor
    assert rev.to_anchor == fwd.from_anchor
    assert rev.passage_name == fwd.passage_name
    # Predicates/outcomes copied.
    assert rev.requires_text == fwd.requires_text
    assert rev.open == fwd.open
    assert rev.direction == "bidirectional"


def test_load_macro_edges_keeps_unidirectional_single_sided(tmp_path):
    """A unidirectional edge does NOT gain a reverse route."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    _write_yaml(
        base / "episode-01" / "macros" / "one_way.yaml",
        """\
- macro_edge_id: "one_way"
  from_anchor: "room_01"
  to_anchor: "room_02"
  direction: "unidirectional"
  passage_name: "salida"
  open: true
""",
    )
    loader = EntityLoader(str(base))
    edges = loader.load_macro_edges("episode-01")

    one_way = [e for e in edges if e.macro_edge_id == "one_way"]
    assert len(one_way) == 1
    assert len([e for e in edges if e.macro_edge_id == "one_way_reverse"]) == 0


def test_load_macro_edges_skips_existing_reverse(tmp_path):
    """When a reverse declaration already exists, no duplicate is created."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    _write_yaml(
        base / "episode-01" / "macros" / "bi_pair.yaml",
        """\
- macro_edge_id: "bi_a"
  from_anchor: "room_01"
  to_anchor: "room_02"
  direction: "bidirectional"
  passage_name: "pasillo"
  open: true
- macro_edge_id: "bi_b"
  from_anchor: "room_02"
  to_anchor: "room_01"
  direction: "bidirectional"
  passage_name: "pasillo"
  open: true
""",
    )
    loader = EntityLoader(str(base))
    edges = loader.load_macro_edges("episode-01")

    # The minimal world also provides door_to_hall + its reverse; the pair
    # bi_a/bi_b is kept as declared with NO auto-generated third copy.
    bi_ids = {e.macro_edge_id for e in edges if e.macro_edge_id.startswith("bi_")}
    assert bi_ids == {"bi_a", "bi_b"}


# ===================================================================
# load_hyper_edges
# ===================================================================


def test_load_hyper_edges(tmp_path):
    """load_hyper_edges returns HyperEdge objects."""
    from fortress_engine.entities.loader import EntityLoader
    from fortress_engine.engine.graph import HyperEdge

    base = _minimal_world(tmp_path)
    loader = EntityLoader(str(base))
    edges = loader.load_hyper_edges("episode-01")

    assert len(edges) == 1
    edge = edges[0]
    assert isinstance(edge, HyperEdge)
    assert edge.hyper_edge_id == "pick_key"
    assert edge.name == "Pick up key"
    assert edge.priority == 10
    assert edge.clique.verb == "coger"
    assert edge.clique.target == "rusty_key"
    assert edge.output == "You pick up the rusty key."
    assert len(edge.operators) == 1


def test_load_hyper_edges_recursive_subdirs(tmp_path):
    """HyperEdge loading scans nested action directories recursively."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    _write_yaml(
        base / "episode-01" / "actions" / "bonus" / "hidden.yaml",
        """\
- hyper_edge_id: "hidden_action"
  name: "Hidden"
  priority: 1
  clique:
    verb: "buscar"
    target: "*"
  operators: []
  output: "Nothing here."
""",
    )
    loader = EntityLoader(str(base))
    edges = loader.load_hyper_edges("episode-01")

    assert len(edges) == 2
    ids = {e.hyper_edge_id for e in edges}
    assert ids == {"pick_key", "hidden_action"}


# ===================================================================
# load_episode_data
# ===================================================================


def test_load_episode_data(tmp_path):
    """load_episode_data returns a dict with rooms, items, npcs, macro_edges, hyper_edges."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    loader = EntityLoader(str(base))
    episodes = loader.load_episodes()
    data = loader.load_episode_data("episode-01", episodes[0])

    assert set(data.keys()) == {"entities", "macro_edges", "hyper_edges"}
    assert {e.type for e in data["entities"]} == {"room", "item", "npc"}
    assert len(data["entities"]) == 4
    assert len(data["macro_edges"]) == 2  # bidirectional forward + reverse
    assert len(data["hyper_edges"]) == 1


# ===================================================================
# validate_world
# ===================================================================


def test_validate_world_valid(tmp_path):
    """validate_world returns empty list for a valid world."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    loader = EntityLoader(str(base))
    problems = loader.validate_world()

    assert problems == []


def test_validate_world_missing_start_anchor_room(tmp_path):
    """validate_world detects start_anchor that does not exist."""
    from fortress_engine.entities.loader import EntityLoader

    base = tmp_path / "bad"
    _write_yaml(
        base / "world.yaml", "world_id: test\nname: Test\nprotagonists: [hero]\n"
    )
    _write_yaml(
        base / "shared" / "hero.yaml", "entity_id: hero\ntype: x\nname: Hero\n"
    )
    _write_yaml(
        base / "episodes" / "ep-01.yaml",
        """\
id: "ep-01"
name: "Ep"
order: 1
start_anchor: "missing_room"
goal:
  conditions: []
  output: "Win"
carry_over:
  inventory: []
  flags: []
""",
    )
    (base / "ep-01" / "rooms").mkdir(parents=True)
    (base / "ep-01" / "items").mkdir(parents=True)
    (base / "ep-01" / "npcs").mkdir(parents=True)
    (base / "ep-01" / "macros").mkdir(parents=True)
    (base / "ep-01" / "actions").mkdir(parents=True)

    loader = EntityLoader(str(base))
    problems = loader.validate_world()

    assert problems == [
        "Episode 'ep-01': start_anchor 'missing_room' does not exist"
    ]


def test_validate_world_dangling_spatial_anchor(tmp_path):
    """validate_world reports exactly the dangling spatial_anchor problem.

    The assertion is exact — it must fail if the dangling-reference validator
    is removed (empty list) or if any unrelated problem is reported alongside
    the expected one.
    """
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    _write_yaml(
        base / "episode-01" / "items" / "floating.yaml",
        """\
entity_id: "floating_item"
type: "item"
name: "Floating"
spatial_anchor: "nonexistent_room"
""",
    )
    loader = EntityLoader(str(base))
    problems = loader.validate_world()

    assert problems == [
        "Episode 'episode-01': entity 'floating_item' "
        "has dangling spatial_anchor 'nonexistent_room'"
    ]


def test_validate_world_duplicate_hyper_edge_priority(tmp_path):
    """validate_world reports exactly the duplicate (verb, target, priority) warning.

    The edge file is named ``z_dup_pick.yaml`` so it loads after ``pick_up.yaml``
    (glob is lexicographically sorted), making the reported edge order
    deterministic: 'pick_key' first, 'dup_pick' second. The assertion is exact —
    it must fail if the duplicate detector is removed.
    """
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    _write_yaml(
        base / "episode-01" / "actions" / "z_dup_pick.yaml",
        """\
- hyper_edge_id: "dup_pick"
  name: "Duplicate"
  priority: 10
  clique:
    verb: "coger"
    target: "rusty_key"
  operators: []
  output: "Duplicate."
""",
    )
    loader = EntityLoader(str(base))
    problems = loader.validate_world()

    assert problems == [
        "Episode 'episode-01': actions 'pick_key' and 'dup_pick' share "
        "priority 10 for (verb='coger', target='rusty_key')"
    ]


# ===================================================================
# Additional coverage triangulation tests
# ===================================================================


def test_world_config_missing_file_raises(tmp_path):
    """load_world_config raises FileNotFoundError when world.yaml is absent."""
    from fortress_engine.entities.loader import EntityLoader

    base = tmp_path / "empty_world"
    base.mkdir()
    loader = EntityLoader(str(base))

    with pytest.raises(FileNotFoundError, match="world.yaml"):
        loader.load_world_config()


def test_load_episodes_empty_when_no_episodes_dir(tmp_path):
    """load_episodes returns [] when episodes/ directory doesn't exist."""
    from fortress_engine.entities.loader import EntityLoader

    base = tmp_path / "bare_world"
    base.mkdir()
    _write_yaml(base / "world.yaml", "world_id: test\nname: Test\n")
    loader = EntityLoader(str(base))
    episodes = loader.load_episodes()

    assert episodes == []


def test_load_macro_edges_empty_when_no_macros_dir(tmp_path):
    """load_macro_edges returns [] when macros/ doesn't exist."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    # Remove macros dir
    import shutil
    shutil.rmtree(base / "episode-01" / "macros")
    loader = EntityLoader(str(base))
    edges = loader.load_macro_edges("episode-01")

    assert edges == []


def test_load_hyper_edges_empty_when_no_actions_dir(tmp_path):
    """load_hyper_edges returns [] when actions/ doesn't exist."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    import shutil
    shutil.rmtree(base / "episode-01" / "actions")
    loader = EntityLoader(str(base))
    edges = loader.load_hyper_edges("episode-01")

    assert edges == []


def test_load_single_macro_edge_not_list(tmp_path):
    """MacroEdge loaded from a file with a single dict (not a list)."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    _write_yaml(
        base / "episode-01" / "macros" / "single_door.yaml",
        """\
macro_edge_id: "single_door"
from_anchor: "room_01"
to_anchor: "room_03"
direction: "unidirectional"
passage_name: "up"
""",
    )
    loader = EntityLoader(str(base))
    edges = loader.load_macro_edges("episode-01")

    # door_to_hall (bidirectional -> 2) + single_door (unidirectional -> 1).
    assert len(edges) == 3
    single = [e for e in edges if e.macro_edge_id == "single_door"]
    assert len(single) == 1
    assert single[0].to_anchor == "room_03"


def test_load_single_hyper_edge_not_list(tmp_path):
    """HyperEdge loaded from a file with a single dict (not a list)."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    _write_yaml(
        base / "episode-01" / "actions" / "single_edge.yaml",
        """\
hyper_edge_id: "single_edge"
name: "Single"
priority: 5
clique:
  verb: "mirar"
  target: "*"
operators: []
output: "You look around."
""",
    )
    loader = EntityLoader(str(base))
    edges = loader.load_hyper_edges("episode-01")

    assert len(edges) == 2  # original list + single dict
    single = [e for e in edges if e.hyper_edge_id == "single_edge"]
    assert len(single) == 1


def test_load_single_entity_not_list(tmp_path):
    """Entity loaded from a file with a single dict (not a list)."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    _write_yaml(
        base / "episode-01" / "items" / "single_item.yaml",
        """\
entity_id: "single_gem"
type: "item"
name: "Gem"
components:
  weight: 2
spatial_anchor: "room_01"
""",
    )
    loader = EntityLoader(str(base))
    items = loader.load_items("episode-01")

    assert len(items) == 2  # original + single dict
    gem = [i for i in items if i.entity_id == "single_gem"]
    assert len(gem) == 1


def test_load_episodes_with_composite_goal(tmp_path):
    """Episode with composite and/or goal conditions loads correctly."""
    from fortress_engine.entities.loader import EntityLoader

    base = tmp_path / "comp_world"
    _write_yaml(base / "world.yaml", "world_id: test\nname: Test\n")
    (base / "episodes").mkdir(parents=True)
    _write_yaml(
        base / "episodes" / "ep-01.yaml",
        """\
id: "ep-01"
name: "Composite Episode"
order: 1
start_anchor: "room_01"
goal:
  conditions:
    - and:
        - type: "flag_is_set"
          params:
            flag: "door_open"
        - type: "entity_dead"
          params:
            entity: "wolf"
    - type: "entity_in_room"
      params:
        entity: "hero"
        room: "room_01"
  output: "You did it!"
carry_over:
  inventory: []
  flags: []
""",
    )
    (base / "shared").mkdir(parents=True)
    (base / "ep-01").mkdir(parents=True)
    for d in ["rooms", "items", "npcs", "macros", "actions"]:
        (base / "ep-01" / d).mkdir(parents=True)
    _write_yaml(
        base / "ep-01" / "rooms" / "room_01.yaml",
        "entity_id: room_01\ntype: room\nname: Start\n",
    )

    loader = EntityLoader(str(base))
    episodes = loader.load_episodes()

    assert len(episodes) == 1
    ep = episodes[0]
    assert len(ep.goal.conditions) == 2
    # First is composite (and), second is atomic
    assert ep.goal.conditions[0] == {
        "and": [
            GoalCondition("flag_is_set", {"flag": "door_open"}),
            GoalCondition("entity_dead", {"entity": "wolf"}),
        ]
    }
    assert isinstance(ep.goal.conditions[1], GoalCondition)


def test_load_entities_as_list(tmp_path):
    """Entity YAML file containing a list of entities."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    _write_yaml(
        base / "episode-01" / "items" / "list_items.yaml",
        """\
- entity_id: "gem_a"
  type: "item"
  name: "Gem A"
  components:
    weight: 1
  spatial_anchor: "room_01"
- entity_id: "gem_b"
  type: "item"
  name: "Gem B"
  components:
    weight: 2
  spatial_anchor: "room_01"
""",
    )
    loader = EntityLoader(str(base))
    items = loader.load_items("episode-01")

    assert len(items) == 3  # original key + gem_a + gem_b
    ids = {i.entity_id for i in items}
    assert ids == {"rusty_key", "gem_a", "gem_b"}


def test_load_episodes_with_flat_goal_format(tmp_path):
    """Episode with flat-format goal conditions (no 'params' key)."""
    from fortress_engine.entities.loader import EntityLoader

    base = tmp_path / "flat_world"
    _write_yaml(base / "world.yaml", "world_id: test\nname: Test\n")
    (base / "episodes").mkdir(parents=True)
    _write_yaml(
        base / "episodes" / "ep-01.yaml",
        """\
id: "ep-01"
name: "Flat Episode"
order: 1
start_anchor: "room_01"
goal:
  conditions:
    - type: "entity_in_room"
      entity: "hero"
      room: "room_01"
  output: "Victory"
carry_over:
  inventory: []
  flags: []
""",
    )
    (base / "shared").mkdir(parents=True)
    (base / "ep-01").mkdir(parents=True)
    for d in ["rooms", "items", "npcs", "macros", "actions"]:
        (base / "ep-01" / d).mkdir(parents=True)
    _write_yaml(
        base / "ep-01" / "rooms" / "room_01.yaml",
        "entity_id: room_01\ntype: room\nname: Start\n",
    )

    loader = EntityLoader(str(base))
    episodes = loader.load_episodes()

    assert len(episodes) == 1
    ep = episodes[0]
    cond = ep.goal.conditions[0]
    assert isinstance(cond, GoalCondition)
    assert cond.type == "entity_in_room"
    assert cond.params == {"entity": "hero", "room": "room_01"}


def test_load_episodes_rejects_string_goal_condition(tmp_path):
    """A goal entry that is not a mapping is an authoring error, not a no-op."""
    from fortress_engine.entities.loader import EntityLoader

    base = _minimal_world(tmp_path)
    episode = base / "episodes" / "episode-01.yaml"
    episode.write_text(
        episode.read_text().replace(
            "  conditions:\n", '  conditions:\n    - "just a string"\n'
        )
    )

    with pytest.raises(ValueError, match="valid dictionary"):
        EntityLoader(str(base)).load_episodes()


@pytest.mark.parametrize("declared_reverse", [False, True])
def test_bidirectional_loading_copies_fields_and_preserves_authored_edges(tmp_path, declared_reverse, capsys):
    from dataclasses import asdict
    import yaml
    from fortress_engine.entities.loader import EntityLoader

    forward = dict(
        macro_edge_id="door", from_anchor="a", to_anchor="b",
        direction="bidirectional", passage_name="Puerta", crossing_text="Cruje.", revealed_by="hallada",
        when=[{"type": "flag_is_set", "params": {"flag": "lista"}}],
        position=3,
        passage_description="Piedra.",
        question="¿Quién?", requires_text="ábrete", requires_item="key",
        forbids_item="sword", requires_flag="ready", forbids_flag="curse",
        death_message="Has muerto.", refusal="Vete.", open=False,
    )
    reverse = {**forward, "macro_edge_id": "authored", "from_anchor": "b",
               "to_anchor": "a", "passage_description": "Otro lado."}
    # Separate files ensure deduplication considers all declarations, not just
    # the file currently being read. Directed edges and self-loops stay intact.
    _write_yaml(tmp_path / "ep/macros/a.yaml", yaml.safe_dump(forward))
    others = [dict(macro_edge_id="loop", from_anchor="a", to_anchor="a",
                   direction="bidirectional", passage_name="loop"),
              dict(macro_edge_id="exit", from_anchor="a", to_anchor="b",
                   direction="unidirectional", passage_name="exit")]
    if declared_reverse:
        others.append(reverse)
    _write_yaml(tmp_path / "ep/macros/z.yml", yaml.safe_dump(others))
    loader = EntityLoader(str(tmp_path))
    edges = loader.load_macro_edges("ep")
    assert [e.macro_edge_id for e in edges] == (
        ["door", "loop", "exit", "authored"] if declared_reverse
        else ["door", "loop", "exit", "door_reverse"]
    )
    assert asdict(edges[0]) == forward
    expected = reverse if declared_reverse else {
        **forward, "macro_edge_id": "door_reverse", "from_anchor": "b", "to_anchor": "a"
    }
    assert asdict(edges[-1]) == expected
    edges[-1].open = True
    assert edges[0].open is False
    assert [asdict(e) for e in loader.load_macro_edges("ep")][-1] == expected
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", "")


_ANSWERS_YAML = (
    "episode-01:\n"
    "  passwords: [clave]\n"
    "  riddle_answers: [respuesta]\n"
)


def _episode_file(episode_id: str, order: int) -> str:
    return (
        f'id: "{episode_id}"\n'
        f'name: "Episode {order}"\n'
        f"order: {order}\n"
        "requires: []\n"
        'start_anchor: "room_01"\n'
        "goal:\n"
        "  conditions: []\n"
        '  output: "Win!"\n'
        "carry_over:\n"
        "  inventory: []\n"
        "  flags: []\n"
    )


def _episodes_world(tmp_path, name, extra_files=None):
    base = tmp_path / name
    _write_yaml(base / "world.yaml", "world_id: test\nname: Test\n")
    _write_yaml(base / "episodes" / "episode-01.yaml", _episode_file("episode-01", 1))
    _write_yaml(base / "episodes" / "episode-02.yaml", _episode_file("episode-02", 2))
    for filename, content in (extra_files or {}).items():
        _write_yaml(base / "episodes" / filename, content)
    return base


def test_load_episodes_skips_answers_yaml_exactly(tmp_path):
    """A world with episodes/answers.yaml loads exactly the same episodes."""
    from fortress_engine.entities.loader import EntityLoader

    without = EntityLoader(str(_episodes_world(tmp_path, "plain"))).load_episodes()
    with_answers = EntityLoader(
        str(_episodes_world(tmp_path, "curated", {"answers.yaml": _ANSWERS_YAML}))
    ).load_episodes()

    assert [e.id for e in without] == ["episode-01", "episode-02"]
    assert with_answers == without
    assert [e.id for e in with_answers] == ["episode-01", "episode-02"]


def test_load_episodes_answers_yaml_sorts_between_episodes_without_effect(tmp_path):
    """answers.yaml sorts between names but never shifts or drops episodes."""
    from fortress_engine.entities.loader import EntityLoader

    base = _episodes_world(tmp_path, "mid")
    _write_yaml(base / "episodes" / "aaa.yaml", _episode_file("aaa", 0))
    _write_yaml(base / "episodes" / "zzz.yaml", _episode_file("zzz", 3))
    _write_yaml(base / "episodes" / "answers.yaml", _ANSWERS_YAML)

    ids = [e.id for e in EntityLoader(str(base)).load_episodes()]

    assert ids == ["aaa", "episode-01", "episode-02", "zzz"]


def test_load_episodes_only_answers_yaml_yields_no_episodes(tmp_path):
    """An episodes/ dir holding only answers.yaml has no episodes."""
    from fortress_engine.entities.loader import EntityLoader

    base = tmp_path / "only_answers"
    _write_yaml(base / "world.yaml", "world_id: test\nname: Test\n")
    _write_yaml(base / "episodes" / "answers.yaml", _ANSWERS_YAML)

    assert EntityLoader(str(base)).load_episodes() == []


def test_load_episodes_answers_yaml_content_is_never_parsed(tmp_path):
    """The exempt file is skipped before parsing, even if it is invalid YAML."""
    from fortress_engine.entities.loader import EntityLoader

    base = _episodes_world(
        tmp_path, "broken", {"answers.yaml": "episode-01: [unclosed\n"}
    )

    assert [e.id for e in EntityLoader(str(base)).load_episodes()] == [
        "episode-01",
        "episode-02",
    ]


@pytest.mark.parametrize(
    "filename",
    ["answers.yml", "Answers.yaml", "answers-extra.yaml", "my-answers.yaml", "answer.yaml"],
)
def test_load_episodes_other_non_episode_yaml_still_fails(tmp_path, filename):
    """Only the exact filename answers.yaml is exempt; others still validate."""
    from fortress_engine.entities.loader import EntityLoader

    base = _episodes_world(tmp_path, "strict", {filename: _ANSWERS_YAML})

    with pytest.raises(ValueError) as excinfo:
        EntityLoader(str(base)).load_episodes()

    message = str(excinfo.value)
    assert message.startswith("Invalid episode in ")
    assert str(base / "episodes" / filename) in message


def test_load_episodes_answers_yaml_in_subdirectory_is_not_exempt(tmp_path):
    """A nested answers.yaml is outside the non-recursive episodes glob."""
    from fortress_engine.entities.loader import EntityLoader

    base = _episodes_world(tmp_path, "nested")
    _write_yaml(base / "episodes" / "sub" / "answers.yaml", _ANSWERS_YAML)

    assert [e.id for e in EntityLoader(str(base)).load_episodes()] == [
        "episode-01",
        "episode-02",
    ]


# ===================================================================
# Reading and the garbage collector
# ===================================================================


@pytest.mark.parametrize("was_on", [True, False])
@pytest.mark.parametrize("broken", [True, False])
def test_reading_actions_leaves_the_collector_as_it_was(
    tmp_path, monkeypatch, was_on, broken
):
    import gc

    from fortress_engine.entities import loader

    base = _minimal_world(tmp_path)
    if broken:
        _write_yaml(base / "episode-01" / "actions" / "bad.yaml", "a: [")
    while_reading = []
    read = loader._load_yaml

    def spy(path):
        while_reading.append(gc.isenabled())
        return read(path)

    monkeypatch.setattr(loader, "_load_yaml", spy)
    before = gc.isenabled()
    (gc.enable if was_on else gc.disable)()
    try:
        if broken:
            with pytest.raises(ValueError, match="^Invalid YAML in "):
                loader.EntityLoader(str(base)).load_hyper_edges("episode-01")
        else:
            loader.EntityLoader(str(base)).load_hyper_edges("episode-01")
        after = gc.isenabled()
    finally:
        (gc.enable if before else gc.disable)()
    assert after is was_on
    assert while_reading and not any(while_reading)

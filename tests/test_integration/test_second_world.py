"""The engine is world-agnostic: a second world, nothing like Fortaleza.

``worlds/el_faro`` uses other entity types and directories, two protagonists
that need each other and its own defeat flag.  It must be playable from start
to finish with no engine change.
"""

from pathlib import Path

import pytest

from fortress_engine.engine.session import GameSession, build_session
from fortress_engine.entities.loader import EntityLoader

_WORLD = Path(__file__).resolve().parents[2] / "worlds" / "el_faro"
_COMMANDS = [
    line
    for line in (_WORLD / "walkthrough.txt").read_text("utf-8").splitlines()
    if line and not line.startswith("#")
]


@pytest.fixture
def game():
    said: list[str] = []
    session = build_session(_WORLD, output=said.append)
    events: list = []
    session.event_bus.subscribe("*", events.append)
    return session, events, said


def _play(session: GameSession, *commands: str) -> None:
    for command in commands:
        session.orchestrator.execute_turn(command)


def _where(session: GameSession, entity_id: str) -> str | None:
    return session.state.get_entity(entity_id).spatial_anchor


def test_world_is_valid():
    assert EntityLoader(str(_WORLD)).validate_world() == []


def test_start_uses_only_what_the_world_declares(game):
    session, _, said = game
    assert session.state.player_controlled_entities == ["nadia", "bruno"]
    assert session.state.active_protagonist_id == "nadia"
    assert _where(session, "nadia") == "playa"
    assert _where(session, "bruno") == "sala_de_maquinas"
    assert [text.splitlines()[0] for text in said] == [
        "La noche sin luz",
        "Entras en la playa.",
    ]


def test_walkthrough_completes_the_world_without_a_single_error(game):
    session, events, said = game
    for command in _COMMANDS[:-1]:
        _play(session, command)
        assert "game_completed" not in {e.type for e in events}, command

    _play(session, _COMMANDS[-1])

    assert [e for e in events if e.type == "error_output"] == []
    completed = [e for e in events if e.type == "game_completed"]
    assert len(completed) == 1
    assert completed[0].payload["world_id"] == "el_faro"
    assert said[-2:] == [
        "El haz de luz barre la noche. El carguero vira a tiempo: "
        "lo habéis conseguido, juntos.",
        "Has completado la aventura.",
    ]


def test_each_protagonist_has_its_own_capacity(game):
    session, events, said = game
    _play(
        session,
        "tomar llave",
        "ir puerta",
        "ir trampilla diciendo marea alta",
        "tomar bateria",
    )
    assert _where(session, "bateria") == "sala_de_maquinas"
    assert said[-1] == "Usted no puede cargar con eso."

    _play(session, "cambiar a bruno", "tomar bateria")
    assert _where(session, "bateria") == "bruno"


def test_action_reserved_to_one_protagonist(game):
    session, events, _ = game
    for item in ("bateria", "cable"):
        session.state.get_entity(item).spatial_anchor = "nadia"

    _play(session, "conectar bateria con cable")

    assert events[-2].type == "error_output"
    assert events[-2].payload["error_code"] == "no_action"
    assert _where(session, "circuito") is None


def test_defeat_uses_the_flag_of_the_world(game):
    session, events, said = game
    _play(session, "ir olas")

    assert session.state.flag_book == {"naufragio": True}
    assert [e.payload["reason"] for e in events if e.type == "game_over"] == [
        "player_death"
    ]
    assert said[-1] == "Las olas te arrastran contra las rocas.\nFin del juego."


def test_closed_passage_asks_its_question(game):
    session, _, said = game
    _play(session, "tomar llave", "ir puerta", "ir trampilla")
    assert said[-1] == "La trampilla susurra: «¿Qué anuncia la luna llena?»"


def test_inventory_of_the_active_protagonist(game):
    session, events, said = game
    _play(session, "inventario", "tomar llave", "tomar trapo", "inventario")

    assert said[-1] == "Tienes: llave, trapo."
    listed = [e.payload for e in events if e.type == "inventory_listed"]
    assert listed == [
        {
            "items": "",
            "entity_ids": [],
            "weight": 0,
            "weighed_items": "",
            "weighed_lines": "",
            "remaining": 10,
        },
        {
            "items": "llave, trapo",
            "entity_ids": ["llave", "trapo"],
            "weight": 2,
            "weighed_items": "llave (1), trapo (1)",
            "weighed_lines": "llave (1)\ntrapo (1)",
            "remaining": 8,
        },
    ]
    assert session.state.turn_number == 2  # listing costs no turn


def test_world_messages_reach_the_narrator(game):
    session, _, said = game
    _play(session, "bailar")
    assert said[-1] == "No conoces la palabra «bailar»."
    _play(session, "usar")
    assert said[-1] == "No se te ocurre cómo hacer eso."


def test_goal_side_effects_run_on_completion(game):
    session, events, _ = game
    goal = session.orchestrator._goal_evaluator._conditions
    goal.side_effects = [{"type": "FLAG", "flag": "epilogo", "value": True}]

    _play(session, *_COMMANDS)

    assert session.state.get_flag("epilogo") is True
    types = [e.type for e in events]
    last_flag = max(i for i, t in enumerate(types) if t == "flag_set")
    assert events[last_flag].payload["flag_name"] == "epilogo"
    assert last_flag < types.index("episode_completed")


def test_session_rejects_a_world_without_protagonists(tmp_path):
    (tmp_path / "world.yaml").write_text("world_id: w\nname: W\n")
    with pytest.raises(ValueError, match="^the world has no episodes$"):
        build_session(tmp_path)
    (tmp_path / "episodes").mkdir()
    (tmp_path / "episodes" / "e.yaml").write_text(
        "id: e\nname: E\norder: 1\nstart_anchor: a\n"
        "goal: {conditions: []}\ncarry_over: {}\n"
    )
    with pytest.raises(ValueError, match="^world.yaml declares no protagonists$"):
        build_session(tmp_path)


def test_plugin_override_by_name_beats_the_world():
    from fortress_engine.plugins.factory import PluginNotFoundError

    with pytest.raises(PluginNotFoundError, match="^Plugin 'ghost' not found"):
        build_session(_WORLD, narrator_name="ghost")


def test_episode_without_directory_has_no_entities():
    assert EntityLoader(str(_WORLD)).load_entities("nada") == []


def test_the_party_says_who_is_where():
    texts: list[str] = []
    session = build_session(
        Path(__file__).resolve().parents[2] / "worlds" / "el_faro",
        output=texts.append,
    )
    events = []
    session.event_bus.subscribe("protagonists_listed", events.append)

    def ask() -> str:
        session.orchestrator.execute_turn("grupo")
        return texts[-1]

    assert ask() == (
        "Grupo: Nadia, Bruno.\nControlas a Nadia, en la playa.\n"
        "Bruno está en la sala de máquinas."
    )
    session.orchestrator.execute_turn("cambiar a bruno")
    session.state.get_entity("nadia").spatial_anchor = None
    assert ask() == (
        "Grupo: Nadia, Bruno.\nControlas a Bruno, en la sala de máquinas."
    )
    assert events[-1].payload["protagonists"][0] == {
        "id": "nadia", "name": "Nadia", "location": None,
        "location_name": None, "status": "inactive",
    }

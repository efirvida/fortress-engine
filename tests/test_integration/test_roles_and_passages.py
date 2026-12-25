"""Generic rules a world can declare: who, where, and how passages behave.

Every rule is checked in a tiny world of its own, through the real parser.
"""

from pathlib import Path

import pytest
import yaml

from fortress_engine.engine.session import build_session
from fortress_engine.entities.loader import EntityLoader

VOCABULARY = {
    "verbs": {v: [v] for v in ("ir", "abrir", "usar", "dejar", "tomar", "mirar")},
    "stopwords": ["la", "el", "de"],
    "prepositions": {"instrument": ["con"], "recipient": ["a"]},
    "speech_markers": ["diciendo"],
    "speech_verbs": [],
    "movement_verbs": ["ir"],
    "opening_verbs": ["abrir"],
    "all_words": ["todo"],
    "carried_first_verbs": ["dejar"],
}


def thing(entity_id, anchor, name=None, **components):
    return {
        "entity_id": entity_id,
        "type": "cosa",
        "name": name or entity_id,
        "components": components,
        "spatial_anchor": anchor,
    }


def passage(edge_id, name, to="sotano", **fields):
    return {
        "macro_edge_id": edge_id,
        "from_anchor": "casa",
        "to_anchor": to,
        "direction": "unidirectional",
        "passage_name": name,
        **fields,
    }


def action(output, priority=1, operators=(), **clique):
    return {
        "hyper_edge_id": output,
        "name": output,
        "priority": priority,
        "clique": {"subject": "player", "verb": "usar", **clique},
        "operators": list(operators),
        "output": output,
    }


class World:
    def __init__(self, path: Path):
        self.path = path

    def write(self, name: str, data) -> None:
        target = self.path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")

    def problems(self) -> list[str]:
        return EntityLoader(str(self.path)).validate_world()

    def play(self, *commands: str) -> list[str]:
        """Play from the start; return what is read after each command."""
        assert self.problems() == []
        texts: list[str] = []
        self.session = build_session(self.path, output=texts.append)
        self.state = self.session.state
        self.events = []
        self.session.event_bus.subscribe("*", self.events.append)
        said = []
        for command in commands:
            texts.clear()
            self.session.orchestrator.execute_turn(command)
            said.append("|".join(texts))
        return said

    def where(self, entity_id: str) -> str | None:
        return self.state.get_entity(entity_id).spatial_anchor


@pytest.fixture
def world(tmp_path) -> World:
    w = World(tmp_path / "mundo")
    w.write("world.yaml", {"world_id": "m", "name": "M", "protagonists": ["ana"]})
    w.write("shared/ana.yaml", thing("ana", None))
    w.write("shared/vocabulary.yaml", VOCABULARY)
    w.write(
        "episodes/uno.yaml",
        {
            "id": "episode-01", "name": "Uno", "order": 1, "start_anchor": "casa",
            "goal": {"conditions": [{"type": "flag_is_set", "flag": "fin"}]},
            "carry_over": {},
        },
    )
    w.write("episode-01/sitios/casa.yaml", thing("casa", None, descripcion="hogar"))
    w.write("episode-01/sitios/sotano.yaml", thing("sotano", None))
    w.write("episode-01/cosas/pala.yaml", thing("pala", "ana", weight=2))
    w.write("episode-01/cosas/vela.yaml", thing("vela", "casa"))
    w.write("episode-01/macros/m.yaml", [passage("p1", "Puerta de madera")])
    w.write("episode-01/actions/a.yaml", [])
    return w


# --- passages ---------------------------------------------------------------


def test_crossing_text_is_told_before_arriving(world):
    world.write(
        "episode-01/macros/m.yaml",
        [passage("p1", "Puerta", crossing_text="Cruje al pasar.")],
    )
    assert world.play("ir puerta") == ["Cruje al pasar.|Entras en sotano."]


@pytest.mark.parametrize(
    ("said", "arrives"),
    [
        ("ir puerta de madera", True),
        ("ir madera", True),
        ("ir PUERTA_MADERA", True),
        ("ir puerta", False),  # two doors answer to that name
        ("ir puerta de piedra", False),
        ("ir trampa", True),  # the shortest name wins
    ],
)
def test_passages_answer_to_natural_names(world, said, arrives):
    world.write(
        "episode-01/macros/m.yaml",
        [
            passage("p1", "Puerta de madera"),
            passage("p2", "Puerta de hierro"),
            passage("p3", "Vieja trampa oxidada"),
            passage("p4", "Trampa nueva"),
        ],
    )
    world.play(said)
    assert (world.where("ana") == "sotano") is arrives


def test_hidden_passage_appears_with_its_flag(world):
    world.write(
        "episode-01/macros/m.yaml", [passage("p1", "Hueco", revealed_by="cavado")]
    )
    world.write(
        "episode-01/actions/a.yaml",
        [
            action("Cavas.", target="pala",
                   operators=[{"type": "FLAG", "flag": "cavado", "value": True}]),
            action("{contents}", target="@none"),
        ],
    )
    before, crossing, _, after, _ = world.play(
        "usar", "ir hueco", "usar pala", "usar", "ir hueco"
    )
    assert before == "vela"
    assert crossing == "No ves «hueco» por aquí."
    assert after == "vela, Hueco"
    assert world.where("ana") == "sotano"


def locked(**fields):
    return passage("p1", "Puerta", requires_text="Sésamo", open=False, **fields)


def test_opening_does_not_cross(world):
    world.write("episode-01/macros/m.yaml", [locked(requires_item="vela")])
    assert world.play(
        "abrir puerta",
        "abrir puerta diciendo tomate",
        "abrir puerta diciendo sesamo",
        "abrir puerta",
        "ir puerta",
        "abrir ventana",
    ) == [
        "Puerta está cerrada.",
        "Puerta sigue cerrada.",
        "Puerta se abre.",  # opening asks for the word, not for the item
        "Puerta ya está abierta.",
        "No puedes pasar por Puerta aún.",
        "No ves «ventana» por aquí.",
    ]
    assert world.where("ana") == "casa"
    assert world.state.opened_passages == {"p1"}
    ended = [e for e in world.events if e.type == "turn_ended"]
    assert len(ended) == 6
    opened = [e.payload for e in world.events if e.type == "passage_opened"]
    assert opened == [
        {"passage_name": "Puerta", "macro_edge_ids": ["p1"], "crossing": False,
         "riddle": False, "one_way": True}
    ]


def test_failing_to_open_never_kills(world):
    world.write("episode-01/macros/m.yaml", [locked(death_message="Mueres.")])
    assert world.play("abrir puerta diciendo no", "ir puerta diciendo no") == [
        "Puerta sigue cerrada.",
        "Mueres.\nFin del juego.",
    ]


def test_answer_may_come_as_the_instrument(world):
    world.write("episode-01/macros/m.yaml", [locked(question="¿Qué se dice?")])
    assert world.play("ir puerta", "ir puerta con nada", "ir puerta con sésamo") == [
        "¿Qué se dice?",
        "¿Qué se dice?",
        "Entras en sotano.",
    ]


def test_same_door_from_the_other_side_ignores_case(world):
    back = {
        **locked(), "macro_edge_id": "p2", "passage_name": "PUERTA",
        "from_anchor": "sotano", "to_anchor": "casa",
    }
    world.write("episode-01/macros/m.yaml", [locked(), back])
    world.play("ir puerta diciendo sesamo", "ir puerta")
    assert world.where("ana") == "casa"


# --- participants -----------------------------------------------------------


def test_special_participants(world):
    world.write(
        "episode-01/actions/a.yaml",
        [
            action("con pala", 9, target="vela", instrument="pala", instrument_any=True),
            action("con algo que llevas", 8, target="vela", instrument_any=True),
            action("sin nada", 7, target="vela", instrument="@none"),
            action("con algo que no llevas", 6, target="vela"),
            action("todo", 5, target="@all"),
            action("{name}: {passage}", 4, target="@passage"),
            action("a secas", 3, target="@none"),
            action("¿{said_target}?", 0),
        ],
    )
    world.write("episode-01/cosas/lima.yaml", thing("lima", "ana"))
    world.write("episode-01/cosas/hoz.yaml", thing("hoz", "casa"))
    assert world.play(
        "usar vela con pala", "usar vela con lima", "usar vela",
        "usar vela con hoz", "usar todo", "usar puerta de madera", "usar",
        "usar dragón",
    ) == [
        "con pala", "con algo que llevas", "sin nada", "con algo que no llevas",
        "todo", "Puerta de madera: {passage}", "a secas", "¿dragon?",
    ]


def test_location_and_carries(world):
    world.write(
        "episode-01/actions/a.yaml",
        [
            action("abajo", 9, location="sotano"),
            action("con pala encima", 8, carries="pala"),
            action("ni una cosa ni otra", 0),
        ],
    )
    drop = {"type": "TRANSFER", "entity": "*", "from_container": "player",
            "to_container": "@anchor"}
    world.write(
        "episode-01/actions/b.yaml",
        action("Vale.", target="*", operators=[drop], verb="dejar"),
    )
    assert world.play("usar", "dejar pala", "usar", "ir puerta", "usar") == [
        "con pala encima", "Vale.", "ni una cosa ni otra", "Entras en sotano.",
        "abajo",
    ]


def test_everything_moves_at_once(world):
    def move(verb, origin, destination):
        operator = {"type": "TRANSFER", "entity": "@all",
                    "from_container": origin, "to_container": destination}
        return action(verb, target="@all", verb=verb, operators=[operator])

    world.write(
        "episode-01/actions/a.yaml",
        [move("tomar", "@anchor", "player"), move("dejar", "player", "sotano")],
    )
    assert world.play("tomar todo", "tomar todo", "dejar todo") == [
        "tomar", "No tienes nada.", "dejar",
    ]
    assert (world.where("vela"), world.where("pala")) == ("sotano", "sotano")
    assert world.where("ana") == "casa"


def test_homonyms_around_and_in_hand(world):
    """The verb decides which of two equal things the player means."""
    world.write("episode-01/cosas/n1.yaml", thing("nota_suelo", "casa", "nota"))
    world.write("episode-01/cosas/n2.yaml", thing("nota_mano", "ana", "nota"))
    world.write(
        "episode-01/actions/a.yaml",
        [
            action("{entity_id}", 2, target="*", instrument="@none"),
            action("en mano", 1, target="*", instrument="nota_mano"),
            action("{entity_id}.", target="*", verb="dejar"),
        ],
    )
    assert world.play("usar nota", "dejar nota", "usar vela con nota") == [
        "nota_suelo", "nota_mano.", "en mano",
    ]


# --- validation -------------------------------------------------------------


def test_validation_knows_the_new_references(world):
    world.write(
        "episode-01/actions/a.yaml",
        action("x", location="luna", carries="cohete", target="@passage"),
    )
    assert world.problems() == [
        "Episode 'episode-01': action 'x' location 'luna' does not exist",
        "Episode 'episode-01': action 'x' carries 'cohete' does not exist",
    ]


def test_equal_priority_is_fine_only_when_nothing_matches_both(world):
    world.write(
        "episode-01/actions/a.yaml",
        [
            action("a", target="*", context="vela"),
            action("b", target="*", context="pala"),
            action("c", target="*", context="*"),
            action("d", target="*", context="*"),
        ],
    )
    assert world.problems() == [
        "Episode 'episode-01': actions 'c' and 'd' share priority 1 for "
        "(verb='usar', target='*')"
    ]


def test_misspelled_clique_field_is_rejected(world):
    world.write("episode-01/actions/a.yaml", action("x", instrumento="pala"))
    with pytest.raises(ValueError, match="instrumento"):
        world.problems()

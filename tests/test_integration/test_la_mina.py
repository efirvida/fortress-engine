"""worlds/la_mina: mechanics Fortaleza lacks, written in YAML alone."""

from pathlib import Path

import pytest

from fortress_engine.engine.session import build_session
from fortress_engine.entities.loader import EntityLoader

MINE = Path(__file__).resolve().parents[2] / "worlds" / "la_mina"
OUTFIT = (
    "hablar a abuela", "abrir cofre con llave", "tomar cuerda", "tomar aceitera",
    "tomar farol", "ir sendero",
)
DARK = "No ves nada. Necesitas luz."
CREAK = "Algo cruje en la oscuridad."


class Game:
    def __init__(self) -> None:
        self.texts: list[str] = []
        self.session = build_session(MINE, output=self.texts.append)
        self.state = self.session.state

    def play(self, *commands: str) -> list[str]:
        said = []
        for command in commands:
            self.texts.clear()
            self.session.orchestrator.execute_turn(command)
            said.append("|".join(self.texts))
        return said

    def where(self, entity_id: str) -> str | None:
        return self.state.get_entity(entity_id).spatial_anchor


@pytest.fixture
def game() -> Game:
    return Game()


def test_the_world_is_valid():
    assert EntityLoader(str(MINE)).validate_world() == []


def test_the_walkthrough_wins(game):
    script = (MINE / "walkthrough.txt").read_text(encoding="utf-8").splitlines()
    last = game.play(*(line for line in script if not line.startswith("#")))[-1]
    assert last == (
        "Dejas Cristal verde en la vagoneta. Van 3 de 3.|"
        "Los tres cristales se encienden a la vez y la mina entera brilla. "
        "Desde la cabaña, la abuela aplaude.|Has completado la aventura."
    )
    assert {game.where(f"cristal_{c}") for c in ("azul", "rojo", "verde")} == {"vagoneta"}


def test_the_chest_holds_things_until_it_is_opened(game):
    assert game.play("tomar cuerda", "abrir cofre") == [
        "No ves «cuerda» por aquí.",
        "Está cerrado con llave. ¿Has hablado con la abuela?",
    ]
    game.play("hablar a abuela", "abrir cofre con llave")
    assert (game.where("cuerda"), game.where("aceitera")) == ("cabana", "cabana")
    assert game.play("abrir cofre con llave") == ["Ya está abierto, y vacío."]


def test_the_dark_hides_things_and_ends_up_killing(game):
    assert game.play("ir sendero", "mirar", "tomar gancho", "examinar gancho", "mirar") == [
        f"Entras en la galería.|{CREAK}",
        f"{DARK}|{CREAK}",
        f"Palpas el suelo sin encontrar nada.|{CREAK}",
        f"{DARK}|{CREAK}",
        f"{DARK}|{CREAK}|Das un paso en falso y ya no sabes volver. "
        "La abuela te encontrará por la mañana.|Fin del juego.",
    ]


def test_the_lamp_lights_only_the_place_it_is_in(game):
    game.play(*OUTFIT, "encender farol", "dejar farol")
    assert game.play("examinar gancho") == ["Un gancho bien clavado al borde del pozo."]
    game.play("atar cuerda a gancho", "ir pozo")
    assert game.play("mirar") == [f"{DARK}|{CREAK}"]


def test_the_lamp_burns_out_and_can_be_refilled(game):
    game.play("tomar farol", "encender farol")
    burning = game.play(*["esperar"] * 5)
    assert burning == ["", "", "La llama tiembla: queda poco aceite.", "", "El farol se apaga."]
    assert game.play("encender farol") == ["O ya está encendido, o no le queda aceite."]
    game.play("hablar a abuela", "abrir cofre con llave")
    assert game.play(
        "examinar aceitera", "llenar farol con aceitera", "encender farol", "apagar farol",
        "llenar farol con aceitera", "llenar farol con aceitera",
    ) == [
        "Aceite para el farol. Le quedan 2 dosis.",
        "Le echas una dosis. Al farol le quedan 12 turnos de luz.",
        "El farol da una luz cálida.",
        "Apagas el farol. Así no gasta.",
        "Le echas una dosis. Al farol le quedan 23 turnos de luz.",
        "La aceitera está vacía.",
    ]


def test_passages_wait_for_what_they_need(game):
    assert game.play("ir sendero", "ir pozo", "ir losa")[1:] == [
        "El pozo es hondo. Sin algo por lo que bajar, no.",
        "La losa no se mueve. Junto a ella, unos raíles parecen esperar peso en la vagoneta.",
    ]


def test_only_crystals_count(game):
    game.play(*OUTFIT, "encender farol", "tomar cristal azul")
    assert game.play("meter llave en vagoneta", "meter cristal azul en vagoneta") == [
        "Esa vagoneta es para los cristales.",
        "Dejas Cristal azul en la vagoneta. Van 1 de 3.|"
        "La llama tiembla: queda poco aceite.",
    ]
    assert game.where("llave") == "aprendiz"


def test_grandmother_tells_a_little_more_each_time(game):
    said = game.play("hablar con abuela", *["hablar a abuela"] * 5)
    assert said[0] == (
        "Para hablar con alguien que esté contigo, di por ejemplo: HABLAR A ABUELA."
    )
    assert len(set(said[1:5])) == 4
    assert said[4] == said[5] == (
        "«Con dos cristales en la vagoneta, la losa cederá. Llevas 0 de 3.»"
    )

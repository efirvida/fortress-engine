"""Fortaleza played for real: from the first command to the epilogue."""

from pathlib import Path

import pytest

from fortress_engine.engine.session import build_session

WORLD = Path(__file__).resolve().parents[2] / "worlds" / "fortaleza"


class Game:
    """A session plus everything it narrates."""

    def __init__(self, episode_id: str = "episode-01"):
        self.texts: list[str] = []
        self.session = build_session(WORLD, episode_id, output=self.texts.append)
        self.state = self.session.state
        self.events: list[str] = []
        self.session.event_bus.subscribe("*", lambda e: self.events.append(e.type))

    def say(self, command: str) -> str:
        """Play one command and return what the player reads."""
        self.texts.clear()
        self.session.orchestrator.execute_turn(command)
        return "\n".join(self.texts)

    def put(self, *entity_ids: str, at: str | None = None) -> None:
        """Arrange a scene: move entities to *at* (default: the inventory)."""
        for entity_id in entity_ids:
            self.state.get_entity(entity_id).spatial_anchor = at or "hero"

    def hero(self, room_id: str) -> None:
        self.state.get_entity("hero").spatial_anchor = room_id

    @property
    def bag(self) -> set[str]:
        return {e.entity_id for e in self.state.get_player_inventory("hero")}

    @property
    def room(self) -> str | None:
        return self.state.get_entity("hero").spatial_anchor

    @property
    def dead(self) -> bool:
        return self.state.get_flag("player_dead")


def commands(part: int) -> list[str]:
    text = (WORLD / f"walkthrough-{part}.txt").read_text(encoding="utf-8")
    return [ln for ln in text.splitlines() if ln and not ln.startswith("#")]


def test_the_whole_game_in_one_sitting():
    """Both parts back to back, with nothing injected and nothing failing."""
    game = Game()
    for command in commands(1):
        assert game.state.current_episode_id == "episode-01", command
        game.say(command)
    assert game.state.current_episode_id == "episode-02"
    assert game.events.count("episode_completed") == 1
    assert (game.room, game.bag) == ("habitacion_para_huespedes", set())

    for command in commands(2):
        assert "game_completed" not in game.events, command
        last = game.say(command)
    assert game.events.count("episode_completed") == 2
    assert game.events.count("game_completed") == 1
    assert "error_output" not in game.events
    assert "game_over" not in game.events
    assert last.startswith("Ok.\nDe repente las paredes comienzan a desvanecerse.")
    assert last.endswith("                M. Cepero")


def test_part_two_does_not_inherit_part_one():
    """Both parts reuse ids for different things (tdd.md, rule E3)."""
    game = Game()
    game.put("maza", "daga")
    assert game.state.get_entity("maza").components["weight"] == 39
    for entity_id in (
        "centro_cerebro", "centro_corazon", "centro_estomago",
        "centro_pulmones", "troll",
    ):
        game.state.get_entity(entity_id).spatial_anchor = None
    game.say("mirar")
    assert game.state.current_episode_id == "episode-02"
    assert game.bag == set()
    assert game.state.get_entity("maza").components["weight"] == 37


def test_doors_open_as_in_the_original():
    game = Game()
    assert game.say("abrir puerta principal") == (
        "Usted trata de abrir, pero no puede lograrlo.\n"
        "Necesita unas palabras mágicas."
    )
    kneel = "Usted se arrodilla, levanta los brazos y dice:\n"
    assert game.say("abrir puerta principal con ali baba") == (
        kneel + "ALI BABA!!!\n"
        "Usted trata de abrir, pero no puede lograrlo.\n"
        '"ALI BABA" no es la contraseña.'
    )
    assert game.say("cruzar puerta principal") == (
        "OUCH! Usted se ha golpeado las narices.\nTrate de abrir antes."
    )
    assert game.say("abrir la puerta principal con Ábrete Sésamo") == (
        kneel + "ABRETE SESAMO!!!\nOk."
    )
    assert game.room == "el_exterior_de_la_fortaleza"
    assert game.say("abrir puerta principal") == "No es necesario."
    (door,) = [
        p for p in game.session.orchestrator._graph.iter_macro_edges()
        if (p.from_anchor, p.passage_name) == (game.room, "Puerta principal")
    ]
    assert game.say("cruzar puerta principal") == door.crossing_text
    assert game.room == "salon_de_recepciones"
    # The other side of the same door is open too.
    game.say("ir puerta principal")
    assert game.room == "el_exterior_de_la_fortaleza"


def test_riddles_are_asked():
    game = Game()
    game.hero("sala_de_juegos")
    question = game.say("abrir escalera")
    assert question.startswith("Debe resolver este acertijo:\n")
    kneel = "Usted se arrodilla, levanta los brazos y dice:\n"
    assert game.say("abrir escalera respondiendo cuarenta") == (
        kneel + "CUARENTA!!!\n" + question.replace(
            "Debe resolver este acertijo:", "Esa no es la respuesta."
        )
    )
    assert game.say("abrir escalera respondiendo treinta y nueve") == (
        kneel + "TREINTA Y NUEVE!!!\n"
        "Usted ha descifrado el acertijo correctamente.\nOk."
    )


def test_hidden_passage_does_not_exist_until_found():
    game = Game()
    assert "Puerta secreta" not in game.say("mirar")
    missing = 'No existe "PUERTA SECRETA" en este lugar.'
    assert game.say("ir puerta secreta") == missing
    game.put("ariete")
    assert game.say("romper pared solitaria") == "Usted trata, pero no lo consigue."
    assert game.say("romper pared solitaria con maza") == (
        '"MAZA" no está dentro de sus pertenencias.'
    )
    assert game.say("romper pared solitaria con ariete") == (
        "CRASSSHHH!!!\n¡Usted ha descubierto algo!"
    )
    after = game.say("mirar")
    assert "Puerta secreta" in after and "Pared solitaria" not in after


def test_crossing_unprotected_kills():
    game = Game()
    game.state.set_flag("pared_solaria_roto", True)
    assert game.say("ir puerta secreta").startswith(
        "No debió cruzar desprotegido.\nLamento informarle que usted está muerto."
    )
    assert game.dead


def test_gifts_are_always_taken():
    game = Game()
    creature = "llamador_bronce"
    before = game.state.get_entity(creature).components["speech"]
    assert game.say("preguntar llamador") == before
    game.put("cigarro", "pastel_cerezas")
    assert game.say("dar cigarro") == (
        "¿Y para quién es? ¿O es un obsequio suyo para sí mismo?"
    )
    assert game.say("dar pastel a llamador") == "Qué amable! Gracias..."
    assert game.bag == {"cigarro"}
    assert game.say("preguntar llamador") == before
    assert game.say("dar cigarro a llamador") == (
        "Muchas gracias. Hace mucho que esperaba por esto."
    )
    assert game.say("preguntar llamador") == (
        "Hay un nombre que vas a necesitar mucho: Rumpelstinskin."
    )
    # A wrong gift offends whoever was happy.
    game.put("rosa")
    game.say("dar rosa a llamador")
    assert game.say("preguntar llamador") == before


def test_guards_and_other_creatures():
    game = Game()
    game.hero("biblioteca")
    vain = (
        "Todos sus esfuerzos son en vano. "
        "Probablemente no esté usando el objeto indicado."
    )
    assert game.say("matar cíclope") == vain
    game.put("espada", "vaso_agua")
    assert game.say("asesinar cíclope con espada") == vain
    assert game.say("dar vaso a cíclope") == "Su regalo no es aceptado."
    assert game.say("preguntar cíclope") == "No desea hablar con usted."
    assert game.say("matar candelabro") == (
        "No puede matar a algo que nunca tuvo vida."
    )
    game.hero("sala_de_banos")
    assert game.say("matar troll") == "AAAAARRRGGGGG!!!"
    assert game.state.get_entity("troll").spatial_anchor is None


def test_the_bag():
    game = Game()
    assert game.say("inventario") == "Usted no lleva nada consigo."
    assert game.say("dejar todo") == "Usted no lleva nada consigo."
    assert game.say("tomar todo") == "Mejor tome las cosas una a una."
    assert game.say("tomar roble") == "Usted no puede cargar con eso."
    assert game.say("tomar puerta principal") == "Usted no puede cargar con eso."
    assert game.say("coger la maza") == "Ok."
    assert game.say("tomar pastel de cerezas") == "Sería demasiado peso."
    assert game.say("inventario") == (
        "Sus pertenecias son:\nMaza (39)\n"
        "Usted está a punto de agotar sus capacidades."
    )
    assert game.say("dejar pastel") == (
        '"PASTEL" no está dentro de sus pertenencias.'
    )
    assert game.say("soltar todo") == "Usted deja todas sus pertencias en el suelo."
    assert game.bag == set()


def test_scales():
    game = Game()
    assert game.say("pesar pastel") == "Usted no trae la balanza."
    game.put("balanza")
    scale = "Usted coloca el objeto en el plato de la balanza.\nLa aguja indica "
    assert game.say("pesar pastel") == scale + "2 bolsas."
    game.put("rosa")
    assert game.say("pesar rosa") == scale + "1 bolsa."
    assert game.say("pesar roble") == "¡Se ha vuelto loco! ¿Cómo va a pesar eso?"


@pytest.mark.parametrize("command", ["dejar pañuelo", "dejar todo"])
def test_taking_off_the_handkerchief_in_the_kitchen_kills(command):
    game = Game("episode-02")
    game.hero("cocina")
    game.put("panuelo")
    game.say(command)
    assert game.dead


@pytest.mark.parametrize(
    ("command", "dead", "killed"),
    [
        ("matar hija", True, False),
        ("matar hija con marmidosa", True, False),
        ("matar hija con daga", False, False),  # not carried: nothing happens
        ("matar hija con aguja", False, True),
    ],
)
def test_the_sorcerers_daughter(command, dead, killed):
    game = Game("episode-02")
    game.hero("alcoba_secreta")
    game.put("aguja_plata", "marmidosa")
    game.say(command)
    assert game.dead is dead
    assert (
        game.state.get_entity("hija_del_hechicero").spatial_anchor is None
    ) is killed
    assert (
        game.state.get_entity("caliz").spatial_anchor == "alcoba_secreta"
    ) is killed


def test_looking_and_unknown_words():
    game = Game()
    assert game.say("ver") == "¿Ver qué?"
    assert game.say("ver maza") == (
        game.state.get_entity("maza").components["description"]
    )
    assert game.say("leer túnel") != game.say("mirar")
    assert game.say("ver dragón") == (
        'No existe "DRAGON" en este lugar. Entre sus pertenencias tampoco.'
    )
    assert game.say("bailar") == "No le comprendo."
    assert game.say("orinar").endswith("¡qué alivio!")

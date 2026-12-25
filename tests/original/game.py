"""The original game, playable: a port of ``CASTLES.PAS`` and its helpers.

It is the referee our world is compared with, so it follows the Pascal line by
line, oddities included.  The rooms come from :mod:`tests.original.source`.
Left out: colours, sounds, screens and the recorder of commands (``EJECUTAR``
and ``SALVAR``).
"""

from __future__ import annotations

from tests.original.source import LWEIGHT, OPEN_DOOR, Thing, endings, load

LIVING = {"Troll", "Guard", "Daugther"}

# VOCABL.PAS
_IGNORED = {"LA", "EL", "POR", "AL"}
_WORDS = {
    "go": ("ATRAVESAR", "IR", "CRUZAR"),  # PASAR is number 37 of a list read up to 36
    "take": ("TOMAR", "COGER"),
    "leave": ("SOLTAR", "DEJAR"),
    "open": ("ABRIR",),
    "kill": ("MATAR", "ASESINAR"),
    "piss": ("MIAR", "ORINAR"),
    "cls": ("CLS",),
    "look": ("OBSERVAR", "MIRAR"),
    "see": ("LEER", "VER"),
    "break": ("ROMPER", "FORZAR", "DESTROZAR"),
    "ask": ("PREGUNTAR", "INTERROGAR"),
    "inventory": ("INVENTARIO",),
    "give": ("REGALAR", "DAR"),
    "quit": ("ABANDONAR", "TERMINAR"),
    "weigh": ("PESAR",),
    "percent": ("PORCIENTO",),
}
_VERBS = {word: verb for verb, words in _WORDS.items() for word in words}

CALIZ = (
    "Tiene grabadas las siguientes palabras:\n\n"
    ' "Lsmra elshrne o:\n  Rs imnee od e ao\n  Bt ecrnee aoil pet\n'
    "  Atrh ne urod usee\n  E nloeeiojnoa bn\n  Ecd eaulse acua elshrne\n"
    '  Epj el iadlhcieoe ucat\n  Pnuoe lslnd ua"'
)


def normalize(text: str) -> str:
    return text.translate(str.maketrans("áéíóúñÑ", "aeiounN"))


def upper(text: str) -> str:
    """``upcase`` only knows plain letters."""
    return "".join(c.upper() if c.isascii() else c for c in text)


def equals(name: str, said: str) -> bool:
    """``EqString.Equals``: as many matching pairs as words were said.

    It tells capitals apart, so a talisman (kept as written in the source)
    only ever fits a thing by its whole name.
    """
    ours, theirs = name.split(), said.split()
    pairs = sum(a == b for a in ours for b in theirs)
    return bool(theirs) and pairs >= len(theirs)


def get(things: list[Thing], said: str) -> Thing | None:
    said = normalize(said)
    names = [(upper(normalize(t.name)), t) for t in things]
    for name, thing in names:
        if name == upper(said):
            return thing
    return next((t for name, t in names if equals(name, said)), None)


class Original:
    """One part of the 1995 game."""

    def __init__(self, part: int):
        self.part = part
        self.rooms = load(part)
        for room in self.rooms.values():
            for thing in room.things:
                self._prepare(thing)
        self.here = 1
        self.visited = {1}
        self.bag: list[Thing] = []
        self.dead = False
        self.won = False
        self.daughter_dead = self.sorcerer_dead = False
        self.visible = True
        self.said: list[str] = []

    def _prepare(self, thing: Thing) -> None:
        if thing.is_link:
            key = thing.args.get("key", "")
            thing.args["open"] = thing.kind == "OpenLink" or key == OPEN_DOOR
            if key == OPEN_DOOR:
                thing.args["key"] = ""
        if thing.kind == "Troll":
            thing.args["glad"] = False
        if thing.args.get("hidden") is not None:
            self._prepare(thing.hidden)

    @property
    def things(self) -> list[Thing]:
        return self.rooms[self.here].things

    @property
    def over(self) -> bool:
        return self.dead or self.won

    def out(self, text: str) -> None:
        if self.visible:
            self.said.append(text)

    def play(self, wish: str) -> str:
        """Obey one command and return what is read."""
        self.said = []
        words = [
            w for w in normalize(upper(wish)).split() if upper(w) not in _IGNORED
        ]
        words = [upper(w) for w in words]
        if words:
            verb = _VERBS.get(words[0])
            if verb is None:
                self.out("No le comprendo.")
            else:
                getattr(self, f"do_{verb}")(words[1:])
        self._goal()
        return "\n".join(self.said)

    @staticmethod
    def _split(words: list[str], marks: set[str]) -> tuple[str, str]:
        for index, word in enumerate(words):
            if word in marks:
                return " ".join(words[:index]), " ".join(words[index + 1:])
        return " ".join(words), ""

    # --- commands -------------------------------------------------------

    def do_go(self, words):
        self.visible = False
        self.do_open(words)
        self.visible = True
        door = " ".join(words)
        link = get(self.things, door)
        if link is None:
            self.out(f'No existe "{door}" en este lugar.' if door else COMPLETE)
        elif not link.is_link:
            self.out("Imposible de abrir.")
        elif not link.open:
            self.out("OUCH! Usted se ha golpeado las narices.")
            self.out("Trate de abrir antes.")
        else:
            self.here = link.to
            self.visited.add(link.to)
            held = link.args.get("talisman") is not None and get(self.bag, link.talisman)
            if link.kind == "DangerLink" and not held:
                self.out("No debió cruzar desprotegido.")
                self.die()
            elif link.kind == "DangerLink2" and held:
                self.out("Usted llevaba un objeto que le impidió cruzar.")
                self.die()
            else:
                self.out(link.text)

    def do_open(self, words):
        name, key = self._split(words, {"CON", "DICIENDO", "RESPONDIENDO"})
        if key:
            self.out("Usted se arrodilla, levanta los brazos y dice:")
            self.out(key + "!!!")
        link = get(self.things, name)
        if link is None:
            self.out(
                f'No puede hacer eso. No existe "{name}" en este lugar.'
                if name else COMPLETE
            )
        elif not link.is_link:
            self.out("No puede hacer eso.")
        elif link.open:
            self.out("No es necesario.")
        elif self._unlock(link, key):
            back = get(self.rooms[link.to].things, name)
            if back is None:
                self.out("Tenga cuidado. Por aquí se puede entrar, pero no se puede salir.")
            elif back.is_link:
                self._unlock(back, key)
            self.out("Ok.")
        elif link.kind != "RiddleLink":
            self.out("Usted trata de abrir, pero no puede lograrlo.")
            self.out(
                f'"{key}" no es la contraseña.' if key
                else "Necesita unas palabras mágicas."
            )

    def _unlock(self, link, key) -> bool:
        if link.kind != "RiddleLink":
            link.args["open"] = not link.args.get("key") or upper(key) == upper(link.key)
            return link.open
        if upper(key) == upper(link.answer):
            self.out("Usted ha descifrado el acertijo correctamente.")
            link.args["open"] = True
            return True
        self.out("Esa no es la respuesta." if key else "Debe resolver este acertijo:")
        self.out(link.riddle)
        return False

    def do_take(self, words):
        what = " ".join(words)
        thing = get(self.things, what)
        if what == "TODO":
            self.out("Mejor tome las cosas una a una.")
        elif thing is None:
            self.out(f'No existe "{what}" en este lugar.' if what else COMPLETE)
        elif self.load() + self.weight(thing) <= LWEIGHT:
            self.things.remove(thing)
            self.bag.append(thing)
            self.out("Ok.")
        elif self.weight(thing) > LWEIGHT:
            self.out("Usted no puede cargar con eso.")
        else:
            self.out("Sería demasiado peso.")

    @staticmethod
    def weight(thing: Thing) -> int:
        if thing.kind == "Thing":
            return thing.weight
        return 100 if thing.kind == "Troll" else LWEIGHT + 1

    def load(self) -> int:
        return sum(self.weight(t) for t in self.bag)

    def do_leave(self, words):
        what = " ".join(words)
        if what == "TODO":
            if not self.bag:
                self.out(EMPTY)
                return
            self.things.extend(self.bag)
            self.bag.clear()
            self.out("Usted deja todas sus pertencias en el suelo.")
            return
        thing = get(self.bag, what)
        if thing is None:
            self.out(f'"{what}"{NOT_IN_BAG}' if what else COMPLETE)
            return
        self.bag.remove(thing)
        self.things.append(thing)
        self.out("Ok.")

    def do_kill(self, words):
        who, weapon = self._split(words, {"CON"})
        victim = get(self.things, who)
        if victim is None:
            self.out(f'"{who}" no está aquí.' if who else COMPLETE)
        elif victim.kind not in LIVING:
            self.out("No puede matar a algo que nunca tuvo vida.")
        elif weapon and get(self.bag, weapon) is None:
            self.out(f'"{weapon}"{NOT_IN_BAG}')
        elif victim.kind == "Troll":
            self.out("AAAAARRRGGGGG!!!")
            self.things.remove(victim)
        elif victim.kind == "Guard" and equals(upper(victim.weapon), weapon):
            self.out(victim.confession)
            self.things.remove(victim)
        elif victim.kind == "Guard":
            self.out(
                "Todos sus esfuerzos son en vano. Probablemente no esté usando "
                "el objeto indicado."
            )
        elif weapon == upper(victim.weapon):
            self.out(victim.confession)
            self.things.remove(victim)
        else:
            self.out(
                "Usted fracasa en su intento. La enorme serpiente se lanza "
                "sobre usted y lo devora en pocos segundos."
            )
            self.die()

    def do_piss(self, words):
        self.out("Usted se asegura de que nadie está mirando y... Ah, ¡qué alivio!")

    def do_cls(self, words):
        self.out(
            "Recuerde que se encuentra dentro de La Fortaleza, y no en el "
            "sistema operativo."
        )

    def do_look(self, words):
        if words:
            self.do_see(words)
            return
        room = self.rooms[self.here]
        self.out(f"Usted se encuentra en {room.name}.")
        self.out(room.desc)
        self.out("Usted ve:")
        for thing in room.things:
            self.out(thing.name)

    def do_see(self, words):
        what = " ".join(words)
        thing = get(self.things, what) or get(self.bag, what)
        if not what:
            self.out("¿Ver qué?")
        elif thing is None:
            self.out(f'No existe "{what}" en este lugar. Entre sus pertenencias tampoco.')
        else:
            self.out(thing.desc)

    def do_break(self, words):
        what, tool = self._split(words, {"CON"})
        if tool and get(self.bag, tool) is None:
            self.out(f'"{tool}"{NOT_IN_BAG}')
            return
        thing = get(self.things, what)
        if thing is None:
            self.out(
                f'No puede hacer eso. No existe "{what}" en este lugar.'
                if what else COMPLETE
            )
        elif thing.kind != "Hidden":
            self.out("Usted no puede romper eso.")
        elif thing.breaker and not equals(upper(thing.breaker), tool):
            self.out("Usted trata, pero no lo consigue.")
        else:
            self.things[self.things.index(thing)] = thing.hidden
            self.out("CRASSSHHH!!!")
            self.out("¡Usted ha descubierto algo!")

    def do_ask(self, words):
        who = " ".join(words)
        someone = get(self.things, who)
        if someone is None:
            self.out(f'"{who}" no está aquí.' if who else COMPLETE)
        elif someone.kind == "Troll":
            self.out(someone.happy if someone.glad else someone.unhappy)
        elif someone.kind in LIVING:
            self.out("No desea hablar con usted.")
        else:
            self.out("¿Hablando solo?")

    def do_inventory(self, words):
        if not self.bag:
            self.out(EMPTY)
            return
        self.out("Sus pertenecias son:")
        for thing in self.bag:
            self.out(f"{thing.name} ({self.weight(thing)})")
        left = LWEIGHT - self.load()
        self.out(
            "Usted no puede ni con un átomo más." if left == 0
            else "Usted está a punto de agotar sus capacidades." if left == 1
            else f"Usted podría cargar {left} bolsas más."
        )

    def do_give(self, words):
        what, who = self._split(words, {"A"})
        if not self.bag:
            self.out(EMPTY)
            return
        someone = get(self.things, who)
        if someone is None:
            self.out(
                f'"{who}" no está aquí.' if who
                else "¿Y para quién es? ¿O es un obsequio suyo para sí mismo?"
            )
            return
        if someone.kind != "Troll":
            self.out("Su regalo no es aceptado.")
            return
        gift = get(self.bag, what)
        if gift is None:
            self.out(f'"{what}"{NOT_IN_BAG}')
            return
        self.bag.remove(gift)
        someone.args["glad"] = upper(gift.name) == upper(someone.likes)
        self.out(
            "Muchas gracias. Hace mucho que esperaba por esto." if someone.glad
            else "Qué amable! Gracias..."
        )

    def do_weigh(self, words):
        what = " ".join(words)
        if get(self.bag, "BALANZA") is None:
            self.out("Usted no trae la balanza.")
            return
        thing = get(self.bag, what) or get(self.things, what)
        if thing is None:
            self.out(
                f'No hay "{what}" en este lugar. Ni en sus pertenencias tampoco.'
                if what else COMPLETE
            )
        elif thing.kind != "Thing" or thing.weight > LWEIGHT:
            self.out("¡Se ha vuelto loco! ¿Cómo va a pesar eso?")
        elif upper(thing.name) == "BALANZA":
            self.out("Usted trata infructuosamente de colocar la balanza sobre ella misma.")
        else:
            self.out("Usted coloca el objeto en el plato de la balanza.")
            unit = "bolsa" if thing.weight == 1 else "bolsas"
            self.out(f"La aguja indica {thing.weight} {unit}.")

    def do_percent(self, words):
        # Visits starts at zero and Start counts the first room.
        self.out(f"Usted ha avanzado un {round(len(self.visited) / (len(self.rooms) - 1) * 100)}%")

    def do_quit(self, words):
        self.die()

    def die(self):
        self.dead = True
        self.out("Lamento informarle que usted está muerto.")

    def _at(self, index: int, name: str) -> Thing | None:
        """``PRoom( At(index) )^.Get( name )``: rooms count from zero."""
        return get(self.rooms[index + 1].things, name)

    def _goal(self) -> None:
        """``Fort.Goal`` of each part, then what ends the main program."""
        (self._goal_1 if self.part == 1 else self._goal_2)()
        if self.won:
            self.said += endings(self.part)
        if self.dead and not self.won:
            self.out(
                "Su entierro se efectuará el próximo domingo a las 3:00 am. "
                "Está invitado."
            )

    def _goal_1(self) -> None:
        self.won = not any(
            self._at(index, name)
            for index, name in (
                (21, "Centro del cerebro"), (20, "Centro del corazon"),
                (19, "Centro del estomago"), (18, "Centro de los pulmones"),
                (11, "Troll"),
            )
        )

    def _goal_2(self) -> None:
        if not self._at(54, "Hechicero") and not self.sorcerer_dead:
            self.sorcerer_dead = True
            self.out(
                "Usted solo alcanza a herir al Hechicero, que ha desaparecido "
                "misteriosamente."
            )
            self.out(
                'Se escucha una voz que dice: "¡Estúpido! Vas por el camino '
                'equivocado."'
            )
        if not self._at(45, "Hija del Hechicero") and not self.daughter_dead:
            self.daughter_dead = True
            self.out(
                "En el lugar que ocupaba la Hija del Hechicero ha aparecido un "
                "objeto."
            )
            self.rooms[46].things.append(
                Thing("Thing", {"name": "Cáliz", "desc": CALIZ, "weight": 3})
            )
        if self._at(6, "Pañuelo"):
            self.die()
        self.won = all(
            self._at(index, name)
            for index, name in (
                (30, "Rosa diamante"), (11, "Bote"), (0, "Antorcha"),
                (42, "Cinta de Moebius"), (39, "Escudo de Aquiles"),
                (3, "Espejo"), (2, "Péndulo"),
            )
        ) and not self.daughter_alive and not self._at(8, "Monstruo")

    @property
    def daughter_alive(self) -> bool:
        return self._at(45, "Hija del Hechicero") is not None


COMPLETE = "Complete la oración. No sea ambiguo."
EMPTY = "Usted no lleva nada consigo."
NOT_IN_BAG = " no está dentro de sus pertenencias."

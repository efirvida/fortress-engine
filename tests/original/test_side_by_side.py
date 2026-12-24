"""Our Fortaleza and the 1995 game, given the same commands, say the same.

The referee is :mod:`tests.original.game`, a port of the Pascal rules that
shares no code with the engine.
"""

import random

import pytest

from fortress_engine.engine.session import build_session
from fortress_engine.engine.state import WorldState
from tests.original.game import Original
from tests.original.source import SOURCE

WORLD = SOURCE.parents[1] / "worlds" / "fortaleza"
PARTS = (1, 2)
WALKS = 24  # random walks per part
STEPS = 50

SECRETS = (
    "agua", "luz", "la luz", "abrete sesamo", "treinta y nueve", "seis",
    "nombus rostomelaris", "rumpelstinskin", "aura", "miau", "aura srka",
    "omicuos ihanti", "grifo",
)
ALONE = (
    "mirar", "inventario", "porciento", "dejar todo", "tomar todo", "cls",
    "orinar", "miar", "ver", "tomar", "abrir", "matar", "romper", "dar",
)
# The last ones are words the original does not know.
NAMING = (
    *["ir"] * 6, *["tomar"] * 4, *["abrir"] * 3, "cruzar", "atravesar",
    "coger", "dejar", "soltar", "preguntar", "interrogar", "mirar",
    "observar", "ver", "leer", "pesar", "pasar", "examinar", "esperar",
    "grupo", "deshacer",
)


class Ours:
    """The same part on the engine, which can be started over."""

    def __init__(self, part: int):
        self.texts: list[str] = []
        self.session = build_session(
            WORLD, f"episode-0{part}", single_episode=True,
            output=self.texts.append,
        )
        self.start = self.session.state.to_dict()

    def restart(self) -> "Ours":
        self.session.state.replace_with(WorldState.from_dict(self.start))
        return self

    def play(self, command: str) -> str:
        self.texts.clear()
        self.session.orchestrator.execute_turn(command)
        return "\n".join(self.texts)


@pytest.fixture(scope="module", params=PARTS)
def both(request):
    return request.param, Ours(request.param)


def walkthrough(part: int) -> list[str]:
    text = (WORLD / f"walkthrough-{part}.txt").read_text(encoding="utf-8")
    return [ln for ln in text.splitlines() if ln and not ln.startswith("#")]


def same(original: Original, ours: Ours, command: str) -> None:
    # Whatever the program leaves blank under its last line does not count.
    assert (command, ours.play(command).rstrip("\n")) == (
        command, original.play(command).rstrip("\n")
    )


def test_the_walkthrough_wins_both_games_with_the_same_words(both):
    part, ours = both
    original, ours = Original(part), ours.restart()
    for command in walkthrough(part):
        assert not original.over, command
        for said in ("mirar", "inventario", "porciento", command):
            same(original, ours, said)
    assert original.won and not original.dead


def any_command(rng: random.Random, original: Original) -> str:
    """Return something a player could type, sensible or not."""
    here = [thing.name for thing in original.things]
    held = [thing.name for thing in original.bag]
    elsewhere = [
        thing.name
        for room in rng.sample(list(original.rooms.values()), 2)
        for thing in room.things
    ]
    names = [*here * 3, *held * 3, *elsewhere, "nada", "la puerta", "antorcha"]

    def name() -> str:
        words = rng.choice(names).split()
        if rng.random() < 0.35:
            words = rng.sample(words, rng.randint(1, len(words)))
        said = " ".join(words)
        return said.lower() if rng.random() < 0.5 else said

    roll = rng.random()
    if roll < 0.12:
        return rng.choice(ALONE)
    if roll < 0.24:
        verb = rng.choice(("matar", "asesinar", "romper", "forzar", "destrozar"))
        return f"{verb} {name()} con {name()}"
    if roll < 0.34:
        return f"{rng.choice(('dar', 'regalar'))} {name()} a {name()}"
    if roll < 0.46:
        how = rng.choice(("con", "diciendo", "respondiendo"))
        return f"abrir {name()} {how} {rng.choice((*SECRETS, name()))}"
    return f"{rng.choice(NAMING)} {name()}"


@pytest.mark.parametrize("seed", range(WALKS))
def test_wandering_reads_the_same_in_both_games(both, seed):
    part, ours = both
    rng = random.Random(f"{part}-{seed}")
    original, ours = Original(part), ours.restart()
    way = walkthrough(part)
    for command in way[: rng.randrange(len(way))]:
        same(original, ours, command)
    for _ in range(STEPS):
        same(original, ours, any_command(rng, original))
        if original.over:
            break
        same(original, ours, "mirar")


@pytest.mark.parametrize(
    "command",
    ["ir puerta principal diciendo abrete sesamo", "ir puerta principal con luz"],
)
def test_walking_takes_no_words(command):
    """``IR`` looked for a door called like everything after the verb."""
    original, ours = Original(1), Ours(1)
    same(original, ours, command)
    assert ours.play(command) == (
        f'No existe "{command.removeprefix("ir ").upper()}" en este lugar.'
    )

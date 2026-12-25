"""The world against the referee, command by command: mailbox to cellar."""

from pathlib import Path

import pytest

from fortress_engine.engine.session import build_session
from fortress_engine.entities.loader import EntityLoader
from tests.zork.zmachine import Zork

WORLD = Path(__file__).parents[2] / "worlds" / "zork"

SCRIPT = """
look,open mailbox,look,take leaflet,read leaflet,i,drop leaflet,look,
put leaflet in mailbox,look,close mailbox,look,open mailbox,e,n,s,e,w,
open window,open window,look,in,look,take bottle,i,take sack,open sack,look,w,
look,take lamp,take lamp,take sword,i,take rug,move rug,move rug,look,
open trap door,look,d,turn on lamp,look,u,n,s,i,turn off lamp,turn on lamp
""".replace("\n", "").split(",")


def lines(text: str) -> list[str]:
    """Return what is read, without layout: no margins nor blank lines."""
    return [" ".join(ln.split()) for ln in text.splitlines()
            if ln.strip() not in ("", ">")]


def test_the_world_is_valid():
    assert EntityLoader(str(WORLD)).validate_world() == []


# Seeds in which neither the thief nor the troll's blows, still to come, show up.
@pytest.mark.parametrize("seed", [50, 63, 110])
def test_from_the_mailbox_to_the_cellar(seed):
    said: list[str] = []
    session = build_session(WORLD, output=said.append)
    original = Zork(1, seed)
    assert len(SCRIPT) == 49
    for command in SCRIPT:
        said.clear()
        session.orchestrator.execute_turn(command)
        assert (command, lines("\n".join(said))) == (
            command, lines(original.play(command))
        )

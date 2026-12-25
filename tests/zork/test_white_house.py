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


SONG = "You hear in the distance the chirping of a song bird."


def lines(text: str) -> list[str]:
    """Return what is read, without layout: no margins nor blank lines."""
    return [" ".join(ln.split()) for ln in text.splitlines()
            if ln.strip() not in ("", ">")]


def test_the_world_is_valid():
    assert EntityLoader(str(WORLD)).validate_world() == []


FOREST = """
score,wait,examine house,open house,enter house,examine boards,n,n,
look under tree,climb tree,look,examine nest,take egg,examine egg,open egg,
look,take nest,i,d,drop egg,n,look,take leaves,look,open grate,examine grate,
s,e,e,s,e,look,u,w,s,e,look,d,d,look,u,u,w,nw,xyzzy,listen to forest,eat house
""".replace("\n", "").split(",")


def assert_same_game(script, seed, ours=0, ignore=(SONG,)):
    """Play *script* in both and compare what each command answers."""
    said: list[str] = []
    session = build_session(WORLD, output=said.append, seed=ours)
    original = Zork(1, seed)
    for command in script:
        said.clear()
        session.orchestrator.execute_turn(command)
        # The song bird sings by chance: each game has its own luck.
        mine, theirs = (
            [ln for ln in lines(text) if ln not in ignore]
            for text in ("\n".join(said), original.play(command))
        )
        assert (command, mine) == (command, theirs)


# Seeds in which the troll does not strike (ours is always 5).
@pytest.mark.parametrize("seed", [50, 63, 110])
def test_from_the_mailbox_to_the_cellar(seed):
    assert len(SCRIPT) == 49
    assert_same_game(SCRIPT, seed, 5)


def test_the_forest_and_the_canyon():
    assert len(FOREST) == 47
    assert_same_game(FOREST, 110)

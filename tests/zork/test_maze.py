"""Maze, grating, skeleton and cyclops against the referee.

The troll dies first; then only seeds in which the thief, still to come, stays
away.
"""

import re

import pytest

from fortress_engine.engine.session import build_session
from tests.zork.find_fights import OVER, TO_THE_TROLL
from tests.zork.test_white_house import SONG, WORLD, assert_same_game, lines
from tests.zork.zmachine import Zork

TO_THE_BONES = "w,s,e,u,"
TO_THE_CYCLOPS = "w,s,e,u,sw,e,s,se,"
PACK_LUNCH = (
    "s,e,open window,in,open sack,take lunch,take bottle,take garlic,out,n,w"
)


def after_the_troll(play, before):
    """Play up to his death; the fight itself is compared elsewhere."""
    for command in [*filter(None, before.split(",")), *TO_THE_TROLL]:
        play(command)
    for _ in range(30):
        if OVER.search("\n".join(play("attack troll with sword"))):
            return
    raise AssertionError("the troll would not die")


@pytest.mark.parametrize("before, script, theirs", [
    ("", TO_THE_BONES + "look,take bag,take knife,take key,i,score,diagnose,"
     "n,s,u,e,s,d,e", 3),
    ("", TO_THE_BONES + "take skeleton,look,take bag,take knife,"
     "attack skeleton with sword,sw", 2),
    ("", TO_THE_BONES + "take key,sw,u,e,u,ne,look,unlock grate,lock grate,"
     "unlock grate with sword,open grate,look,close grate,open grate,u,look,"
     "close grate,open grate,put key in grate,d,look,sw", 3),
    (PACK_LUNCH, TO_THE_CYCLOPS + "give garlic to cyclops,"
     "give bottle to cyclops,give lunch to cyclops,look,"
     "give water to cyclops,look,examine cyclops,attack cyclops with sword,"
     "look,nw", 1),
    ("", TO_THE_CYCLOPS + "attack cyclops with sword,wait,look,wait,wait,"
     "wait,wait,wait,look,i", 1),
    ("", TO_THE_CYCLOPS + "look,examine cyclops,give lamp to cyclops,u,e,"
     "listen to cyclops,talk to cyclops,take cyclops,odysseus,look,e,look,e,"
     "look,odysseus", 2),
], ids=["bones", "curse", "grating", "lunch", "temper", "nemesis"])
def test_beyond_the_troll(before, script, theirs):
    said: list[str] = []
    session = build_session(WORLD, output=said.append, seed=AT_LUNCH if before else OURS)
    original = Zork(1, theirs)

    def told(text):
        # Fights last as long as they last: the count of moves differs.
        return [re.sub(r"in \d+ moves", "in some moves", ln)
                for ln in lines(text) if ln != SONG]

    def mine(command):
        said.clear()
        session.orchestrator.execute_turn(command)
        return told("\n".join(said))

    def its(command):
        return told(original.play(command))

    after_the_troll(mine, before)
    after_the_troll(its, before)
    for command in script.split(","):
        assert (command, mine(command)) == (command, its(command))


# A seed of ours in which the troll dies without leaving a mark, and another
# in which the thief does not show up on the way to lunch.
OURS, AT_LUNCH = 18, 11


def test_what_lies_on_and_in_things():
    assert_same_game((
        "s,e,open window,in,open sack,look,take garlic,look,"
        "put garlic on table,look,take sack,look,w,take lamp,open case,"
        "put lamp in case,look,take sword,put sword in case,look,examine case,"
        "close case,close case,take lamp,look,open case,take lamp,"
        "examine lamp,turn on lamp,examine lamp,drop lamp,look,i,open mailbox,"
        "e,u,look,examine table"
    ).split(","), 110)

"""The troll and the dark against the referee.

Each game has its own luck, so the fights are compared with pairs of seeds in
which both happen to roll the same.
"""

from collections import Counter

import pytest

from fortress_engine.engine.session import build_session
from tests.zork.test_white_house import SONG, WORLD, assert_same_game, lines

TO_THE_CELLAR = (
    "s,e,open window,in,w,take lamp,take sword,move rug,open trap door,d,"
    "turn on lamp"
).split(",")

BLOWS = {
    "The troll swings his axe, but it misses.",
    "The troll's axe barely misses your ear.",
    "The axe sweeps past as you jump aside.",
    "The axe crashes against the rock, throwing sparks!",
    "The troll's swing almost knocks you over as you barely parry in time.",
    "The flat of the troll's axe skins across your forearm.",
    "The troll swings his axe, and it nicks your arm as you dodge.",
    "The axe gets you right in the side. Ouch!",
    "The flat of the troll's axe hits you delicately on the head, knocking "
    "you out.",
    "The troll's mighty blow drops you to your knees.",
    "The troll hits you with a glancing blow, and you are momentarily "
    "stunned.",
    "The troll swings; the blade turns on your armor but crashes broadside "
    "into your head.",
    "You stagger back under a hail of axe strokes.",
}


# (our seed, seed of the original, blows until he dies)
@pytest.mark.parametrize("ours, theirs, blows", [
    (68, 172, 3), (149, 194, 3), (152, 311, 3), (428, 431, 3), (182, 476, 3),
    (454, 573, 3), (214, 578, 3), (379, 622, 3), (412, 783, 3), (131, 876, 3),
    (234, 1253, 3), (398, 120, 2), (245, 153, 2), (80, 217, 2), (651, 246, 2),
    (24, 249, 2), (145, 338, 2), (490, 343, 2), (285, 489, 2), (213, 522, 2),
    (443, 535, 2), (620, 594, 2), (72, 696, 2), (159, 899, 2), (327, 1073, 2),
    (279, 1075, 2),
])
def test_a_whole_fight(ours, theirs, blows):
    script = [*TO_THE_CELLAR, "n", *["attack troll with sword"] * blows,
              "attack troll with sword"]
    assert_same_game(script, theirs, ours)


def test_what_the_troll_answers():
    script = [*TO_THE_CELLAR, *(
        "n,drop sword,attack troll with sword,attack troll,"
        "attack troll with lamp,attack troll with axe,take axe,take sword,"
        "talk to troll,listen to troll,take troll,examine troll,attack lamp,"
        "e,w,n"
    ).split(",")]
    assert_same_game(script, 5, 2, ignore=BLOWS)


def test_what_nobody_would_fight():
    assert_same_game((
        "attack mailbox,attack mailbox with leaflet,open mailbox,take leaflet,"
        "attack mailbox with leaflet,attack mailbox"
    ).split(","), 110)


def test_ways_that_are_shut():
    assert_same_game((
        "d,se,e,n,u,e,n,e,w,in,open window,in,d,u,d,w,w,d"
    ).split(","), 110, ignore=(SONG,))


def outcomes(road, seeds=120):
    """Return how often each first line answers the last command of *road*."""
    said: list[str] = []
    found = Counter()
    for seed in range(seeds):
        session = build_session(WORLD, output=said.append, seed=seed)
        for command in road.split(","):
            said.clear()
            session.orchestrator.execute_turn(command)
        found[lines("\n".join(said))[0]] += 1
    return found


def test_grues_eat_who_walks_in_the_dark():
    # Four times out of five in the original.
    found = outcomes("s,e,open window,in,u,n", 25)
    eaten = "Oh, no! You have walked into the slavering fangs of a lurking grue!"
    assert set(found) == {eaten, "You can't go that way."}
    assert 15 <= found[eaten] <= 24


# Eaten in both games: death and another chance.
def test_eaten_and_back_to_the_forest():
    script = ("s,e,open window,in,w,move rug,open trap door,d,n,look,i,"
              "score").split(",")
    assert_same_game(script, 3, 1)

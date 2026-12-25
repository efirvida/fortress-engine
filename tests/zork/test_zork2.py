"""Zork II against the referee, order by order."""

import copy
import re

import pytest

from tests.zork.test_white_house import lines
from tests.zork.zork2 import SCENES, WALK, Ours, Theirs, same_game


def test_the_whole_adventure():
    theirs, ours = same_game(",".join(WALK.values()))
    for game in (theirs, ours):
        assert "Your score would be 400 (total of 400 points)" in game.play("score")
    end = '(The ultimate adventure concludes in "Zork III: The Dungeon Master".)'
    assert end in " ".join(theirs.play("s").split())
    assert end in ours.play("s").split("\n")
    assert ours.state.current_episode_id == "episode-03"


@pytest.mark.parametrize("name", SCENES)
def test_the_same_scene(name):
    same_game(SCENES[name])


# What the Wizard says, in as many games as it takes to hear nearly all of it.
WORD = re.compile(r'"F\w+!"')


def heard(games) -> set[str]:
    """Return what the Wizard says and does when he first shows up."""
    told: set[str] = set()
    for game in games:
        for order in ("take sword", "take lamp", "s", "s", "s"):
            game.play(order)
        game.wizard()
        for _ in range(3):
            news = [x for x in lines(game.play("wait")) if x != "Time passes..."]
            if news:
                told.update(WORD.sub('"F!"', line) for line in news)
                break
    return told


def test_the_wizard_says_the_same():
    ours = Ours()
    start = copy.deepcopy(ours.state.__dict__)

    def again():
        for seed in range(1, 60):
            ours.state.__dict__.update(copy.deepcopy(start))
            ours.state.chance = str(seed)
            yield ours

    # Fear and the rest have effects on whatever one carries, and wherever.
    theirs, mine = heard(map(Theirs, range(1, 1500))), heard(again())
    assert len(mine) >= 10
    assert {x.replace("elvish sword", "lamp") for x in mine} - theirs == set()


# A spell each: what one feels, and what one can do no longer.
SPOKEN = 'speaks the word "{}!" He then vanishes, cackling gleefully.'
DEATH = "or perhaps an invisible cord stretched across the path. The resulting fall"
MAD = "You are maddened by an overwhelming ferocity, and attack the huge red dragon"
SPELLS = {
    "Feeble": (1, "fresco_room", "you feel so weak that you drop the lamp.", [
        ("diagnose", "You seem unusually weak right now."),
    ]),
    "Fumble": (2, "fresco_room", "Ooops! You dropped the lamp.", []),
    "Fear": (3, "dragon_room", "You scramble away, trying to get as far as", [
        ("look", "A ledge from the east ends here"),
    ]),
    "Filch": (4, "fresco_room", None, [
        ("take ruby", "When you touch the ruby it immediately disappears!"),
    ]),
    "Freeze": (5, "fresco_room", "You can't move a muscle.", [
        ("n", "You are frozen solid."), ("diagnose", "You are frozen stiff."),
    ]),
    "Fall": (6, "ravine_ledge", None, [("up", DEATH)]),
    "Ferment": (7, "fresco_room", "You begin to feel lightheaded.", []),
    "Fierce": (8, "dragon_room", "You rush at the Wizard, intending to tear him", [
        ("look", MAD), ("n", MAD),
    ]),
    "Float": (9, "fresco_room", "rise into the air, stopping after about five", [
        ("diagnose", "You seem somewhat light."),
    ]),
    "Fireproof": (10, "fresco_room", None, []),
    "Fence": (11, "fresco_room", None, [
        ("e", "An invisible fence of magical force bars your way."),
    ]),
    "Fantasize": (12, "fresco_room", None, [
        ("look", "On the floor lies a moby ruby."),
        ("look", "There is a copy of ZORK I here."),
        ("look", "There is a bulging chest here."),
    ]),
}


@pytest.fixture(scope="module")
def bewitched():
    """The game, just before the Wizard casts the spell one asks for."""
    ours = Ours()
    start = copy.deepcopy(ours.state.__dict__)

    def cast(number: int, room: str) -> Ours:
        ours.state.__dict__.update(copy.deepcopy(start))
        state = ours.state
        state.move("lamp", "adventurer")
        ours.play("turn on lamp")
        for thing in ("adventurer", "eye", "sword", "ruby"):
            state.move(thing, room)
        ours.play("look")
        state.set_flag("wizard_now", True)
        for fate, value in {1: 99, 2: 1, 3: 99, 4: 1, 7: 12, 8: 1}.items():
            state.set_flag(f"fate_{fate}", value)
        state.set_flag("fate_spell", number)
        return ours

    return cast


@pytest.mark.parametrize("name", SPELLS)
def test_each_spell(bewitched, name):
    number, room, comes, effects = SPELLS[name]
    game = bewitched(number, room)
    told = " ".join(lines(game.play("examine me")))
    assert SPOKEN.format(name) in told
    assert comes is None or comes in told
    for order, text in effects:
        assert (order, text in " ".join(lines(game.play(order)))) == (order, True)

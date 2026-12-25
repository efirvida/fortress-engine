"""The referee really is Zork: it runs the published games, unmodified."""

import pytest

from tests.zork.zmachine import Zork


@pytest.mark.parametrize("number, title, first, release", [
    (1, "ZORK I: The Great Underground Empire", "West of House",
     "Release 119 / Serial number 880429"),
    (2, "ZORK II: The Wizard of Frobozz", "Inside the Barrow",
     "Release 63 / Serial number 860811"),
    (3, "ZORK III: The Dungeon Master", "Endless Stair",
     "Release 25 / Serial number 860811"),
])
def test_each_game_starts(number, title, first, release):
    lines = Zork(number).intro.splitlines()
    assert title in lines and release in lines and first in lines


def test_the_way_to_the_troll():
    game = Zork(1)
    assert game.play("open mailbox") == (
        "Opening the small mailbox reveals a leaflet.\n\n>"
    )
    for command in (
        "s", "e", "open window", "enter house", "w", "take lamp", "take sword",
        "move rug", "open trap door", "turn on lamp",
    ):
        game.play(command)
    assert game.where("brass lantern") == "cretin"  # that is you
    assert game.play("d").startswith(
        "The trap door crashes shut, and you hear someone barring it."
    )
    assert game.play("n").startswith("The Troll Room\n")


def test_the_same_seed_gives_the_same_game():
    def fight(seed):
        game = Zork(1, seed)
        script = (
            "s,e,open window,enter house,w,take lamp,take sword,move rug,"
            "open trap door,turn on lamp,d,n" + ",kill troll with sword" * 4
        )
        said = []
        for command in script.split(","):
            if not game.over:
                said.append(game.play(command))
        return said

    assert fight(1) == fight(1)
    assert len({tuple(fight(seed)) for seed in range(6)}) > 1


def test_a_saved_game_comes_back():
    game = Zork(1)
    game.play("open mailbox")
    assert game.play("save") == "Ok.\n\n>"
    game.play("take leaflet")
    assert game.where("leaflet") == "cretin"
    game.play("restore")
    assert game.where("leaflet") == "small mailbox"

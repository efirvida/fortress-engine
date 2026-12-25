"""The whole of Zork I, from the mailbox to the barrow, in both games."""

from tests.zork.walkthrough import Game, finish, original, ours

BARROW = 'Inside the Barrow\nAs you enter the barrow, the door closes inexorably behind you.'


def test_the_original_can_be_finished_this_way():
    game = Game(original(15))
    assert finish(game) == 350
    assert game.told.startswith(BARROW)


def test_our_world_can_be_finished_the_same_way():
    play = ours(36)
    game = Game(play)
    assert finish(game) == 350
    assert game.told.startswith(BARROW)
    assert play.session.state.get_flag("won") is True

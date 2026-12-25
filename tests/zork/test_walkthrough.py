"""The whole of Zork I, from the mailbox to the barrow, in both games."""

from tests.zork.walkthrough import Game, finish, original, ours

BARROW = 'Inside the Barrow\nAs you enter the barrow, the door closes inexorably behind you.'

ZORK_2 = """
ZORK II: The Wizard of Frobozz

Inside the Barrow
You are inside an ancient barrow hidden deep within a dark forest. The barrow \
opens into a narrow tunnel at its southern end. You can see a faint glow at \
the far end.
A sword of Elvish workmanship is on the ground.
A strangely familiar brass lantern is lying on the ground."""


def test_the_original_can_be_finished_this_way():
    game = Game(original(15))
    assert finish(game) == 350
    assert game.told.startswith(BARROW)


def test_our_world_can_be_finished_the_same_way():
    play = ours(36)
    game = Game(play)
    assert finish(game) == 350
    assert game.told.startswith(BARROW)
    # And without a pause, the second episode, where the first leaves nothing.
    assert game.told.endswith(ZORK_2)
    assert play.session.state.current_episode_id == "episode-02"
    assert play("i") == "You are empty-handed."
    assert play("score") == (
        "Your score would be 0 (total of 400 points), in 1 move.\n"
        "This score gives you the rank of Beginner."
    )

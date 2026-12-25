"""Zork III against the referee, order by order."""

import pytest

from tests.zork.zork2 import Ours as Two
from tests.zork.zork3 import SCENES, WALK, WALKED, same_game


def test_the_whole_adventure():
    theirs, ours = same_game(",".join(WALK.values()), WALKED)
    assert theirs.z.over or "RESTART" in theirs.play("")
    assert ours.state.get_flag("score") == 7
    assert ours.state.get_flag("won") is True


@pytest.mark.parametrize("name", SCENES)
def test_the_same_scene(name):
    same_game(SCENES[name])


def test_it_starts_where_the_second_ends():
    ours = Two()
    ours.state.set_flag("won", True)
    ours.play("wait")
    assert ours.state.current_episode_id == "episode-03"
    assert ours.play("score") == (
        "Your potential is 0 of a possible 7, in 0 moves."
    )

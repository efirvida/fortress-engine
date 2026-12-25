"""The caves below, compared with the original without troll nor thief."""

import pytest

from tests.zork.calm import WALKS, armed, orders, ours, theirs


@pytest.mark.parametrize("name", WALKS)
def test_the_same_walk(name):
    seed, our_seed, _ = WALKS[name]
    z, w = theirs(seed, armed(name)), ours(our_seed, armed(name))
    for order in orders(name):
        assert (order, w(order)) == (order, z(order))

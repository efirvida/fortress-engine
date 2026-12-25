"""Find pairs of seeds whose troll fights come out word for word the same.

Our luck changes whenever the world rolls more or less often, so the pairs of
``test_troll.py`` have to be found again then::

    python -m tests.zork.find_fights
"""

import copy
import re
from multiprocessing import Pool

from fortress_engine.engine.session import build_session
from tests.zork.test_white_house import WORLD, lines
from tests.zork.zmachine import Zork

TO_THE_TROLL = (
    "s,e,open window,in,w,take lamp,take sword,move rug,open trap door,d,"
    "turn on lamp,n"
).split(",")
OVER = re.compile("cloud of sinister|You have died")
_ours: list = []


def _fight(play) -> tuple:
    """Return what each command of a fight answers, from the arrival on."""
    for command in TO_THE_TROLL[:-1]:
        play(command)
    told = [play(TO_THE_TROLL[-1])]
    while len(told) < 5 and not OVER.search("\n".join(told[-1])):
        told.append(play("attack troll with sword"))
    return tuple(tuple(turn) for turn in told)


def our_fight(seed: int) -> tuple:
    if not _ours:  # loading once, then going back to the start each time
        said: list[str] = []
        session = build_session(WORLD, output=said.append)
        _ours.extend((session, said, copy.deepcopy(session.state.__dict__)))
    session, said, start = _ours
    session.state.__dict__.update(copy.deepcopy(start))
    session.state.chance = str(seed)

    def play(command):
        said.clear()
        session.orchestrator.execute_turn(command)
        return lines("\n".join(said))

    return _fight(play)


def their_fight(seed: int) -> tuple:
    game = Zork(1, seed)
    return _fight(lambda command: lines(game.play(command)))


def main() -> None:
    with Pool(6) as pool:
        ours = pool.map(our_fight, range(600))
        theirs = pool.map(their_fight, range(1, 1000))
    first = {fight: seed for seed, fight in reversed(list(enumerate(ours)))}
    seen: set[str] = set()
    for seed, fight in enumerate(theirs, start=1):
        told = {line for turn in fight for line in turn}
        if fight in first and OVER.search(" ".join(fight[-1])) and told - seen:
            seen |= told
            print(f"({first[fight]}, {seed}, {len(fight) - 1}),")


if __name__ == "__main__":
    main()

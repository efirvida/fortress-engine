"""Play the same commands in our world and in the original, by seed.

Both games are ruled by chance, each with its own, so they are compared where
chance happens to agree.  Our luck changes whenever the world rolls more or
less often; then the pairs of seeds have to be found again::

    python -m tests.zork.games [name ...]
"""

import copy
import re
import sys
from multiprocessing import Pool

from fortress_engine.engine.session import build_session
from tests.zork.find_fights import OVER, TO_THE_TROLL
from tests.zork.test_white_house import WORLD, lines
from tests.zork.zmachine import Zork

DEAD = "****  You have died  ****"
WEAKEN = "(the thief is weakened)"  # not a command: done to both games
_ours: list = []

BONES = "w,s,e,u,"
CYCLOPS = "w,s,e,u,sw,e,s,se,"
LUNCH = "s,e,open window,in,open sack,take lunch,take bottle,take garlic,out,n,w"
HIT = ",attack thief with sword"
# name: (before the troll, after him)
SCRIPTS = {
    "bones": ("", BONES + "look,take bag,take knife,take key,i,score,diagnose,"
              "n,s,u,e,s,d,e"),
    "curse": ("", BONES + "take skeleton,look,take bag,take knife,"
              "attack skeleton with sword,sw"),
    "grating": ("", BONES + "take key,sw,u,e,u,ne,look,unlock grate,lock grate,"
                "unlock grate with sword,open grate,look,close grate,"
                "open grate,u,look,close grate,open grate,put key in grate,d,"
                "look,sw"),
    "lunch": (LUNCH, CYCLOPS + "give garlic to cyclops,"
              "give bottle to cyclops,give lunch to cyclops,look,"
              "give water to cyclops,look,examine cyclops,"
              "attack cyclops with sword,look,nw"),
    "temper": ("", CYCLOPS + "attack cyclops with sword,wait,look,wait,wait,"
               "wait,wait,wait,look,i"),
    "nemesis": ("", CYCLOPS + "look,examine cyclops,give lamp to cyclops,u,e,"
                "listen to cyclops,talk to cyclops,take cyclops,odysseus,look,"
                "e,look,e,look,odysseus"),
    "burglar": ("", BONES + "take bag,take knife" + ",wait" * 14 + ",i,look"),
    "hideaway": ("", BONES + "take bag,sw,e,s,se,odysseus,u,take chalice"
                 + HIT * 2),
    "manners": ("", CYCLOPS + "odysseus,u,talk to thief,examine thief,"
                "take thief"),
    "gift": ("", CYCLOPS + "odysseus,u,give lamp to thief,look"),
    "large bag": ("", CYCLOPS + "odysseus,u,take large bag,open large bag,"
                  "put sword in large bag"),
    "greeting": ("", CYCLOPS + "odysseus,u,listen to thief,hello thief"),
    "his end": ("", BONES + "take bag,sw,e,s,se,odysseus," + WEAKEN + ",u"
                + HIT * 2 + ",look,take chalice,i"),
    "his treasure": ("", BONES + "take bag,sw,e,s,se,odysseus,u,"
                     "give bag to thief," + WEAKEN + HIT + ",look"),
}


class Ours:
    def __init__(self, seed: int) -> None:
        if not _ours:  # loading once, then going back to the start each time
            said: list[str] = []
            session = build_session(WORLD, output=said.append)
            _ours.extend((session, said, copy.deepcopy(session.state.__dict__)))
        self.session, self.said, start = _ours
        self.session.state.__dict__.update(copy.deepcopy(start))
        self.session.state.chance = str(seed)

    def play(self, command: str) -> str:
        self.said.clear()
        self.session.orchestrator.execute_turn(command)
        return "\n".join(self.said)

    def weaken(self) -> None:
        self.session.state.set_flag("thief_loss", 4)


class Theirs(Zork):
    def __init__(self, seed: int) -> None:
        super().__init__(1, seed)

    def weaken(self) -> None:
        """Leave the thief the last of the five points of his strength."""
        (strength,) = [
            at for _, at, size in self._properties(self.object_named("thief"))
            if size == 2 and self.word(at) == 5
        ]
        self.put(strength, 1)


def told(game, name: str) -> list | None:
    """What *game* answers once the troll is dead; None if he does not die.

    The fight is compared elsewhere, and it takes as long as it takes: the
    adventurer must come out of it unhurt, and moves are not counted.
    """
    before, after = SCRIPTS[name]
    for command in [*filter(None, before.split(",")), *TO_THE_TROLL]:
        text = game.play(command)
    for _ in range(5):
        if not OVER.search(" ".join(text.split())):
            text = game.play("attack troll with sword")
    if "sinister black fog" not in " ".join(text.split()):
        return None
    if "perfect health" not in game.play("diagnose"):
        return None
    if "sword" not in game.play("i"):
        return None
    answers = []
    for command in after.split(","):
        if command == WEAKEN:
            game.weaken()
            continue
        text = re.sub(r"in \d+ moves", "in some moves", game.play(command))
        answers.append((command, lines(text)))
        if DEAD in text:
            break  # what is lost, and where, is left to chance
    return answers


def _answers(job) -> list | None:
    kind, name, seed = job
    return told(kind(seed), name)


def main() -> None:
    with Pool(6) as pool:
        for name in sys.argv[1:] or SCRIPTS:
            ours = pool.map(_answers, [(Ours, name, n) for n in range(150)])
            theirs = pool.map(_answers, [(Theirs, name, n) for n in range(1, 900)])
            seen: set[str] = set()
            for seed, answers in enumerate(theirs, start=1):
                if answers is None or answers not in ours:
                    continue
                news = {line for _, told_ in answers for line in told_} - seen
                if news:
                    seen |= news
                    print(f'("{name}", {ours.index(answers)}, {seed}),', flush=True)


if __name__ == "__main__":
    main()

"""The whole of Zork I, for our world and for the original.

Only the troll and the thief are fought as the fight goes; everything else is
the same orders for both.  ``python -m tests.zork.walkthrough [ours|theirs]
[seed]`` shows a game.
"""

import re
import sys

from fortress_engine.engine.session import build_session
from tests.zork.test_white_house import WORLD
from tests.zork.zmachine import Zork

# Going in with the egg, down to the troll.
BEGINNING = """
n,n,u,take egg,d,s,e,open window,in,open sack,take garlic,w,take lamp,
take sword,turn on lamp,e,u,take rope,d,w,open case,drop rope,drop garlic,
move rug,open trap door,d,n"""
# Bag, thief's lair with the egg as a gift, and the painting up the chimney.
TO_THE_LAIR = "w,s,e,u,take bag,sw,e,s,se,odysseus,u"
AFTER_THE_GIFT = "d,e,e,put bag in case"
PAINTING = """
drop sword,open trap door,d,s,e,take painting,n,u,w,put painting in case"""
COFFIN = """
take rope,take lamp,take garlic,open trap door,d,n,e,e,e,echo,u,e,n,take matches,n,
take wrench,take screwdriver,push yellow button,s,s,turn bolt with wrench,
drop wrench,s,sw,s,se,e,tie rope to railing,d,drop screwdriver,s,e,
take coffin,w,s,pray,e,s,e,e,e,d,d,n,open coffin,take sceptre,wave sceptre,
take pot,put sceptre in coffin,sw,u,u,nw,w,in,w,put pot in case,
take sceptre,put sceptre in case,put coffin in case,drop garlic,
drop matches"""
LAKE = """
open trap door,d,n,e,e,e,take bar?,u,nw,n,take trunk,n,take pump,n,
take trident,s,s,s,sw,sw,w,s,u,put bar in case,put trunk in case,
put trident in case,drop pump"""
HADES = """
take garlic,take matches,d,n,e,e,se,e,d,take torch,take screwdriver,
turn off lamp,s,take bell,s,take candles,take black book,d,d,ring bell,
take candles,light match,light candles with match,read black book,drop black book,
s,take skull,n,drop candles,u,n,rub mirror,n,w,n,w,n,take jade,e,
turn on lamp,put torch in basket,put screwdriver in basket,lower basket,
n,d,take bracelet,e,ne,se,sw,d,d,s,take coal,n,u,u,n,e,s,n,u,s,
raise basket,put coal in basket,lower basket,n,d,e,ne,se,sw,d,d,w,
drop all,w,take torch,take screwdriver,take coal,s,open lid,
put coal in machine,close lid,turn switch with screwdriver,open lid,
take diamond,n,put diamond in basket,put torch in basket,drop screwdriver,e,take lamp,take garlic,
take skull,take jade,take bracelet,e,u,u,n,e,s,n,u,s,raise basket,
take diamond,take torch,w"""
BACK = """
s,e,s,d,u,put torch in case,put diamond in case,put skull in case,
put jade in case,put bracelet in case"""
RIVER = """
take pump,d,n,e,e,e,u,e,d,inflate boat with pump,board boat,launch"""
SHORE = """
east,get out,open buoy,take emerald,drop buoy,take shovel,ne,
dig sand with shovel,dig sand with shovel,dig sand with shovel,
dig sand with shovel,take scarab,drop shovel,sw,s,s,w,w,sw,u,u,nw,w,in,w,
put emerald in case,put scarab in case"""
CANARY = """
take canary,take egg,put egg in case,e,e,n,n,wind canary,take bauble,s,e,in,w,
put canary in case,put bauble in case"""
THE_END = "take map,read map,look,e,e,n,w,look,sw,look,w"


# What the thief may have: treasures for the case, then what is of use.
LOOT = ["chalice", "bar", "painting", "coins", "coffin", "sceptre", "pot", "torch",
        "egg", "lantern", "garlic", "matchbook", "screwdriver", "rope"]


class Lost(Exception):
    """The adventurer died, or something was not as expected."""


class Game:
    """One game, played order by order."""

    def __init__(self, play, show: bool = False) -> None:
        self._play, self.show, self.told = play, show, ""

    def do(self, orders: str) -> str:
        """Give *orders*; what is taken must be there, unless it ends in ``?``."""
        for order in filter(None, (o.strip() for o in orders.split(","))):
            optional = order.endswith("?")
            self.told = self._play(order.rstrip("?"))
            if self.show:
                print(">", order, "|", " / ".join(self.told.split("\n"))[:300])
            if "You have died" in self.told or "take" in order and not optional and (
                "load" in self.told or "can't see" in self.told
            ):
                raise Lost(f"{order}: {self.told}")
        return self.told

    def score(self) -> int:
        return int(re.search(r"score is (\d+)", self.do("score"))[1])

    def fight(self, order: str) -> None:
        for _ in range(40):
            if "sinister black fog" in " ".join(self.do(order).split()):
                return
            if "don't have" in self.told or "slips out of your hand" in self.told:
                self.do("take sword")
        raise Lost(order)

    def rest(self) -> None:
        while "perfect health" not in self.do("diagnose"):
            self.do("wait")


    def loot(self) -> None:
        """Bring home, by armfuls, what the thief had."""
        while True:
            room = self.do("look")
            here = [what for what in LOOT if re.search(rf"\b{what}\b", room)]
            for what in here[:3]:
                self.do(f"take {what}")
            self.do("d,e,e")
            for what in here[:3]:
                treasure = what in LOOT[:LOOT.index("egg")]
                self.do(f"put {what} in case" if treasure else f"drop {what}")
            if len(here) <= 3:
                return
            self.do("w,w,u")


def original(seed: int):
    z = Zork(1, seed)
    return lambda order: z.play(order)


def ours(seed: int):
    said: list[str] = []
    session = build_session(WORLD, output=said.append, seed=seed)

    def play(order: str) -> str:
        said.clear()
        session.orchestrator.execute_turn(order)
        return "\n".join(said)

    play.session = session
    return play


def finish(game: Game) -> int:
    """Play it all; return the score on the way to the barrow."""
    game.do(BEGINNING)
    game.fight("attack troll with sword")
    game.rest()
    game.do(TO_THE_LAIR)
    game.do("give egg to thief")
    game.do(AFTER_THE_GIFT)
    game.do(PAINTING)
    game.rest()
    game.do(COFFIN)
    game.do("take sword,w,w,u")
    game.fight("attack thief with sword")
    game.do("drop sword")
    game.loot()
    game.rest()
    game.do(LAKE)
    game.do(HADES)
    game.do(BACK)
    game.do(RIVER)
    for _ in range(12):
        if "red buoy" in game.told:
            break
        game.do("wait")
    game.do("take buoy")
    game.do(SHORE)
    game.do("take canary from egg")
    game.do(CANARY)
    score = game.score()
    game.do(THE_END)
    return score


if __name__ == "__main__":
    kind = {"ours": ours, "theirs": original}[(sys.argv[1:] or ["ours"])[0]]
    for number in map(int, sys.argv[2:] or range(1, 60)):
        g = Game(kind(number), show=len(sys.argv) > 2)
        try:
            print(number, finish(g))
            print(g.told)
            break
        except Lost as lost:
            print(number, " / ".join(str(lost).split("\n"))[:250])

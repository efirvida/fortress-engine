"""Both games without the troll nor the thief: what is left hardly needs luck.

The original is calmed in its memory and ours in its state, and then they are
compared order by order.  ``python -m tests.zork.calm [name ...]`` looks for the
seeds of the walks where chance still has a say.
"""

import sys

from fortress_engine.engine.session import build_session
from tests.zork.test_white_house import WORLD, lines
from tests.zork.zmachine import CHILD, PARENT, SIBLING, Zork

ARMED = (
    "s,e,open window,in,take bottle,open bottle,w,take lamp,take sword,"
    "turn on lamp,e,u,take rope,d,w,move rug,open trap door,d,n"
).split(",")

# name: (seed of the original, our seed, orders from the troll's room)
WALKS = {
    "the dam": (1, 1, """
        e,e,look,e,wait,take bar,xyz,n,echo,look,take bar,take lamp,e,
        s,w,u,sw,ne,e,look,n,take matches,take guide,read guide,
        read matches,n,push blue button,look,push blue button,
        push yellow button,push brown button,push red button,push red button,
        take wrench,take screwdriver,take tube,open tube,squeeze tube,
        put gunk on leak,plug leak with gunk,look,examine chests,open chests,s,
        s,look,turn bolt,turn bolt with screwdriver,turn bolt with wrench,n,n,
        push yellow button,s,s,look,turn bolt with wrench,look,take bolt,
        take bubble,open dam,examine panel,w,look,n,wait,wait,wait,wait,
        look,n,look,take trunk,n,take pump,n,look,take trident,u"""),
    "the reservoir": (1, 1, """
        drop rope,e,e,e,echo,u,e,n,n,look,n,s,push yellow button,
        take wrench,drop sword,s,s,turn bolt with wrench,s,look,wait,d,
        look,wait,wait,wait,u,look,ne,e,turn bolt with wrench,s,look,d,
        look,wait,wait,wait,look,w,u,nw"""),
    "the temple": (1, 2, """
        e,e,se,read engravings,examine engravings,e,look,tie rope to sword,
        tie sword to railing,tie rope to railing,tie rope to railing,look,
        take rope,untie rope,untie rope,drop rope,take rope,d,examine railing,
        look,i,tie rope to railing,d,look,u,climb rope,examine pedestal,
        take rope,take torch,examine torch,turn off torch,look,s,take bell,
        read prayer,ring bell,d,open coffin,take sceptre,wave sceptre,look,
        take coffin,drop sword,take coffin,drop lamp,take coffin,look,u,s,d,
        look,take candles,examine candles,read book,take book,drop coffin,
        drop bottle,take candles,take book,d,drop coffin,open book,close book,
        turn page,look,pray"""),
    "the mirrors": (1, 1, """
        drop sword,e,e,se,e,tie rope to railing,d,take torch,s,take bell,
        s,take candles,take book,turn off lamp,d,look,d,look,s,in,
        attack ghosts with torch,attack ghosts,exorcise ghosts,talk to ghosts,
        read book,ring bell,take bell,ring bell,rub bell,light candles,look,
        take candles,light candles with torch,wait,look,u,n,look,rub mirror,
        look,n,s,s,w,n,w,e,n,examine mirror,take mirror,break mirror,
        look,rub mirror,break mirror with torch,rub mirror,examine mirror"""),
    "the prayer": (1, 1, """
        drop sword,e,e,se,e,tie rope to railing,d,take torch,s,take bell,
        s,pray,look"""),
    "the spirit": (1, 1, """
        drop sword,e,e,se,e,tie rope to railing,d,take torch,s,take bell,
        s,take candles,take book,burn book with torch,look,i,score,diagnose,
        wait,take bell,attack ghosts,open book,foo,pray,rub gate,hello,s,u,
        look,n,w,n,n,n,w,w,look,e,se,e,e,n,s,s,pray,look,i,score,
        diagnose"""),
    "the broken mirror": (1, 1, """
        e,e,s,s,look,examine mirror,rub mirror with sword,take mirror,
        break mirror with sword,look,examine mirror,rub mirror,
        break mirror with sword,throw rope at mirror"""),
    "the water": (1, 1, """
        drop rope,e,e,e,echo,u,nw,fill bottle,examine water,
        fill bottle with water,drink water,pour water,fill bottle,open bottle,
        fill bottle,pour water on lamp,take water,drink water,swim,cross lake,
        put bottle in lake,put lamp in chasm"""),
    "the answers": (1, 1, """
        i,put torch in bottle,ring lamp,tie lamp to sword,untie lamp,
        plug lamp with sword,squeeze lamp,turn lamp,turn lamp with sword,
        break lamp,break lamp with rope,break lamp with sword,burn lamp,
        burn lamp with sword,burn rope with lamp,swim,cross lamp,echo,
        exorcise lamp,count lamp,fill lamp,fill lamp with water,pour lamp,
        pour lamp on sword,oil lamp,oil lamp with sword,read lamp,shake lamp,
        shake bottle,drink lamp,break sword,pull lamp,stand,yell,curse"""),
    "the ceremony": (1, 2, """
        drop sword,drop bottle,e,e,e,echo,u,e,n,take matches,light match,
        look,s,s,sw,s,se,e,tie rope to railing,d,take torch,s,take bell,
        s,take candles,take book,d,d,ring bell,light match,take candles,
        light candles,light candles with match,read book,look,wait,s,look,
        take skull,n,u,u,n,look,s,wait,wait,wait,wait,wait,wait,d,
        wait,take bell,ring bell"""),
    "the canyon": (1, 1, """
        drop rope,e,e,e,echo,take bar,u,u,sw,sw,look,ne,w,look,e,ne,
        look,d,look,w,look,e,s,s,look,s,look,n,e,look,w,w,n,look,
        e,look,s,look,n,look,n,look"""),
    "the chimney": (1, 1, """
        drop rope,drop bottle,s,s,look,e,take painting,look,n,look,
        read manual,take manual,u,drop manual,drop sword,u,look,d,
        drop painting,d,w,d"""),
}


def _take_away(z: Zork, name: str) -> None:
    thing = z.object_named(name)
    place = z._relative(thing, PARENT)
    before, here = None, z._relative(place, CHILD)
    while here != thing:
        before, here = here, z._relative(here, SIBLING)
    after = z._relative(thing, SIBLING)
    if before is None:
        z.mem[z._object(place) + CHILD] = after
    else:
        z.mem[z._object(before) + SIBLING] = after
    z.mem[z._object(thing) + PARENT] = z.mem[z._object(thing) + SIBLING] = 0


def _clock(z: Zork) -> int:
    """Where what happens by itself is listed: lantern, candles, thief..."""
    for at in range(0x40, z.word(0x0E) - 30):
        w = [z.word(at + 2 * i) for i in range(15)]
        if (w[:2], w[3:5], w[6:8]) == ([0, 200], [0, 40], [1, 0xFFFF]):
            return at
    raise LookupError("the clock")


def theirs(seed: int):
    """Return the original, calm, as something that answers orders."""
    z = Zork(1, seed)
    z.put(_clock(z) + 12, 0)
    for one in ("troll", "thief"):
        _take_away(z, one)
    for _, at, size in z._properties(z.object_named("The Troll Room")):
        if size == 4 and z.mem[at + 1] >= 16:  # a way that asks for his flag
            z.set(z.mem[at + 1], 1)

    def play(order: str) -> list[str]:
        assert not z.over
        return lines(z.play(order))

    for order in ARMED:
        play(order)
    return play


def ours(seed: int, world=WORLD):
    """Return our game, calm, as something that answers orders."""
    said: list[str] = []
    session = build_session(world, output=said.append, seed=seed)
    for one in ("troll", "axe", "thief", "prowler"):
        session.state.entities[one].spatial_anchor = None
    for flag in ("troll_flag", "thief_off", "thief_dead"):
        session.state.set_flag(flag, True)

    def play(order: str) -> list[str]:
        said.clear()
        session.orchestrator.execute_turn(order)
        return lines("\n".join(said))

    for order in ARMED:
        play(order)
    return play


def orders(name: str) -> list[str]:
    return [o.strip() for o in WALKS[name][2].split(",")]


def told(play, name: str) -> list[tuple[str, list[str]]]:
    return [(order, play(order)) for order in orders(name)]


def find(name: str, most: int = 40) -> tuple[int, int] | None:
    """Return two seeds with which both games tell the same."""
    seen: list = []
    for seed in range(1, most):
        seen.append((told(theirs(seed), name), told(ours(seed), name)))
        for i, (one, _) in enumerate(seen, 1):
            for j, (_, other) in enumerate(seen, 1):
                if one == other:
                    return i, j
    return None


if __name__ == "__main__":
    for walk in sys.argv[1:] or WALKS:
        print(walk, find(walk), flush=True)

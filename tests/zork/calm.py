"""Both games without the troll nor the thief: what is left hardly needs luck.

The original is calmed in its memory and ours in its state, and then they are
compared order by order.  ``python -m tests.zork.calm [name ...]`` looks for the
seeds of the walks where chance still has a say.
"""

import re
import sys

from fortress_engine.engine.session import build_session
from tests.zork.test_white_house import SONG, WORLD, lines
from tests.zork.zmachine import CHILD, PARENT, SIBLING, Zork

ARMED = (
    "s,e,open window,in,take bottle,open bottle,w,take lamp,take sword,"
    "turn on lamp,e,u,take rope,d,w,move rug,open trap door,d,n"
).split(",")

AGAIN = "Now, let's take a look here..."

# These need garlic instead of the bottle.
MINERS = {"the bat", "the ladder", "the machine", "the torch", "the match", "the basket"}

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
    "everything": (1, 1, """
        drop all,take sword and lamp,drop sword and lamp,take all,
        take all,look,drop all"""),
    "the bat": (1, 1, """
        drop rope,e,e,e,echo,u,e,n,n,take screwdriver,s,s,s,sw,s,s,
        s,rub mirror,n,w,read granite wall,take granite wall,examine slide,n,
        w,n,look,examine bat,take bat,attack bat with sword,talk to bat,
        break bat with sword,take jade,e,look,take chain,examine chain,
        raise chain,take basket,examine basket,put screwdriver in basket,
        put sword in basket,look,lower basket,look,take basket,
        put lamp in basket,examine basket,look in basket,raise basket,
        examine basket,open basket,close basket,look in basket,open basket,
        take sword,take screwdriver,d,n,smell gas,smell odor,examine gas,
        climb stairs,d,take bracelet,look,u"""),
    "the ladder": (1, 1, """
        drop rope,e,e,e,echo,u,e,n,n,take screwdriver,s,s,s,sw,s,s,
        s,rub mirror,n,w,n,w,n,e,n,d,e,ne,se,sw,d,look,
        examine ladder,climb ladder,d,climb ladder,d,s,take coal,n,w,
        take timber,look,w,drop all,w,look,e,take lamp,w,take screwdriver,
        w,look,e,drop screwdriver,w,look"""),
    "the machine": (1, 1, """
        drop sword,e,e,e,echo,u,e,n,n,take screwdriver,s,s,s,sw,s,se,
        e,tie rope to railing,d,take torch,s,s,d,n,rub mirror,n,w,n,w,
        n,e,put screwdriver in basket,put torch in basket,lower basket,n,d,
        take bracelet,e,ne,se,sw,d,d,s,take coal,n,u,u,n,e,s,n,u,s,
        raise basket,put coal in basket,lower basket,n,d,e,ne,se,sw,d,d,
        w,drop all,w,score,look,take torch,take coal,take screwdriver,s,
        look,examine machine,take machine,close machine,open machine,
        open machine,turn switch,turn switch with torch,turn on machine,
        put coal in machine,look,turn switch with screwdriver,close lid,
        turn switch with torch,turn switch with screwdriver,look,open lid,look,
        take diamond,put torch in machine,close machine,look"""),
    "the torch": (1, 1, """
        drop sword,e,e,se,e,tie rope to railing,d,take torch,s,s,d,n,
        rub mirror,n,w,n,w,n,e,n,d,look"""),
    "the match": (1, 1, """
        drop sword,drop rope,e,e,e,echo,u,e,n,take matches,n,take tube,
        open tube,squeeze tube,s,s,s,sw,s,s,s,rub mirror,n,w,n,w,n,e,
        n,light match,wait,wait,d,light match"""),
    "the basket": (1, 1, """
        drop sword,drop rope,e,e,e,echo,u,e,n,n,take screwdriver,
        take wrench,s,s,s,sw,s,s,s,rub mirror,n,w,n,w,n,e,
        put wrench in basket,put screwdriver in basket,put lamp in basket,
        lower basket,look,raise basket,raise basket,take lamp,look"""),
    "the boat": (1, 1, """
        drop bottle,drop sword,e,e,e,echo,u,e,n,n,take wrench,
        push yellow button,s,s,turn bolt with wrench,drop wrench,w,wait,wait,
        wait,wait,wait,wait,n,n,take pump,s,s,e,d,look,inflate boat,
        examine boat,inflate boat with lamp,take boat,inflate boat with pump,
        drop boat,inflate boat with pump,look,inflate boat,read label,look,
        launch,board boat,look,i,take boat,drop pump,look,take pump,n,e,
        land,north,open boat,close boat,deflate boat,get out,board boat,
        launch,look,take label,drop label,up,east,n,wait,wait,launch,land"""),
    "the sand": (1, 1, """
        drop bottle,drop sword,e,e,e,echo,u,e,n,n,take wrench,
        push yellow button,s,s,turn bolt with wrench,drop wrench,w,wait,wait,
        wait,wait,wait,wait,n,n,take pump,s,s,e,d,inflate boat,
        board boat,launch,wait,wait,wait,wait,launch,east,look,get out,
        take shovel,ne,dig,dig sand,dig in sand with lamp,dig sand with shovel,
        dig sand with shovel,dig sand with shovel,dig sand with shovel,look,
        take scarab,sw,examine buoy,put pump in river,put rope in river,south,
        south,look,cross rainbow,west,down,n,n,take boat,s,drop boat,
        deflate boat,look,take plastic"""),
    "the buoy": (1, 1, """
        drop bottle,drop sword,e,e,e,echo,u,e,n,n,take wrench,
        push yellow button,s,s,turn bolt with wrench,drop wrench,w,wait,wait,
        wait,wait,wait,wait,n,n,take pump,s,s,e,d,inflate boat,
        board boat,launch,wait,wait,wait,wait,take buoy,east,open buoy,
        open buoy,take emerald,look,out,take shovel,drop shovel,open buoy,
        deflate boat,take emerald,close buoy,score,read label,i"""),
    "the cliffs": (1, 1, """
        drop bottle,drop sword,e,e,e,echo,u,e,n,n,take wrench,
        push yellow button,s,s,turn bolt with wrench,drop wrench,w,wait,wait,
        wait,wait,wait,wait,n,n,take pump,s,s,e,d,inflate boat,
        board boat,launch,wait,wait,wait,wait,west,look,get out,take boat,
        look,n,drop boat,n,s,west,e,look,launch,board boat,launch,e,n"""),
    "the lake": (1, 1, """
        drop bottle,drop sword,e,e,e,echo,u,e,n,n,take wrench,
        push yellow button,s,s,turn bolt with wrench,drop wrench,w,wait,wait,
        wait,wait,wait,wait,n,n,take pump,s,s,e,d,inflate boat,
        take boat,u,take wrench,turn bolt with wrench,drop wrench,w,drop boat,
        board boat,launch,wait,wait,look,launch,west,look,west,land,e,
        look,n,look,launch,south,out,n,look,e,w,board boat,launch,north"""),
    "the empty lake": (1, 1, """
        drop bottle,drop sword,e,e,e,echo,u,e,n,n,take wrench,
        push yellow button,s,s,turn bolt with wrench,drop wrench,w,wait,wait,
        wait,wait,wait,wait,n,n,take pump,s,s,e,d,inflate boat,
        take boat,u,take wrench,w,drop boat,board boat,launch,n,s,out,w,
        look,w,launch"""),
    "the torch's light": (1, 1, """
        drop bottle,drop sword,e,e,se,e,tie rope to railing,d,take torch,s,
        s,d,n,n,n,e,echo,u,e,n,n,take wrench,push yellow button,s,s,
        turn bolt with wrench,drop wrench,w,wait,wait,wait,wait,wait,wait,
        n,n,take pump,s,s,e,d,inflate boat,drop torch,look"""),
    "the rainbow": (1, 1, """
        drop bottle,drop sword,e,e,se,e,tie rope to railing,d,s,e,
        take coffin,open coffin,take sceptre,w,drop coffin,s,pray,s,n,e,d,
        d,n,look,ne,cross rainbow,wave sceptre,look,take pot,wave sceptre,
        wave sceptre,look,cross rainbow,look,cross rainbow,ne,look,
        cross rainbow,look,e,wave sceptre,west,wave sceptre,w,wave sceptre"""),
    "the fading rainbow": (1, 1, """
        drop bottle,drop sword,e,e,se,e,tie rope to railing,d,s,e,
        take coffin,open coffin,take sceptre,w,drop coffin,s,pray,s,n,e,d,
        d,n,wave sceptre,drop pump,take pot,ne,drop pot,e,wave sceptre,
        wave sceptre,w,look,drop lamp,look"""),
    "the puncture": (1, 1, """
        drop bottle,drop rope,e,e,e,echo,u,e,n,n,take wrench,
        push yellow button,s,s,turn bolt with wrench,drop wrench,w,wait,wait,
        wait,wait,wait,wait,n,n,take pump,s,s,e,n,n,take tube,
        open tube,squeeze tube,s,s,d,inflate boat with pump,board boat,look,
        examine boat,inflate boat with pump,plug boat with lamp,
        plug boat with gunk,look,inflate boat with pump,put sword in boat,look,
        board boat,take sword,look,drop sword,look,i"""),
    "the sword aboard": (1, 1, """
        drop bottle,drop rope,e,e,e,echo,u,e,n,n,take wrench,
        push yellow button,s,s,turn bolt with wrench,drop wrench,w,wait,wait,
        wait,wait,wait,wait,n,n,take pump,s,s,e,d,inflate boat,
        put sword in boat,board boat,launch,take sword,attack boat with sword"""),
    "the sharp drop": (1, 1, """
        drop bottle,e,e,e,echo,u,e,n,n,take wrench,push yellow button,s,
        s,turn bolt with wrench,drop wrench,w,wait,wait,wait,wait,wait,
        wait,n,n,take pump,s,s,e,d,inflate boat,put sword in boat,look,
        take sword,drop sword,board boat,launch,drop rope,look,out"""),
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


def heard(text: str) -> list[str]:
    """The lines of *text*, but for how many moves were made.

    When a bird sings and where a death leaves one's things is a matter of luck.
    """
    told_ = [line for line in lines(re.sub(r"in \d+ moves", "in some moves", text))
             if line != SONG]
    dead = [i for i, line in enumerate(told_) if line.startswith(AGAIN)]
    return told_[:dead[0]] if dead else told_


def theirs(seed: int, before=ARMED):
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
        return heard(z.play(order))

    for order in before:
        play(order)
    return play


def ours(seed: int, before=ARMED):
    """Return our game, calm, as something that answers orders."""
    said: list[str] = []
    session = build_session(WORLD, output=said.append, seed=seed)
    for one in ("troll", "axe", "thief", "prowler"):
        session.state.entities[one].spatial_anchor = None
    for flag in ("troll_flag", "thief_off", "thief_dead"):
        session.state.set_flag(flag, True)

    def play(order: str) -> list[str]:
        said.clear()
        session.orchestrator.execute_turn(order)
        return heard("\n".join(said))

    for order in before:
        play(order)
    return play


def orders(name: str) -> list[str]:
    return [o.strip() for o in WALKS[name][2].split(",")]


def armed(name: str) -> list[str]:
    """What comes before the walk *name*."""
    if name not in MINERS:
        return ARMED
    return [{"take bottle": "open sack", "open bottle": "take garlic"}.get(o, o)
            for o in ARMED]


def told(play, name: str) -> list[tuple[str, list[str]]]:
    return [(order, play(order)) for order in orders(name)]


def find(name: str, most: int = 40) -> tuple[int, int] | None:
    """Return two seeds with which both games tell the same."""
    seen: list = []
    for seed in range(1, most):
        seen.append(tuple(
            told(game(seed, armed(name)), name) for game in (theirs, ours)))
        for i, (one, _) in enumerate(seen, 1):
            for j, (_, other) in enumerate(seen, 1):
                if one == other:
                    return i, j
    return None


if __name__ == "__main__":
    for walk in sys.argv[1:] or WALKS:
        print(walk, find(walk), flush=True)

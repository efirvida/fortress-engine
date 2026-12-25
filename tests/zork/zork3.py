"""Zork III in both games at once, order by order.

What is left to chance is not compared: the lines in ``CHANCE``, and how many
times an order has to be repeated (``~order:what is read at last``).
``python -m tests.zork.zork3 [scene ...]`` shows where the two games differ;
with no name, the whole walk.
"""

import difflib
import os
import re
import sys

from fortress_engine.engine.session import build_session
from tests.zork.test_white_house import WORLD, lines
from tests.zork.zmachine import Zork

EPISODE = "episode-03"
HERE = 16  # the global that holds the room
UNSEEN = (9, 14)  # the flags of what is not there yet
LAMP = 126  # there is a burnt one too
# Rooms that share their name, by their number: found by comparing the exits.
ROOMS = {
    "cp_ante": 143, "cp_out": 188, "mrd": 224, "mrg": 44, "mrc": 54, "mrb":
    113, "mra": 169, "mrde": 100, "mrdw": 8, "mrge": 151, "mrgw": 48, "mrce":
    161, "mrcw": 58, "mrbe": 221, "mrbw": 119, "mrae": 51, "mraw": 178,
    "dead_end": 86, "cell": 45, "prison_cell": 225, "good_cell": 204,
    "museum_entrance": 227, "jewel_room": 103, "tech_museum": 176,
    "mid_cp_ante": 84, "mid_cp_out": 130, "mid_museum_entrance": 173,
    "mid_jewel_room": 16, "mid_tech_museum": 5, "old_tech_museum": 66,
    "old_jewel_room": 179, "old_museum_entrance": 28, "shadow_1": 30,
    "shadow_2": 69, "shadow_3": 134, "shadow_4": 186, "shadow_5": 23,
    "shadow_6": 63, "shadow_7": 123, "shadow_8": 170, "flathead_ocean": 181,
    "dead_end_5": 138, "dark_1": 177, "dark_2": 155,
}

WALKED = (2, 1)  # with these seeds nobody dies on the way

CHANCE = re.compile(
    r"[Yy]our sword (is|has)|lamp (appears|is definitely|is nearly)|footsteps"
    r"|hooded (figure|person)|[Yy]ou are (wounded|hit)|[Yy]ou dodge|giant roc"
    r"|great tremor|channel beneath your feet|southern part of the aqueduct"
    r"|sounds of the sea|movement among the trees|sparkling in the sand"
    r"|indicator above the table|Scenic Vista|loud and grating"
    r"|old and wizened|old man huddled|shiny (object|in the sand)|fish"
    r"|Geronimo|before you leaped|life would be passing|^The key is"
    r"|notably helpful|doesn't seem to work|has no effect"
    r"|^Would you like to restart|^.Type RESTART"
)

LISTED = re.compile(r"There is an? .* here|An? [\w' ]+( \(.*\))?$|[\w' ]+: ")


class Theirs:
    """The original."""

    def __init__(self, seed: int = 1) -> None:
        self.z = Zork(3, seed)
        self.play = self.z.play
        self.me = self.z.object_named("cretin")

    def go(self, thing) -> None:
        room = ROOMS.get(thing.entity_id) or self.z.object_named(thing.name)
        self.z._remove(self.me)
        self.z._insert(self.me, room)
        self.z.set(HERE, room)

    def give(self, thing) -> None:
        number = LAMP if thing.name == "lamp" else self.z.object_named(thing.name)
        self.z._remove(number)
        self.z._insert(number, self.me)
        at = self.z._object(number)
        for flag in UNSEEN:
            self.z.mem[at + flag // 8] &= ~(128 >> flag % 8) & 0xFF


class Ours:
    """Our world."""

    def __init__(self, seed: int = 1) -> None:
        self.said: list[str] = []
        self.session = build_session(
            os.environ.get("ZORK_WORLD", WORLD), EPISODE,
            output=self.said.append, seed=seed,
        )
        self.state = self.session.state

    def play(self, order: str) -> str:
        self.said.clear()
        self.session.orchestrator.execute_turn(order)
        return "\n".join(self.said)

    def go(self, thing) -> None:
        self.state.move("adventurer", thing.entity_id)
        self.state.move("eye", thing.entity_id)

    def give(self, thing) -> None:
        self.state.move(thing.entity_id, "adventurer")
        thing.components["fresh"] = False


def insist(game, order: str, answer: str) -> str:
    """Repeat *order* until it is answered with *answer*."""
    for _ in range(200):
        for one in order.split("+"):
            text = game.play(one)
        if re.search(answer, " ".join(text.split())):
            return text
        assert "have died" not in text, (order, text)
    raise AssertionError(f"{order}: never {answer!r}")


def answer(game, order: str) -> list[str]:
    """What *game* says to *order*, without what chance has a say in."""
    if order[0] == "~":
        what, _, rest = order[1:].partition(":")
        insist(game, what, rest)
        return []
    text = re.sub(r"in \d+ moves", "in some moves", game.play(order))
    said = [line for line in lines(text) if not CHANCE.search(line)]
    # Things are told in the order they last moved: after a journey, it is not
    # the same one.
    listed = iter(sorted(line for line in said if LISTED.match(line)))
    return [next(listed) if LISTED.match(line) else line for line in said]


def same_game(orders: str, seeds=(1, 1), show: bool = False):
    """Play *orders* in both; ``@room`` and ``+thing`` put things in place."""
    theirs, ours = Theirs(seeds[0]), Ours(seeds[1])
    for order in filter(None, (" ".join(o.split()) for o in orders.split(","))):
        order = order.replace(";", ",")
        if order[0] in "@+":
            thing = ours.state.get_entity(order[1:])
            for game in (theirs, ours):
                (game.go if order[0] == "@" else game.give)(thing)
            continue
        its, mine = answer(theirs, order), answer(ours, order)
        if show:
            print("  " if its == mine else "##", order)
            for line in difflib.ndiff(its, mine):
                if line[0] in "-+":
                    print("     ", "Z" if line[0] == "-" else "U", line[2:][:300])
        else:
            assert (order, mine) == (order, its)
    return theirs, ours


# From the stairs to the treasury, with the seven points.
WALK = {
    "cliff": """
        take lamp,turn on lamp,s,look,w,w,look,take bread,d,look,take
        chest,~wait:problem,tie chest to rope,~wait:familiar voice,grab
        rope,e,e,s,s,s,look,drop all,enter lake,d,~take shiny
        object:amulet,u,score""",
    "view": """
        w,look,s,look,take torch,~wait:to .II",touch table,take
        repellent,~wait:back in,~wait:to .III",touch table,drop
        torch,~wait:back in,n,enter lake,d,~take
        repellent:Taken,u,s,look""",
    "key": """
        spray repellent on me,s,s,e,look,take key,move
        cover,d,look,n,look,n,look,n,look,score""",
    "shadow": """
        take torch,w,s,s,s,take all,n,w,~wait:blocking the|before you,~attack
        figure with sword:badly hurt and defenseless,take hood,take cloak,wear
        hood,wear cloak,diagnose,i,score""",
    "old man": """
        e,n,e,ne,~sw+ne+look:wizened,wake man,give waybread to man,open secret
        door,look,sw,w,s,e,e,s,s,~look:cleft""",
    "museum": """
        e,look,turn off lamp,open stone door,open wooden door,n,look,read
        plaque,push gold machine south,push gold machine east,look,read
        plaque,examine machine,sit on seat,turn dial to 776,push
        button,~wait:marching away,look,take ring,open door,w,look,open wooden
        door,n,look,hide ring under seat,sit on seat,turn dial to 948,push
        button,look under seat,stand,open wooden door,s,open stone
        door,e,look,read plaque,take all,i,score,w,s,look,w,look,n,d,look""",
    "puzzle": """
        push south wall,n,push east wall,s,se,ne,n,push east wall,sw,s,push
        south wall,take book,push south wall,e,ne,n,n,push west wall,nw,push
        south wall,push south wall,push south wall,push east wall,s,s,push
        west wall,push north wall,ne,push west wall,push west wall,se,push
        west wall,push west wall,push north wall,push north wall,push north
        wall,nw,u,look,score,i""",
    "mirror": """
        n,w,n,n,w,w,n,e,ne,d,look,n,look,drop sword,look,s,push
        button,n,n,n,look,raise short pole,push red panel,push red panel,lower
        short pole,push mahogany panel,push mahogany panel,push mahogany
        panel,raise short pole,push red panel,push red panel,push red
        panel,push red panel,open pine panel,n,look""",
    "master": """
        knock on door,look,n,e,look,n,look,n,look,read book,turn dial to
        4,push button,s,open cell door,s,look,tell
        master "go to parapet",tell master "turn dial to 1",look,tell master
        "push button",look,unlock bronze door with key,open bronze door,s""",
}

# Places, each on its own.
SCENES = {
    "the stairs": """
        look,n,u,i,examine lamp,read lamp,s,turn on lamp,s,examine sword,take
        sword,pull sword,examine rock,take rock,e,look,s,look,ne,look""",
    "the cliff": """
        take lamp,turn on lamp,@cliff,wait,examine tree,climb tree,examine rope,take rope,untie
        rope,cut rope,climb rope,look,examine chest,open chest,examine
        rope,climb rope,climb up rope,climb down rope""",
    "the shore": """
        @flathead_ocean,wait,look,examine ocean,enter ocean,drink water,hello
        sailor,n,look""",
    "the royal hall": """
        @rocky_room,look,examine crystals,examine moss,s,look,read
        seal,examine seal,s,look""",
    "the museum door": """
        @museum_entrance,wait,look,open iron door,open stone door,open stone
        door,examine stone door,close stone door,close stone door,knock on
        stone door,close wooden door,n,open wooden door,n""",
    "the jewels": """
        @jewel_room,wait,look,examine cage,open cage,close cage,unlock
        cage,break cage,take sceptre,take ring,examine pedestal,read plaque""",
    "the machine": """
        @tech_museum,wait,look,examine grey machine,push grey machine,take
        grey machine,examine black machine,read plaque,examine
        gold machine,examine seat,look under seat,turn dial to 1200,turn dial
        to 0,turn dial,turn dial to lamp,push button,take gold machine,push
        gold machine,push gold machine west,sit on seat,open wooden
        door,s,push button,stand""",
    "the puzzle's door": """
        @cp_ante,wait,look,read note,take note,read note,examine
        hole,d,look,examine ladder,climb ladder,u,push north wall,push west
        wall,pull south wall,take note,nw,w,ne,se,sw""",
    "getting stuck": """
        @cp_ante,d,push east wall,e,look,push south wall,w,s,push south
        wall,look,push east wall,look,n,n,w,look""",
    "the side room": """
        @cp_out,wait,look,e,open door,close door,break door,knock on
        door,u""",
    "the button": """
        @mr_ante,wait,look,push button,n,look,examine beam,take beam,follow
        beam,jump over beam,look,n,n""",
    "the beam": """
        take lamp,@mreye,wait,put lamp in beam,look,examine beam,take lamp,drop
        lamp,look,s,push button,push button,look,n,look,n,look""",
    "the box from outside": """
        @mra,wait,look,examine mirror,look in mirror,push mirror,open
        mirror,break mirror,look,break mirror,look in mirror,push panel,open
        panel,break panel,n,ne,nw""",
    "the guardians": """
        @mrc,wait,look,examine guardians,hello guardians,attack
        guardians,n""",
    "the dungeon door": """
        @front_door,wait,look,open door,open panel,look in panel,knock on
        door,look""",
    "the wizard's words": """
        take lamp,turn on lamp,@front_door,look,@junction,say "frotz
        ozmoo",@mstairs,wait,say "frotz ozmoo",look""",
    "the ledge": """
        take lamp,turn on lamp,@cliff_ledge,wait,climb rope,@cliff_ledge,climb
        up rope,take rope,examine chest,open chest,look in chest,climb
        cliff,climb up cliff,climb down cliff,look""",
    "over the edge": """
        take lamp,turn on lamp,@cliff,wait,take bread,throw bread over
        cliff,climb down cliff,look,@cliff,wait,climb cliff,jump over cliff""",
    "the lake": """
        @lake_shore,wait,examine lake,drink water,enter lake,i,s,look,n,enter
        lake,w,look""",
    "the torch and the view": """
        @view_room,wait,examine table,look in table,rub table,examine
        torch""",
    "cells": """
        @parapet,wait,look,examine dial,turn dial to 9,turn dial to 0,turn dial
        to 5,turn dial,turn dial to torch,push button,look,examine pit,s,look,open
        door,open door,s,look,close door,close door,look""",
    "the master": """
        @front_door,look,@behind_door,wait,examine master,take master,give lamp to
        master,master;follow me,master;stay,master;go north,master;take
        lamp,master;open door,master;jump,attack master""",
    "the cells go round": """
        take lamp,turn on lamp,@parapet,wait,turn dial to 4,push button,s,look,open
        door,s,look,drop lamp,open bronze door,unlock bronze door,n,n,turn
        dial to 2,push button,s,open door,s,look,n,n,turn dial to 4,push
        button,s,open door,s,look""",
    "the wrong year": """
        take lamp,@tech_museum,wait,sit on seat,turn dial to 500,push
        button,look,stand,s,look,e,open stone door,e,look""",
    "the last year": """
        @tech_museum,wait,sit on seat,turn dial to 999,push button,look""",
    "too early": """
        @tech_museum,wait,sit on seat,turn dial to 775,push button,look""",
    "leaving with it": """
        take lamp,turn on lamp,@museum_entrance,wait,open stone door,n,wait,push
        gold machine south,look""",
    "walls that push back": """
        @cp_1,look,push south wall,push south wall,push south wall,look,push
        north wall,push west wall,push east wall,look,u,d""",
    "four deaths": """
        take lamp,turn on lamp,s,take sword,@aq_view,jump,look,i,score,@aq_view,jump,@aq_view,jump,@aq_view,jump""",
    "things with a use of their own": """
        +vial,+repellent,+waybread,+torch,+key,+staff,wait,examine vial,open
        vial,look in vial,drink liquid,look at me,shake repellent,read
        repellent,eat waybread,examine key,read staff,break staff,wave
        staff,burn staff with torch""",
    "the great stair and beyond": """
        take lamp,turn on lamp,@creepy_crawl,wait,look,n,s,sw,w,e,look,@aq_view,wait,look,examine
        aqueduct,examine chasm,jump,@damp_passage,wait,look""",
    "what one can say": """
        hello sailor,xyzzy,plugh,frobozz,zork,yell,pray,wait,diagnose,curse,sing,dance,swim,sleep,verbose,brief,superbrief,find
        lamp,smell lamp,kiss lamp,count lamp,follow lamp,drink lamp,wear lamp,turn lamp,push lamp,knock on lamp,look under lamp,look behind lamp,listen to lamp,burn
        lamp,cut lamp""",
    "the runes": """
        @mstairs,wait,look,read runes,examine runes,open secret door""",
}


if __name__ == "__main__":
    names = sys.argv[1:] or ["walk"]
    for name in names:
        print("==", name)
        if name == "walk":
            same_game(",".join(WALK.values()), WALKED, show=True)
        else:
            same_game(SCENES[name], show=True)

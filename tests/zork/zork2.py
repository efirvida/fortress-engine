"""Zork II in both games at once, order by order.

The Wizard is kept away, in the memory of the original and in the state of
ours: what he does is left to chance.  So are the lines in ``CHANCE``, which
are not compared.  ``python -m tests.zork.zork2 [scene ...]`` shows where the
two games differ; with no name, the whole walk.
"""

import difflib
import re
import sys

from fortress_engine.engine.session import build_session
from tests.zork.test_white_house import WORLD, lines
from tests.zork.zmachine import Zork

EPISODE = "episode-02"
NEVER = 10**6
HERE = 16  # the global that holds the room
SPELL = 111  # and the one with the spell one is under
UNDER_A_SPELL = (3922, 0x6E5A)  # what the player answers with, while it lasts
UNSEEN = (9, 14)  # the flags of what is not there yet
# The nine rooms of the maze are all called the same: here, by their number.
DIAMOND = {19: 5, 121: 2, 202: 6, 242: 4, 75: 8, 142: 3, 185: 1, 95: 9, 226: 7}

CHANCE = re.compile(
    r"white animal|beautiful unicorn|unicorn bounds|sword is|sword has"
    r"|princess (here|walks|enters|appears|climbs|presses)"
    r"|This is where the Wizard|lamp (appears|is definitely)|balloon lands"
    r"|Buzz, click, whirr|Whirr, buzz, click|^You feel a gentle|shadow"
)


class Theirs:
    """The original, with no Wizard until he is called."""

    def __init__(self, seed: int = 1) -> None:
        self.z = z = Zork(2, seed)
        self.play = z.play
        self.alarm = next(
            at + 6 for at in range(0x40, z.word(0x0E) - 12)
            if [z.word(at + 2 * i) for i in (0, 1, 3, 4)] == [0, 200, 1, 4]
        )
        z.put(self.alarm, 0)
        self.me = z.object_named("cretin")

    def wizard(self) -> None:
        self.z.put(self.alarm, 1)

    def spell(self, number: int) -> None:
        self.z.set(SPELL, number)
        self.z.put(*UNDER_A_SPELL)

    def go(self, thing) -> None:
        room = self.z.object_named(thing.name)
        self.z._remove(self.me)
        self.z._insert(self.me, room)
        self.z.set(HERE, room)

    def give(self, thing) -> None:
        number = self.z.object_named(thing.name)
        self.z._remove(number)
        self.z._insert(number, self.me)
        at = self.z._object(number)
        for flag in UNSEEN:
            self.z.mem[at + flag // 8] &= ~(128 >> flag % 8) & 0xFF

    def diamond(self) -> int:
        return DIAMOND.get(self.z.get(HERE), 0)


class Ours:
    """Our world, with no Wizard until he is called."""

    def __init__(self, seed: int = 1) -> None:
        self.said: list[str] = []
        self.session = build_session(
            WORLD, EPISODE, output=self.said.append, seed=seed
        )
        self.state = self.session.state
        self.state.set_flag("wizard_set", True)
        self.state.set_flag("wizard_in", NEVER)

    def play(self, order: str) -> str:
        self.said.clear()
        self.session.orchestrator.execute_turn(order)
        return "\n".join(self.said)

    def wizard(self) -> None:
        self.state.set_flag("wizard_in", 4)

    def spell(self, number: int) -> None:
        self.state.set_flag("spell", number)

    def go(self, thing) -> None:
        self.state.move("adventurer", thing.entity_id)
        self.state.move("eye", thing.entity_id)

    def give(self, thing) -> None:
        self.state.move(thing.entity_id, "adventurer")
        thing.components["fresh"] = False

    def diamond(self) -> int:
        room = self.state.get_entity("adventurer").spatial_anchor
        return int(room[-1]) if room.startswith("diamond_") else 0


BACK = {
    "Marble Hall": "s", "Path Near Stream": "sw", "Topiary": "w",
    "Riddle Room": "nw", "Menhir Room": "n", "Cobwebby Corridor": "ne",
    "Room 8": "e", "Cool Room": "se", "Machine Room": "w", "Tea Room": "nw",
}
# How to leave each room of the maze for the middle one, and the four bases.
MIDDLE = {5: "s", 1: "se", 3: "sw", 7: "ne", 9: "nw", 2: "s", 4: "se", 6: "sw", 8: "n"}
BASES = {8: "ne", 6: "nw", 2: "sw", 4: "se"}


def spin(game, way: str, wanted: str) -> str:
    """Take *way*, and come back, until it leads to the *wanted* room."""
    for _ in range(300):
        text = game.play(way)
        room = next(line for line in lines(text) if line in BACK)
        if room == wanted:
            return text
        game.play(BACK[room])
    raise AssertionError(f"never got to {wanted}")


def insist(game, order: str, answer: str) -> str:
    """Repeat *order* until it is answered with *answer*."""
    for _ in range(60):
        text = game.play(order)
        if answer in " ".join(text.split()):
            return text
    raise AssertionError(f"{order}: never {answer!r}")


def run_the_bases(game) -> str:
    """Find the way out of the maze, wherever each step leads."""
    ring, wanted = list(BASES), 8
    for _ in range(600):
        room = game.diamond()
        batting = room == wanted
        ahead = ring[(ring.index(room) + 1) % 4] if batting else 8
        text = game.play(BASES[room] if batting else MIDDLE.get(room, "n"))
        if "rusty squeal" in " ".join(text.split()):
            return "a rusty squeal"
        wanted = ahead if game.diamond() == ahead else 8
    raise AssertionError("lost in the maze")


def answer(game, order: str) -> list[str]:
    """What *game* says to *order*, without what chance has a say in."""
    if order == "*wizard":
        game.wizard()
        return []
    if order.startswith("*spell "):
        game.spell(int(order.split()[1]))
        return []
    if order == "#maze":
        return [run_the_bases(game)]
    if order[0] in ">~":
        what, _, rest = order[1:].partition(":")
        text = (spin if order[0] == ">" else insist)(game, what, rest)
    else:
        text = game.play(order)
    if order.startswith("attack dragon"):
        return []
    text = re.sub(r"in \d+ moves", "in some moves", text)
    return [line for line in lines(text) if not CHANCE.search(line)]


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


# From the barrow to the crypt, with the four hundred points.
WALK = {
    "start": """
        verbose,take all,turn on lamp,s,s,s,sw,s,se,in,take all from
        table,out,n,ne,fill teapot,s,sw,sw,drop sword,drop letter
        opener,drop place mat,drop matches,drop newspaper, >se:Riddle
        Room,answer "a well",e,take pearl necklace,e,put pearl necklace in
        bucket,take pearl necklace,enter bucket,look,take all,pour water in
        bucket,get out,look,drop teapot,e,look""",
    "tea": """
        take green cake,take red cake,take blue cake,eat green
        cake,look,e,look,throw red cake in pool,take candy,take
        flask,w,eat blue cake,look,nw,look,robot;go east,e,look,robot;push
        triangular button,robot;go south,s,look,take red sphere,robot;lift
        cage,look,take red sphere,n,w,look,>se:Tea Room,look,w,look,take
        teapot,drop flask,look,enter bucket,take water,get
        out,look,w,w,nw,look""",
    "dragon": """
        open box,drop pearl necklace,drop candy,drop teapot,drop red
        sphere,take sword,n,look,n,n,look,w,n,examine dragon,attack dragon
        with sword,attack dragon with sword,s,attack dragon with
        sword,s,w,look,w,look,take ruby,e,e,n,n,n,look,open chest,open
        chest,take statuette,s,e,e,d,s,s,ne,e,n,~wait:hands you the
        key,i,examine gold key,score""",
    "bank": """
        s,w,sw,drop sword,drop ruby,drop statuette,drop gold
        key,nw,n,n,w,w,nw,w,s,take portrait,n,walk through curtain,look,walk
        through south wall,look,w,w,walk through north wall,look,take
        bills,walk through north wall,look,i,score,drop portrait,drop
        bills,e,look,e,take portrait,take bills,walk through
        curtain,look,s,look,e,e,s,s,se""",
    "volcano": """
        look,drop bills,drop portrait,take newspaper,take matches,n,take
        brick,s,sw,look,take string,put string in
        brick,n,look,d,w,s,look,enter basket,open receptacle,put newspaper
        in receptacle,light match,burn newspaper with
        match,wait,look,look,look,w,tie wire to hook,get out,look,take
        coin,s,look,take purple book,open purple book,take stamp,drop purple
        book,n,look,enter basket,untie
        wire,look,look,look,look,look,look,look,look,w,tie wire to hook,get
        out,look,s,look,read card,put brick in hole,light match,light string
        with match,n,look,s,take crown,n,enter basket,untie wire,close
        receptacle,look,wait,look,wait,look,wait,look,wait,look,get
        out,look,n,e,e,se,look,i,score""",
    "oak": """
        drop crown,drop coin,drop stamp,drop matches,take place mat,take
        letter opener,n,n,n,up,look,look in keyhole,open lid,look in
        keyhole,put mat under door,put letter opener in keyhole,pull
        mat,take key,take letter opener,unlock door with key,open
        door,n,look,take blue sphere,s,d,d,s,s,score""",
    "wizard": """
        drop letter opener,drop iron key,take candy,take gold key,take
        sword,take red sphere,take blue sphere,sw,sw,look,give candy to
        lizard,unlock door with gold key,open door,s,look,s,look,read
        label,n,w,look,put red sphere on ruby stand,put blue sphere on
        sapphire stand,w,look,throw sword at aquarium,look,take clear
        sphere,s,look,n,e,put clear sphere on diamond stand,look,take black
        sphere,s,look,put black sphere in circle,look,score,hello
        demon,*wizard,wait,wait,look,give gold key to demon,n,e,n,n,ne,look""",
    "demon": """
        take pearl necklace,take violin,take ruby,take statuette,take
        coin,sw,sw,s,w,s,look,give pearl necklace to demon,give violin to
        demon,give ruby to demon,give statuette to demon,give coin to
        demon,n,e,n,n,ne,take portrait,take bills,take crown,take
        stamp,sw,sw,s,w,s,give portrait to demon,give bills to demon,give
        crown to demon,give stamp to demon,look,demon;give me the
        wand,look,take wand,score,n,e,n,n,ne""",
    "end": """
        s,look,wave wand at menhir,incant "float",look,sw,look,score,take
        collar,score,ne,s,look,d,look,#maze,score,~e:marble
        stairway,look,d,look,put collar on dog,score,look,e,look,s,open
        door,s,look,turn off lamp,look,score,open secret door""",
}

# Places, each on its own.
SCENES = {
    # What a player found who had never seen the original side by side.
    "a word for it": """
        +lamp,turn on lamp,@trophy_room,wait,examine owl,look in owl,+candy,drop
        candy,take candies,+brick,examine brick,look in brick,look into lamp""",
    "into the gazebo": """
        @garden_north,wait,enter gazebo,enter
        gazebo""",
    "out of the light": """
        take lamp,turn on lamp,+repellent,@tiny_room,wait,spray repellent on
        me,drop lamp,look,n,look,@machine_room,tell robot "go east",tell robot
        "hello" """,
    "a mat to slide": """
        +lamp,turn on lamp,+place_mat,@tiny_room,wait,slide mat under
        door,look""",
    "a mat to push": """
        +lamp,turn on lamp,+place_mat,@tiny_room,wait,push mat under
        door,look""",
    "the letter opener": """
        +lamp,turn on lamp,+letter_opener,@tiny_room,wait,open lid,put letter
        opener in keyhole,look,examine keyhole""",
    "all to the demon": """
        +lamp,turn on lamp,+palantir_4,@pentagram_room,wait,put black sphere in
        circle,+crown,+ruby,+statuette,+coin,give all to demon""",
    "the bare bench": """
        +lamp,turn on lamp,@workbench_room,wait,examine workbench,look in
        workbench,look on workbench""",
    "her": """
        +lamp,turn on lamp,@dragon_lair,wait,examine princess,kiss her""",
    "dead with the sphere away": """
        +lamp,turn on lamp,+palantir_1,@workbench_room,wait,put red sphere on
        ruby stand,@pool_room,wait,go through pool,look""",
    "the barrow": """
        @inside_barrow,look,take sword,take lamp,i,turn on lamp,examine
        lamp,n,s,look,s,look,d,s,look,sw,s,look,score,diagnose,wait,xyzzy,yell""",
    "the garden": """
        @gazebo_room,look,examine table,take matches,read matches,open
        matches,take newspaper,read newspaper,take
        teapot,look,i,out,look,s,look,s,look,examine hedge,n,w""",
    "the riddle": """
        +lamp,turn on lamp,@riddle_room,look,open door,knock on door,answer
        "a river",answer "a well",look,e,look,take pearl necklace,examine
        pearl necklace,w""",
    "the well": """
        +lamp,turn on lamp,+teapot,@well_bottom,look,read etchings,look in
        bucket,enter bucket,look,out,w,get out,look,make wish,burn bucket""",
    "the cakes": """
        +lamp,turn on lamp,@tea_room,look,read green cake,read blue
        cake,read red cake,read orange cake,take red cake,look at red
        cake,+flask,look at red cake through flask,eat orange cake""",
    "the green cake": """
        @tea_room,take blue cake,eat green cake,look,w,e,look,take
        flask,w,eat blue cake,look""",
    "the red cake": """
        @tea_room,eat red cake,look""",
    "the pool": """
        +lamp,turn on lamp,@pool_room,look,look in pool,drink tears,enter pool,open flask,look""",
    "the robot": """
        @magnet_room,look,read green paper,take green paper,hello
        robot,robot;hello,robot;take me,robot;follow me,robot;read green
        paper,robot;eat lamp,give green paper to robot,look,robot;drop green
        paper,look""",
    "the buttons": """
        @machine_room,look,push round button,push square button,push
        triangular button""",
    "the cage": """
        @cage_room,look,take red sphere,look,n,look,look,look,look""",
    "the dragon": """
        +lamp,turn on lamp,@dragon_room,look,n,give lamp to dragon""",
    "the ice": """
        +lamp,turn on lamp,+sword,@glacier_room,look,w,examine ice,melt
        ice,attack ice with sword,melt ice with lamp,e,look""",
    "the lair": """
        +lamp,turn on lamp,@dragon_lair,look,examine princess,look,open chest""",
    "the bank": """
        +lamp,turn on
        lamp,@bank_entrance,look,nw,look,n,look,s,ne,look,e,look,n,read
        lettering,take curtain,s,look,take portrait,n,e,drop portrait,e""",
    "the vault": """
        +lamp,turn on lamp,@bank_entrance,nw,w,s,n,walk through curtain,walk
        through south wall,walk through north wall,take bills,walk through
        south wall,walk through north wall,look,read paper""",
    "the library": """
        +lamp,turn on lamp,@library,look,take white book,read white
        book,take blue book,read blue book,read purple book,open purple
        book,read green book,open blue book,look,read stamp""",
    "the box": """
        +lamp,turn on lamp,@safe_room,look,open box,take box,look in
        box,+brick,put lamp in hole,put brick in hole,look,n,look""",
    "the basket": """
        +match,+newspaper,+lamp,turn on lamp,@volcano_bottom,look,examine basket,look in basket,enter basket,look in basket,look,open receptacle,look,put lamp in receptacle,put
        newspaper in receptacle,look,close receptacle,open bag,read
        label,take receptacle,tie wire to lamp,n,get out,n""",
    "the crown": """
        +lamp,turn on lamp,@safe_room,+crown,i,drop crown""",
    "the menhir": """
        +lamp,turn on lamp,@menhir_room,look,examine menhir,read menhir,take
        menhir,look behind menhir,sw,s,look,n""",
    "the kennel": """
        +lamp,turn on lamp,@kennel,look,take collar,examine collar,wear
        collar""",
    "cerberus": """
        +lamp,turn on lamp,@cerberus_room,look,e,hello dog,+collar,put
        collar on dog,look,pet dog,take collar,e,look""",
    "his bite": """
        +lamp,turn on lamp,+sword,@cerberus_room,attack dog with sword""",
    "the crypt": """
        +lamp,turn on lamp,@crypt_anteroom,look,s,open door,s,look,read
        crypt,open crypt,take heads,turn off lamp,look,turn on lamp,look,n""",
    "the tiny room": """
        +lamp,turn on lamp,+place_mat,+letter_opener,@tiny_room,look,n,open
        door,look in keyhole,open lid,look in keyhole,put letter opener in
        keyhole,put mat under door,look,put letter opener in keyhole,pull
        mat,take key,take letter opener,unlock door with key,open
        door,n,look,take blue sphere,examine blue sphere,s,close door,lock
        door with key,look""",
    "the lizard": """
        +lamp,turn on lamp,@guardian_room,look,open door,attack
        door,+candy,look,give candy to lizard,look,wake
        lizard,+gold_key,unlock door with lamp,unlock door with gold
        key,open door,look,s,look""",
    "the trophies": """
        +lamp,turn on lamp,@trophy_room,look,read label,read degree,take
        wands,open cabinet,examine cabinet,n,w,look,take candles,take ruby
        stand""",
    "the aquarium": """
        +lamp,turn on lamp,@aquarium_room,look,examine aquarium,look in
        aquarium,attack serpent,take serpent""",
    "the glass": """
        +lamp,turn on lamp,+bat,@aquarium_room,throw lamp at
        aquarium,throw bat at aquarium,take clear sphere,take serpent""",
    "the murk": """
        @aquarium_room,in,look,wait""",
    "the spheres": """
        +lamp,turn on
        lamp,@workbench_room,+palantir_1,+palantir_2,+palantir_3,put red sphere on ruby stand,look,put blue sphere on sapphire stand,look,put clear sphere on
        diamond stand,look,take black sphere,examine black sphere,look in
        black sphere""",
    "the demon": """
        @pentagram_room,look,enter pentagram,+palantir_4,*wizard,put black
        sphere in circle,wait,wait,look,hello demon,attack demon,demon;kill
        dog,wizard;hello,give lamp to demon,+violin,give violin to
        demon,+pearl,give pearl necklace to demon,+coin,give coin to
        demon,+statuette,give statuette to demon,+stamp,give stamp to
        demon,+portrait,give portrait to demon,+rose,give rose to
        demon,+ruby,give ruby to demon,+crown,give crown to
        demon,+bills,give bills to demon,+gold_key,give gold key to
        demon,+collar,give collar to demon,look,demon;kill dog,demon;kill
        lamp,demon;examine me,demon;find me,demon;go north,demon;give me the
        wand,look,take wand,look""",
    "the wand": """
        +lamp,turn on lamp,+wand,i,wave wand,raise wand,rub wand,wave wand
        at wand,wave wand at lamp,wave wand,say "float",look,take
        lamp,wait,wait,wait,wait,wait,wait,wait,wait,wave wand at lamp""",
    "feeble": """
        +lamp,turn on lamp,+wand,@cerberus_room,wave wand at dog,incant
        "feeble",look""",
    "filched": """
        +lamp,turn on lamp,+wand,@trophy_room,wave wand at cabinet,incant
        "filch",look""",
    "frozen": """
        +lamp,turn on lamp,+wand,+bat,@pentagram_room,drop bat,wave wand at
        bat,incant "freeze",take bat""",
    "fried": """
        +lamp,turn on lamp,+wand,+bat,@pentagram_room,drop bat,wave wand at
        bat,incant "fry",look""",
    "no such things": """
        +lamp,turn on lamp,take dragon,attack dragon,drop
        dragon,wave dragon,read dragon,score,eat lamp,burn
        lamp,smell lamp,count lamp,climb lamp,open lamp,close lamp,pull
        lamp,turn lamp,ring lamp,wear lamp,inflate lamp,drink
        lamp,kiss lamp,wake lamp,xyz""",
    "the marble hall": """
        +lamp,turn on lamp,@marble_hall,look,take brick,wait,s""",
    "verbosity": """
        +lamp,turn on
        lamp,@marble_hall,look,n,n,s,s,verbose,n,n,s,brief,n,superbrief,s,n,brief,s,look""",
    "under a spell: feeble": """
        +lamp,turn on lamp,+bat,@fresco_room,look,*spell
        1,diagnose,look,drop bat,take bat,e""",
    "under a spell: afraid": """
        +lamp,turn on lamp,+bat,@fresco_room,look,*spell
        3,diagnose,look,wait""",
    "under a spell: frozen by him": """
        +lamp,turn on lamp,+bat,@fresco_room,look,*spell
        5,look,n,diagnose,i,wait,wait""",
    "under a spell: light-headed": """
        +lamp,turn on lamp,+bat,@fresco_room,look,*spell 7,look,diagnose""",
    "under a spell: afloat": """
        +lamp,turn on lamp,+bat,@fresco_room,look,*spell 9,look,n,e,drop
        bat,take bat,diagnose,i,wait""",
    "under a spell: fireproof": """
        +lamp,turn on lamp,+bat,@fresco_room,look,*spell
        10,look,diagnose,burn bat,e""",
    "under a spell: fenced": """
        +lamp,turn on lamp,+bat,@fresco_room,look,*spell
        11,look,n,e,w,diagnose""",
    "under a spell: clumsy": """
        +lamp,turn on lamp,+bat,@fresco_room,look,*spell 2,diagnose,look""",
    "under a spell: a light touch": """
        +lamp,turn on lamp,+bat,@fresco_room,look,*spell 4,look,drop
        bat,take bat,@safe_room,look,diagnose""",
}


if __name__ == "__main__":
    for name in sys.argv[1:] or ["walk"]:
        print("=====", name)
        same_game(",".join(WALK.values()) if name == "walk" else SCENES[name], show=True)

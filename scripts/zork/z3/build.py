"""Write episode 3 of worlds/zork: data from ZIL, rules by hand.

Run it through scripts/zork/build.py, after z2.  The tools and the rules any
Zork has are in ../common.py; each zone is a file of this folder, read in
order: shadow, cliff, lake, museum, puzzle, mirror, master, death, words.

Long texts are not typed again: ``t('How it starts')`` is the one text of the
source that starts so.
"""
import shutil
import sys
from pathlib import Path

S = Path(__file__).parent; R = S.parents[2]; ZIL = S.parent/'zil'/'z3'
sys.path.insert(0, str(R/'scripts'))
import import_zil as z
T = {}; TEXTS = {}
def texts(form):
    for part in form:
        if isinstance(part, z.Text): yield str(part)
        elif isinstance(part, list): yield from texts(part)
# The game as it was sold differs from its source in a letter here and there.
AS_SOLD = {'surprisingly shiny': 'suprisingly shiny'}
for name in ('gglobals', '3dungeon', '3actions'):
    source = (ZIL/f'{name}.zil').read_text(encoding='latin-1'); T.update(z.things(source))
    for said in texts(z.read(source)):
        for ours, theirs in AS_SOLD.items(): said = said.replace(ours, theirs)
        TEXTS[said] = None
def t(start):
    """The text of the source that starts with *start*; the whole of it."""
    found = [x for x in TEXTS if x.lstrip().startswith(start)]
    found = [x for x in found if x.strip() == start] or found
    if len(found) != 1: raise SystemExit(f'{len(found)} texts start with {start!r}')
    return found[0].strip()
W = Path(sys.argv[1]) if len(sys.argv) > 1 else R/'worlds'/'zork'
E = 'episode-03'
if (W/E).exists(): shutil.rmtree(W/E)
exec((S.parent/'common.py').read_text())

ROOMS = [n for n, x in T.items() if x['kind'] == 'ROOM' and n != 'CP']
CEILING = 'zork2_stair'  # where it begins
MIRRORS = 'MRA MRB MRC MRG MRD MRAE MRAW MRBE MRBW MRCE MRCW MRGE MRGW MRDE MRDW IN-MIRROR MREYE FRONT-DOOR'.split()
# Said by rules, because it changes.
DESC = dict.fromkeys(MIRRORS+'CLIFF CLIFF-LEDGE KEY-ROOM AQ-2 AQ-3 FLATHEAD-OCEAN VIEW-ROOM MSTAIRS MUSEUM-ANTE MUSEUM-ENTRANCE MID-MUSEUM-ENTRANCE OLD-MUSEUM-ENTRANCE JEWEL-ROOM MID-JEWEL-ROOM OLD-JEWEL-ROOM TECH-MUSEUM MID-TECH-MUSEUM OLD-TECH-MUSEUM CP-ANTE MID-CP-ANTE CP-OUT MID-CP-OUT PARAPET CELL GOOD-CELL NORTH-CORRIDOR SOUTH-CORRIDOR BEHIND-DOOR'.split(), '')
SCENERY = 'RUBBLE CHASM GLOBAL-WATER STAIRS CPDOOR GUARDIAN ROSE MASTER MIRROR PANEL CHANNEL WOODEN-WALL BRONZE-DOOR CELL-DOOR GOOD-LOCKED-DOOR LOCKED-DOOR FLAMING-PIT PARAPET-OBJ DUNGEON-PANEL DUNGEON-DOOR SECRET-DOOR CLEFT IRON-DOOR JEWEL-DOOR WOODEN-DOOR ROBOT GLOBAL-ROPE GLOBAL-MAN CLIFF-OBJECT STONE-WALL LAKE LEDGE LADDER AQUEDUCT WATER-CHANNEL MOSS FISH CRYSTALS'.split()
PSEUDO = {'MIST': 'mist', 'QUICKS': 'quicksand', 'SWAMP': 'swamp', 'SHORE': 'shore', 'BEACH': 'shore', 'WATERF': 'waterfall', 'ARCH': 'arch', 'TORCH': 'wall_torches'}
DOORS = {'JEWEL-DOOR': 'jewel_open', 'WOODEN-DOOR': 'tech_open', 'SECRET-DOOR': 'secret_open', 'DUNGEON-DOOR': 'dungeon_open', 'CELL-DOOR': 'cell_open', 'BRONZE-DOOR': 'bronze_open'}
NOWAY = "You can't go that way."

TITLE = 'ZORK III: The Dungeon Master'; WEAPONS = ['sword']; TOOLS = ['hands', 'key']; FLAMES = ('torch',)

SCENERY.remove('CRYSTALS')
rooms = places(ROOMS, DESC, SCENERY, PSEUDO, DOORS)
GONE = 'GLOBAL-OBJECTS LOCAL-GLOBALS ROOMS NOT-HERE-OBJECT PSEUDO-OBJECT ADVENTURER CPEWL CPWWL CPSWL CPNWL IT INTNUM INTDIR WATER'.split()
OBJ = [n for n, x in T.items() if x['kind'] != 'ROOM' and x.get('IN') not in ('GLOBAL-OBJECTS', 'ROOMS') and n not in SCENERY and n not in GONE]
objs = [obj(n) for n in reversed(OBJ)] + [obj(n, at=None) for n in SCENERY]
by = {o['entity_id']: o for o in objs}
objs += [marker(i, a.split()[0], None, a) for i, a in (('mist', 'mist'), ('quicksand', 'quicksand'), ('swamp', 'swamp'), ('shore', 'shore beach'), ('waterfall', 'waterfall'), ('arch', 'arch'), ('wall_torches', 'torches'))]
WALLS = {'north': 'northern', 'south': 'southern', 'east': 'eastern', 'west': 'western'}
objs += company() + [marker(i, n, 'self', a) for i, n, a in (('wish', 'wish', 'wish bless'), ('compass', 'compass', 'compass'), ('tunnel', 'tunnel', 'dark smoky tunnel crawlway passage'), ('pathobj', 'passage', 'forest narrow long winding trail path'),
    ('debris', 'dust and debris', 'dust debris'), ('voices', 'voices', 'armed voice voices guards officials'), ('cpladder', 'ladder', 'ladder'), ('ocean', 'Flathead Ocean', 'flathead ocean'), *((f'{d}_wall', f'{n} wall', f'{d} {n} wall') for d, n in WALLS.items()))]
for o in objs: by[o['entity_id']] = o
LOOSE = [o['entity_id'] for o in objs if o['components']['takeable']]
SURFACES = ['pedestal']
ACTORS = ['shadow', 'man', 'dungeon_master', 'old_man', 'guardian', 'global_man', 'master']
VALUES = {}
def change(i, at=..., **components):
    """Put right what the source says of a thing."""
    if at is not ...: by[i]['spatial_anchor'] = at
    by[i]['components'].update(components)
def room_of(i): return next(r for r in rooms if r['entity_id'] == i)

# ---- what happens by itself, in order
D = Clock(38)
def alarm(name, *cases, rolls=()):
    """What happens when *name*, the turns left, runs out: the first case that fits."""
    now = f'{name}_now'
    D('', [eq(name, 1)], [setf(name, 0), setf(now)]); D('', [FL(name, 'gt', 1)], [add(name, -1)])
    if rolls: D('', [on(now)], [roll(r) for r in rolls])
    for text, when, ops in cases: D(text, [on(now), *when], [setf(now, False), *ops])
    D('', [on(now)], [setf(now, False)])
def every(name, when, *cases, rolls=()):
    """What happens every turn while *when*: the first case that fits."""
    now = f'{name}_now'
    D('', when, [setf(now), *(roll(r) for r in rolls)])
    for text, more, ops in cases: D(text, [on(now), *more], [setf(now, False), *ops])
    D('', [on(now)], [setf(now, False)])
def one_of(texts_, when, ops=(), by_='say'):
    """The cases of an alarm that says one of *texts_*, by the number *by_*."""
    n = len(texts_)
    return [(x, [*when, *between(by_, 60*i//n+1, 60*(i+1)//n)], list(ops)) for i, x in enumerate(texts_)]
def spoken(who, text, when=(), ops=(), p=20):
    """What *who* does when talked to, whatever is said."""
    for v in ('hello', 'talk', 'tell', 'answer', 'say'): rule(v, text, who, when, ops, p=p)
    rule('@any', text, None, when, ops, p=p, who=who)
def bold(verb, text, target, when=(), ops=(), p=20):
    """*verb* with whatever it is done with; or with nothing, if it does not ask for it."""
    if verb not in ('break', 'attack'): rule(verb, text, target, when, ops, p=p)
    rule(verb, text, target, when, ops, p=p, instrument='*')
def flash(at_, text, when=(), p=0):
    """What is read of a place even when one already knows it."""
    room(at_, text, when, p); rule('@flash', '\n'+text, 'eye', list(when), p=p, location=at_)
def still(who): rule('@scene', '{here}', who, p=10)
def gate(from_, dir_, *cases):
    """A way out that leads here or there: the first of *cases* that fits.

    One stands for an instant on a threshold, where the turn decides."""
    way(from_, dir_, f'threshold_{dir_}')
    for text, when, to in cases: tick(text, [isin('player', f'threshold_{dir_}'), isin('eye', from_), *when], [tp('player', to)], gate.p); gate.p = round(gate.p-.001, 3)
gate.p = 96
COMPASS = ('north', 'south', 'east', 'west', 'nw', 'ne', 'se', 'sw', 'up', 'down', 'in', 'out')
objs += [marker(f'threshold_{d}') for d in COMPASS]
EASY = "That's easy for you to say since you don't even have the {name}."
POINT = lambda what: (off(f'point_{what}'), [setf(f'point_{what}'), add('score', 1)])
POTENTIAL = '\n\nYour potential is {flag:score} of a possible 7, in {flag:moves} moves.'
def worth(what, *when):
    """One of the seven points: the first time that *when*."""
    tick('', [*when, off(f'point_{what}')], [setf(f'point_{what}'), add('score', 1)], 80)

# ---- words: those of the other episodes, and more
words = yaml.safe_load((W/'shared/vocabulary.yaml').read_text(encoding='utf-8'))
words['prepositions']['recipient'] += [x for x in ('over', 'about') if x not in words['prepositions']['recipient']]
VERBS = words['verbs']; known = {w_: v for v, ws in VERBS.items() for w_ in (v, *ws)}

# ---- what any Zork has
for i_ in ('lamp', 'torch'): change(i_, light=i_ == 'torch')
change('lamp', at='zork2_stair', first='Your old friend, the brass lantern, is at your feet.', fresh=True)
for o_ in objs:
    if o_['entity_id'] in map(low, OBJ):
        flags_ = T[zil(o_['entity_id'])].get('FLAGS', [])
        if 'FOODBIT' in flags_: o_['components']['food'] = True
        if 'WEARBIT' in flags_: o_['components']['wearable'] = True
looking(SURFACES); handling()
LAMP_SAYS = [(200, 'The lamp appears a bit dimmer.'), (500, 'The lamp is definitely dimmer now.'), (600, 'The lamp is nearly out.'), (650, "You'd better have more light than from the lamp.")]
lamp('lamp', LAMP_SAYS, 650)
# How it all begins: what is so until somebody changes it.
START = [setf('begun'), setf('view_in', 4), setf('view', 1), setf('rope_flag'), setf('aq_flag'), setf('guards'), setf('mirror_1'), setf('mirror_2'), setf('mloc', 'mrb'), setf('mdir', 6), setf('dial', 1), setf('tech_open'), setf('machine_bare'), setf('year', 948), setf('tm_year', 948)]
save('basics')
for zone in ('shadow', 'cliff', 'lake', 'museum', 'puzzle', 'mirror', 'master', 'death', 'words'):
    exec((S/f'{zone}.py').read_text()); save(zone)
tick('', [off('begun')], START, 99)
exec((S.parent/'talk.py').read_text())
for o_ in objs:
    if o_['components'].get('readable') and not o_['components'].get('text'): rule('examine', "There's nothing special about the {name}.", o_['entity_id'], p=5)
save('answers')
scenery([low(n) for n in SCENERY]+sorted(set(PSEUDO.values())))
scoring(7, [], {}, {})
for one_, moves_ in (([FL('moves', 'ne', 1)], 'moves'), ([eq('moves', 1)], 'move')): rule('score', f'Your potential is {{flag:score}} of a possible 7, in {{flag:moves}} {moves_}.', '@none', one_, free=True)

for v, ws in MORE.items():
    if v not in VERBS: VERBS[v] = []
    VERBS[v] += [x for x in ws if x not in known and x not in VERBS[v]]
for r_ in rules:
    v = r_['clique']['verb'].removeprefix('@each ')
    if not v.startswith('@') and v not in VERBS: print('unknown verb:', v); VERBS[v] = []
absent(); save('talk')
w('shared/vocabulary.yaml', words)

w(f'{E}/macros/exits.yaml', ways); w(f'{E}/things/things.yaml', objs)
w(f'{E}/scenery/eye.yaml', marker('eye', at=CEILING))
room_of('zork2_stair')['components'].update(seen=True, visited=True)
w(f'{E}/rooms/rooms.yaml', rooms)
stair = T['ZORK2-STAIR']
w('episodes/episode-03.yaml', {'id': E, 'name': TITLE, 'order': 3, 'requires': ['episode-02'], 'start_anchor': 'zork2_stair',
    'description': f"{t('As in a dream, you see yourself')}\n\n{stair['DESC']}\n{stair['LDESC']}\n{by['lamp']['components']['first']}",
    'goal': {'conditions': [on('won')], 'output': POTENTIAL.strip()}, 'carry_over': {}})
print(len(rooms), 'rooms', len(ways), 'exits', len(objs), 'things', len(rules), 'rules')

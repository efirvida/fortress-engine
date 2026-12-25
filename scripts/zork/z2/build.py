"""Write episode 2 of worlds/zork: data from ZIL, rules by hand.

Run it through scripts/zork/build.py, after z1.  The tools and the rules any
Zork has are in ../common.py; each zone is a file of this folder, read in
order: garden, oak, well, bank, volcano, maze, wizard, words.
"""
import shutil
import sys
from pathlib import Path

S = Path(__file__).parent; R = S.parents[2]; ZIL = S.parent/'zil'/'z2'
sys.path.insert(0, str(R/'scripts'))
import import_zil as z
T = {**z.things((ZIL/'gglobals.zil').read_text(encoding='latin-1')), **z.things((ZIL/'2dungeon.zil').read_text(encoding='latin-1'))}
W = Path(sys.argv[1]) if len(sys.argv) > 1 else R/'worlds'/'zork'
E = 'episode-02'
if (W/E).exists(): shutil.rmtree(W/E)
exec((S.parent/'common.py').read_text())

ROOMS = [n for n, t in T.items() if t['kind'] == 'ROOM']
CEILING = 'inside_barrow'  # where it begins
# Said by rules, because it changes.
DESC = dict.fromkeys('CAROUSEL-ROOM RIDDLE-ROOM GLACIER-ROOM MENHIR-ROOM CRYPT-ANTEROOM CRYPT-ROOM ZORK3 GUARDIAN-ROOM WIZARDS-WORKSHOP IN-AQUARIUM WIZARDS-QUARTERS LEDGE-2 SAFE-ROOM TELLER-WEST TELLER-EAST DREARY-ROOM TINY-ROOM DEAD-PALANTIR-1 DEAD-PALANTIR-2 DEAD-PALANTIR-3 DEAD-PALANTIR-4'.split(), '')
DESC.update({'MAGNET-ROOM': 'You are in a circular room with a low ceiling. There are exits to the east and southeast.', **{f'DIAMOND-{i}': '' for i in range(1, 10)}})
SCENERY = 'BRIDGE CHASM STREAM MOSS GLOBAL-WATER GLOBAL-UNICORN GAZEBO ROSE-BUSH STAIRS DWINDOW CRYPT-DOOR DIM-DOOR WIZ-DOOR GLOBAL-MENHIR MENHIR GLOBAL-CERBERUS GLOBAL-WIZARD-CASE WELL SEWL SWWL SNWL SSWL PDOOR PWINDOW GLOBAL-PALANTIR'.split()
PSEUDO = {'STALAGMITE': 'stala', 'STALACTITE': 'stala', 'CRACK': 'crack', 'TOMB': 'tomb', 'CRYPT': 'tomb', 'MORTAR': 'mortar', 'PESTLE': 'mortar', 'OWL': 'owl', 'HOMUNCULI': 'owl', 'RIDDLE': 'riddle', 'HOLE': 'mouse_hole'}
DOORS = {'CRYPT-DOOR': 'crypt_open', 'WIZ-DOOR': 'wiz_open', 'RIDDLE-DOOR': 'riddle_open', 'PDOOR': 'oak_open'}
NOWAY = "You can't go that way."

TITLE = 'ZORK II: The Wizard of Frobozz'; WEAPONS = ['sword', 'bat']; TOOLS = ['hands', 'letter_opener', 'key']; FLAMES = ('match',)

rooms = places(ROOMS, DESC, SCENERY, PSEUDO, DOORS)
OBJ = [n for n, t in T.items() if t['kind'] != 'ROOM' and t.get('IN') not in ('GLOBAL-OBJECTS', 'ROOMS') and n not in SCENERY and n not in ('GLOBAL-OBJECTS', 'ROOMS', 'NOT-HERE-OBJECT', 'PSEUDO-OBJECT', 'ADVENTURER')]
objs = [obj(n) for n in reversed(OBJ)] + [obj(n, at=None) for n in SCENERY]
by = {o['entity_id']: o for o in objs}
objs += [marker(i, n, None, a) for i, n, a in (('stala', 'stalagmite', 'stalagmite stalactite'), ('crack', 'crack', 'crack'), ('tomb', 'tomb', 'tomb crypt'), ('mortar', 'mortar', 'mortar pestle'), ('owl', 'owl', 'owl homunculi'), ('riddle', 'riddle', 'riddle'), ('mouse_hole', 'hole', 'hole'))]
objs += company() + [marker(i, n, 'self', a) for i, n, a in (('wish', 'wish', 'wish bless'), ('compass', 'compass', 'compass'), ('global_princess', 'beautiful princess', 'beautiful young princess woman lady'), ('tunnel', 'tunnel', 'dark smoky tunnel crawlway passage'), ('pathobj', 'passage', 'narrow long winding trail path'))]
for o in objs: by[o['entity_id']] = o
LOOSE = [o['entity_id'] for o in objs if o['components']['takeable']]
SURFACES = [low(n) for n in OBJ if 'SURFACEBIT' in T[n].get('FLAGS', [])]
ACTORS = [low(n) for n in OBJ+SCENERY if 'ACTORBIT' in T[n].get('FLAGS', [])]
VALUES = {low(n): int(T[n]['VALUE']) for n in OBJ if 'VALUE' in T[n] and T[n]['VALUE'] != '0'}
hide = lambda *names: [by[n]['components'].update(hidden=True) for n in names]
def change(i, at=..., **components):
    """Put right what the source says of a thing."""
    if at is not ...: by[i]['spatial_anchor'] = at
    by[i]['components'].update(components)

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
def spoken(who, text, when=(), ops=(), p=20):
    """What *who* does when talked to, whatever is said."""
    for v in ('hello', 'talk', 'tell', 'answer', 'say'): rule(v, text, who, when, ops, p=p)
    rule('@any', text, None, when, ops, p=p, who=who)
def bold(verb, text, target, when=(), ops=(), p=20):
    """*verb* with whatever it is done with, or with nothing."""
    rule(verb, text, target, when, ops, p=p); rule(verb, text, target, when, ops, p=p, instrument='*')
DUMMY = ['Look around.', "You think it isn't?", "I think you've already done that."]
EASY = "That's easy for you to say since you don't even have the {name}."

# ---- words: those of the first episode, and more
words = yaml.safe_load((W/'shared/vocabulary.yaml').read_text(encoding='utf-8'))
VERBS = words['verbs']; known = {w_: v for v, ws in VERBS.items() for w_ in (v, *ws)}

# ---- what any Zork has
change('lamp', light=False); change('match', light=False)
for o_ in objs:
    if o_['entity_id'] in map(low, OBJ) and 'FOODBIT' in T[zil(o_['entity_id'])].get('FLAGS', []): o_['components']['food'] = True
looking(SURFACES); handling()
LAMP_SAYS = [(200, 'The lamp appears a bit dimmer.'), (500, 'The lamp is definitely dimmer now.'), (600, 'The lamp is nearly out.'), (650, "You'd better have more light than from the lamp.")]
lamp('lamp', LAMP_SAYS, 650)
save('basics')
for zone in ('garden', 'oak', 'well', 'bank', 'volcano', 'maze', 'wizard', 'words'):
    f = S/f'{zone}.py'
    if zone == 'wizard': glow()  # the sword looks before he comes
    exec(f.read_text()); save(zone)
exec((S.parent/'talk.py').read_text()); maddened()
for o_ in objs:
    if o_['components'].get('readable') and not o_['components'].get('text'): rule('examine', "There's nothing special about the {name}.", o_['entity_id'], p=5)
save('answers')
scenery([low(n) for n in SCENERY if n not in ('GLOBAL-UNICORN', 'MENHIR', 'DIM-DOOR')]+sorted(set(PSEUDO.values())))
RANKS = [(0, 'Beginner'), (41, 'Amateur Adventurer'), (81, 'Novice Adventurer'), (161, 'Junior Adventurer'), (241, 'Adventurer'), (321, 'Master'), (361, 'Wizard'), (400, "Master Adventurer, but somehow you don't feel done")]
scoring(400, RANKS, VALUES, {low(r): int(T[r]['VALUE']) for r in ROOMS if T[r].get('VALUE', '0') != '0'})

for v, ws in globals().get('MORE', {}).items():
    if v not in VERBS: VERBS[v] = []
    VERBS[v] += [x for x in ws if x not in known and x not in VERBS[v]]
for r_ in rules:
    v = r_['clique']['verb'].removeprefix('@each ')
    if not v.startswith('@') and v not in VERBS: print('unknown verb:', v); VERBS[v] = []
absent(); save('talk')
words['prepositions']['recipient'] += [x for x in ('under',) if x not in words['prepositions']['recipient']]
words['prepositions']['instrument'] += [x for x in ('through',) if x not in words['prepositions']['instrument']]
words['address_marks'] = [',']; words['address_verbs'] = {'tell': ['to', '"']}
words['directions'].update(cross=[]) if 'cross' not in words['directions'] else None
w('shared/vocabulary.yaml', words)

w(f'{E}/rooms/rooms.yaml', rooms); w(f'{E}/macros/exits.yaml', ways); w(f'{E}/things/things.yaml', objs)
w(f'{E}/scenery/eye.yaml', marker('eye', at=CEILING))
START = T['INSIDE-BARROW']
rooms[0]['components'].update(seen=True, visited=True)
w(f'{E}/rooms/rooms.yaml', rooms)
w('episodes/episode-02.yaml', {'id': E, 'name': 'ZORK II: The Wizard of Frobozz', 'order': 2, 'requires': ['episode-01'], 'start_anchor': 'inside_barrow',
    'description': f"{START['DESC']}\n{START['LDESC']}\n{T['SWORD']['FDESC']}\n{T['LAMP']['FDESC']}",
    'goal': {'conditions': [on('won')], 'output': '(The ultimate adventure concludes in "Zork III: The Dungeon Master".)'}, 'carry_over': {}})
print(len(rooms), 'rooms', len(ways), 'exits', len(objs), 'things', len(rules), 'rules')

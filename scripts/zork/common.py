"""What the generators of Zork II and III share: tools and general rules.

Read with ``exec`` by each ``build.py``, which first sets S (its folder), W
(the world), E (the episode), T (what the source declares) and the lists the
functions name.  Zork I came first and keeps its own copy in z1/build.py.
"""
import yaml


class L(str): pass
yaml.SafeDumper.add_representer(L, lambda d, v: d.represent_scalar('tag:yaml.org,2002:str', v, style='|'))
def w(p, data):
    def lit(v):
        if isinstance(v, str): return L(v) if '\n' in v else str(v)
        if isinstance(v, dict): return {k: lit(x) for k, x in v.items()}
        return [lit(x) for x in v] if isinstance(v, list) else v
    f = W/p; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(yaml.safe_dump(lit(data), sort_keys=False, allow_unicode=True, width=100), encoding='utf-8')
# The original kept six letters of each word; here they are whole.
WHOLE = {'northe': 'northern', 'southe': 'southern', 'placem': 'placemat', 'engrav': 'engravings', 'carvin': 'carving', 'render': 'rendering', 'stalag': 'stalagmite stalactite', 'offici': 'officials', 'candy': 'candy candies'}
low = lambda n: n.lower().replace('-', '_')
zil = lambda i: i.upper().replace('_', '-')

# ---- conditions and operators
has = lambda e, k, v: {'type': 'entity_has_component', 'entity': e, 'component': k, 'value': v}
isin = lambda e, r: {'type': 'entity_in_room', 'entity': e, 'room': r}
notin = lambda e, r: {'type': 'entity_not_in_room', 'entity': e, 'room': r}
on = lambda f: {'type': 'flag_is_set', 'flag': f}
off = lambda f: {'type': 'flag_is_not_set', 'flag': f}
gone = lambda e: {'type': 'entity_dead', 'entity': e}
empty = lambda r: {'type': 'container_empty', 'room': r}
FL = lambda f, op, v: {'type': 'flag_compare', 'flag': f, 'op': op, 'value': v}
eq = lambda f, v: FL(f, 'eq', v)
upto = lambda f, v: FL(f, 'lte', v)
between = lambda f, a, b: [FL(f, 'gte', a), FL(f, 'lte', b)]
any_of = lambda *c: {'or': list(c)}
both = lambda *c: {'and': list(c)}
at = lambda *rooms: any_of(*(isin('player', r) for r in rooms))
near = lambda t: any_of(isin(t, 'player'), isin(t, '@anchor'))
held = lambda t: isin(t, 'player')
lit = lambda t, b=True: has(t, 'light', b)
DARK = {'type': 'is_dark', 'room': '@anchor'}
setf = lambda f, v=True: {'type': 'FLAG', 'flag': f, 'value': v}
add = lambda f, n: {'type': 'FLAG', 'flag': f, 'add': n}
roll = lambda f, n=100: {'type': 'FLAG', 'flag': f, 'roll': n}
chg = lambda e, k, a, b: {'type': 'TRANSFORM', 'entity': e, 'component': k, 'old_value': a, 'new_value': b}
mv = lambda e, to: {'type': 'TRANSFER', 'entity': e, 'to_container': to}
tp = lambda who, to: {'type': 'TELEPORT', 'entity': who, 'to_anchor': to}
swap = lambda a, b: {'type': 'TRANSFER', 'entity': '@all', 'from_container': a, 'to_container': b}
die = setf('dying')
AGAIN = setf('look_again')
OWN = {'instrument': '*', 'instrument_any': True}

# ---- rules
HEAVY = 'Your load is too heavy.'
rules = []
def rule(verb, out, target=None, when=(), ops=(), p=0, context=None, free=False, refusal=None, who='player', **c):
    turn = verb == '@tick'
    q = {**({} if turn else {'subject': who}), 'verb': verb, **({'target': target} if target else {}), **({'context': context} if context else {}), **c}
    n = f"{verb.strip('@').replace(' ', '_')}_{len(rules)+1}"
    last = out.rstrip('?').split(' ')[-1]
    asks = {'asks': last if last in ('with', 'in', 'to', 'on', 'at') else ''} if out.startswith('What do you want to ') else {}
    refusal = refusal or (HEAVY if verb == 'take' and any(o.get('to_container') == 'player' for o in ops) else None)
    rules.append({'hyper_edge_id': n, 'name': n, 'priority': round(p*1000) if turn else p, 'clique': q, **({'when': list(when)} if when else {}), **({'operators': list(ops)} if ops else {}), 'output': out, **asks,
        **({} if free is False else {'time_passes': False if free is True else free}), **({'refusal': refusal} if refusal else {})})
def tick(out, when=(), ops=(), p=0): rule('@tick', out, when=when, ops=ops, p=p)
def save(name):
    w(f'{E}/actions/{name}.yaml', rules[save.n:]); save.n = len(rules)
save.n = 0
def pick(verb, texts, *a, when=(), **k):
    """One of *texts*, by the number rolled at the end of the last turn."""
    n = len(texts)
    for i, t in enumerate(texts):
        rule(verb, t, *a, when=[*when, *([FL('quip', 'gt', i*60//n)] if i else []), *([upto('quip', (i+1)*60//n)] if i < n-1 else [])], **k)
class Clock:
    """Rules of the turn that run in the order they are written, from *p* down.

    None of them for who has just died."""
    def __init__(self, p): self.p = p
    def __call__(self, out, when=(), ops=()):
        tick(out, [off('dying'), *when], ops, self.p); self.p = round(self.p-.001, 3)
def room(at_, text, when=(), p=0):
    """What is read of a place whose description depends on something."""
    rule('@room', text, 'eye', list(when), p=p, location=at_)

DUMMY = ['Look around.', 'Too late for that.', 'Have your eyes checked.']
YUKS = ['A valiant attempt.', "You can't be serious.", 'An interesting idea...', 'What a concept!']
WHEE = ['Very good. Now you can go to the second grade.', 'Are you enjoying yourself?', 'Wheeeeeeeeee!!!!!', 'Do you expect me to applaud?']
HUM = [" doesn't seem to work.", " isn't notably helpful.", ' has no effect.']

# ---- places and things
ways = []
def way(from_, name, to, text='', shown=None, key=''):
    """A way out.  Being turned back takes a turn: it leads to where one is."""
    ways.append({'macro_edge_id': f'{from_}_{name}{key}', 'from_anchor': from_, 'to_anchor': to, 'direction': 'unidirectional', 'passage_name': name,
        **({'revealed_by': shown} if shown else {}), **({'crossing_text': text} if text else {})})
def places(names, desc, scenery, pseudo, doors):
    """Rooms and ways of *names*, as the source declares them."""
    rooms = []
    for r in names:
        t = T[r]; dark = 'ONBIT' not in t['FLAGS']
        rooms.append({'entity_id': low(r), 'type': 'room', 'name': t['DESC'], 'spatial_anchor': None, 'components': {
            'description': desc.get(r, t.get('LDESC', '')).strip(), 'seen': False, 'visited': False, 'dim': dark, **({'dark': True} if dark else {}),
            **{f'has_{low(g)}': True for g in t.get('GLOBAL', []) if g in scenery}, **{f'has_{pseudo[g]}': True for g in t.get('PSEUDO', []) if g in pseudo}}})
        for d, x in t['exits'].items():
            if 'by' in x or 'to' in x and x['to'] not in names and 'else' not in x: continue
            here, d = low(r), d.lower()
            if x.get('to') not in names: way(here, d, here, x['else']); continue
            flag = doors.get(x['open']) if 'open' in x else low(x['if']) if 'if' in x else None
            way(here, d, low(x['to']), shown=flag)
            if flag: way(here, d, here, x.get('else') or (f"The {T[x['open']]['DESC']} is closed." if 'open' in x else "You can't go that way."), key='_shut')
    return rooms
def obj(n, eid=None, at=..., **more):
    """The thing *n* of the source, as an entity."""
    t = T[n]; f = t.get('FLAGS', []); a = (low(t['IN']) if 'IN' in t else None) if at is ... else at
    c = {'aliases': [' '.join(WHOLE.get(n_.lower(), n_.lower()) for n_ in [*t.get('ADJECTIVE', []), *t.get('SYNONYM', [])])], 'takeable': 'TAKEBIT' in f, 'here': t.get('LDESC') or f"There is a {t['DESC']} here."}
    if 'TAKEBIT' not in f: c['portable'] = False
    if 'NDESCBIT' in f or n in SCENERY: c['hidden'] = True
    if 'FDESC' in t: c['first'] = t['FDESC']
    c['fresh'] = 'FDESC' in t
    if 'SIZE' in t or 'TAKEBIT' in f: c['weight'] = int(t.get('SIZE', 5))
    if 'CAPACITY' in t: c['max_weight'] = int(t['CAPACITY'])
    if 'TEXT' in t: c['text'] = t['TEXT']
    c['readable'] = 'READBIT' in f; c['wanted'] = 'TAKEBIT' in f or 'TRYTAKEBIT' in f
    if 'CONTBIT' in f: c['reach_inside'] = 'OPENBIT' in f; c['opens'] = 'SURFACEBIT' not in f and 'ACTORBIT' not in f
    c.update(more)
    return {'entity_id': eid or low(n), 'type': 'thing', 'name': t['DESC'], 'components': c, 'spatial_anchor': a}
def marker(i, name=None, at=None, aliases='', **more):
    """Something that is not in the source, or that is never listed."""
    return {'entity_id': i, 'type': 'marker', 'name': name or f'({i})', 'components': {'portable': False, 'weight': 0, 'hidden': True, 'takeable': False, 'fresh': False, 'here': '', **({'aliases': [aliases]} if aliases else {}), **more}, 'spatial_anchor': at}
def company():
    """What is everywhere: it goes along with whoever plays."""
    return [marker('self', at='adventurer', reach_inside=True), *(marker(i, n, 'self', a) for i, n, a in (
        ('me', 'you', 'me myself self cretin'), ('hands', 'pair of hands', 'bare pair hands hand'), ('lungs', 'blast of air', 'lungs air mouth breath'),
        ('ground', 'ground', 'ground dirt floor'), ('grue', 'lurking grue', 'lurking sinister hungry silent grue'), ('sailor', 'sailor', 'sailor footpad aviator'),
        ('blessings', 'blessings', 'blessings graces'), ('zorkmid', 'zorkmid', 'zorkmid'), ('teeth', 'set of teeth', 'overboard teeth')))]

THINGS = '\n{contents:@fresh}\n{contents:@scene|newest}\n{contents:@vessel}'; NAME = '{name}{contents:@aboard}'
FULL = NAME+'\n{description}{contents:@room}'+THINGS
PITCH = 'It is pitch black.'; BLACK = PITCH+' You are likely to be eaten by a grue.'
CAME = both(notin('eye', '@anchor'), off('dying')); EYE = mv('eye', '@anchor')
IN_IT = '\nThe {name} contains:\n{inside:@listed|newest}'
ON_IT = 'Sitting on the {name} is:\n{inside:@listed|newest}'
def arriving(p):
    """What is told on coming to a place, by one's own feet or not."""
    tick('You have moved into a dark place.', [CAME, DARK], p=p+.9)
    tick(PITCH, [CAME, DARK, on('sprayed')], [EYE], round(p+.05, 2)); tick(BLACK, [CAME, DARK], [EYE], p)
    tick(FULL, [CAME, has('@anchor', 'seen', False)], [EYE, chg('@anchor', 'seen', False, True)], p-.2)
    tick(NAME, [CAME, eq('wordy', 'superbrief')], [EYE], p-.1)
    tick(FULL, [CAME, eq('wordy', 'verbose')], [EYE], p-.3)
    tick(NAME+'{contents:@flash}'+THINGS, [CAME], [EYE], p-.4)
def looking(surfaces):
    """Looking around, arriving, and what is told of each thing."""
    rule('look', BLACK, '@none', [DARK], p=9); rule('look', PITCH, '@none', [DARK, on('sprayed')], p=10); rule('look', FULL, '@none')
    rule('look', FULL, '@none', [has('@anchor', 'seen', False)], [chg('@anchor', 'seen', False, True)], p=1)
    rule('look', '', '*', ops=[AGAIN])
    for p in (52, -10, -25): arriving(p)
    tick(FULL, [on('look_again'), has('@anchor', 'seen', False)], [setf('look_again', False), chg('@anchor', 'seen', False, True)], 41)
    tick(FULL, [on('look_again')], [setf('look_again', False)], 40)
    new = {'type': 'container_has_none', 'room': '@target', 'component': 'fresh', 'value': False}
    for verb, text, cond in (('@fresh', '{first}', [has('@target', 'fresh', True)]), ('@scene', '{here}', [])):
        rule(verb, text, '*', cond); rule(verb, text+'\n{inside:@fresh}'+IN_IT, '*', [*cond, has('@target', 'reach_inside', True)], p=1)
        rule(verb, text+'\n{inside:@fresh}', '*', [*cond, has('@target', 'reach_inside', True), new], p=2)
    rule('@scene', 'There is a {name} here (providing light).', '*', [lit('@target')], p=3)
    rule('@scene', '', '*', [has('@target', 'hidden', True)], p=9); rule('@scene', '', '*', [has('@target', 'fresh', True)], p=8)
    for s_ in surfaces:
        plain = by[s_]['components'].get('hidden')
        for v in ('@scene', 'examine'):
            top = '' if plain or v == 'examine' else '{here}\n'
            rule(v, top+'{inside:@fresh}\n'+ON_IT, s_, p=13); rule(v, top+'{inside:@fresh}', s_, [new], p=16)
        bare = 'The {name} is empty.' if E == 'episode-02' else 'There is nothing on the {name}.'
        for v in ('examine', 'look in', 'look on'): rule(v, bare, s_, [empty(s_)], p=17)
        if plain: rule('@scene', '', s_, [empty(s_)], p=17)
        for v in ('look in', 'look on'): rule(v, '{inside:@fresh}\n'+ON_IT, s_, p=13); rule(v, '{inside:@fresh}', s_, [new], p=16)
    rule('@listed', '', '*', [any_of(has('@target', 'fresh', True), has('@target', 'hidden', True))], p=9)
    for verb, sub in (('@listed', '@held2'), ('@held', '@held2')):
        rule(verb, '  A {name}\n  The {name} contains:\n{inside:'+sub+'|newest}', '*', [has('@target', 'reach_inside', True)], p=1)
        rule(verb, '  A {name}', '*', [empty('@target')], p=2); rule(verb, '  A {name} (providing light)', '*', [lit('@target')], p=3); rule(verb, '  A {name}', '*')
        for s_ in surfaces: rule(verb, '  A {name}\n  Sitting on the {name} is:\n{inside:'+sub+'|newest}', s_, [any_of(*(isin(o, s_) for o in LOOSE))], p=5)
    rule('@held2', '    A {name}', '*'); rule('@a', 'a {name}', '*')
    for v in ('@held', '@listed', '@held2'): rule(v, '', 'self', p=99)
    rule('inventory', 'You are carrying:\n{carried:@held|newest}', '@none')
    rule('inventory', 'You are empty-handed.', '@none', [{'type': 'container_has_none', 'room': 'player', 'component': 'takeable', 'value': True}], p=1)
    for v in ('@vessel', '@aboard', '@room', '@flash'): rule(v, '', '*', p=-9)

def scenery(names):
    """What several places share follows the eye."""
    for n in names: tick('', [has('@anchor', f'has_{n}', True), notin(n, '@anchor')], [mv(n, '@anchor')], 90)

def handling():
    """Taking, dropping, putting, opening, closing, reading, examining."""
    ready = has('@target', 'takeable', True); new = has('@target', 'fresh', True); used = chg('*', 'fresh', True, False)
    rule('take', 'You already have that!', '*', [held('@target')], p=9)
    rule('take', 'Taken.', '*', [ready, new], [mv('*', 'player'), used], p=1); rule('take', 'Taken.', '*', [ready], [mv('*', 'player')])
    pick('take', YUKS, '*', p=-1)
    rule('take', "The {name} isn't in the {said_context}.", '*', [notin('@target', '@context'), notin('@target', 'player')], p=45, context='*')
    rule('drop', 'Dropped.', '*', [held('@target')], [mv('*', '@anchor')]); rule('drop', "You don't have the {name}.", '*', p=-1, free=True)
    rule('put', 'Done.', '*', [has('@context', 'reach_inside', True)], [mv('*', '@context')], context='*', refusal="There's no room.")
    rule('put', "You can't do that.", '*', context='*', p=-2); rule('put', "The {said_context} isn't open.", '*', [has('@context', 'opens', True)], context='*', p=-1)
    rule('put', "You don't have the {name}.", '*', [notin('@target', 'player'), has('@context', 'reach_inside', True)], context='*', p=3, free=True)
    rule('put', 'How can you do that?', '*', [isin('@context', '@target')], context='*', p=4)
    opens = has('@target', 'opens', True); open_ = has('@target', 'reach_inside', True); op = chg('*', 'reach_inside', False, True)
    rule('open', 'It is already open.', '*', [opens, open_], p=3)
    for extra, more, p in (([], [], 1), ([new], [used], 5)):
        rule('open', 'Opening the {name} reveals {inside:@a}.', '*', [opens, *extra], [op, *more], p=p); rule('open', 'Opened.', '*', [opens, empty('@target'), *extra], [op, *more], p=p+1)
    rule('open', 'You must tell me how to do that to a {name}.', '*', p=-1); rule('close', 'You must tell me how to do that to a {name}.', '*', p=-1)
    rule('close', 'Closed.', '*', [opens, open_], [chg('*', 'reach_inside', True, False)], p=1); rule('close', 'It is already closed.', '*', [opens])
    rule('read', '{text}', '*', [has('@target', 'readable', True)]); rule('read', 'How does one read a {name}?', '*', p=-1)
    rule('examine', "There's nothing special about the {name}.", '*', p=-1); rule('examine', '{text}', '*', [has('@target', 'readable', True)])
    rule('examine', 'The {name} is closed.', '*', [opens, has('@target', 'reach_inside', False)], p=1); rule('examine', 'The {name} is empty.', '*', [open_, empty('@target')], p=4)
    rule('examine', '{inside:@fresh}'+IN_IT, '*', [open_], p=1)
    known = {'type': 'container_has_none', 'room': '@target', 'component': 'fresh', 'value': True}
    rule('examine', IN_IT.strip(), '*', [open_, known], p=2)
    rule('look in', "You can't look inside a {name}.", '*'); rule('look in', 'The {name} is closed.', '*', [has('@target', 'reach_inside', False)], p=1)
    rule('look in', '{inside:@fresh}'+IN_IT, '*', [open_], p=1); rule('look in', IN_IT.strip(), '*', [open_, known], p=2); rule('look in', 'The {name} is empty.', '*', [open_, empty('@target')], p=4)
    unseen = {'type': 'container_has_none', 'room': '@target', 'component': 'fresh', 'value': False}
    for v in ('examine', 'look in'):
        rule(v, '{inside:@fresh}', '*', [open_, unseen], p=3)
        for a in ACTORS:
            if 'CONTBIT' in T[zil(a)].get('FLAGS', []): rule(v, 'There is nothing special to be seen.', a, p=8)
    rule('look under', 'There is nothing but dust there.', '*')
    # Everything, one by one.
    tops = [isin('@target', s_) for s_ in SURFACES]
    rule('@each take', '', '*', [has('@target', 'wanted', True), isin('@target', '@context')], context='*')
    rule('@each take', '', '*', [has('@target', 'wanted', True), any_of(isin('@target', '@anchor'), *tops)], context='@none')
    for v in ('drop', 'put', 'give'): rule('@each '+v, '', '*', [held('@target'), has('@target', 'takeable', True)])
    rule('take', "There's nothing here you can take.", '@all'); rule('drop', "You don't have that!", '@all')
    rule('throw', '(at the you)\nYou can\'t use multiple direct objects with "throw".', '@all')

def absent():
    """What is not here, and what cannot be seen."""
    rule('@any', "You can't see any {said_target} here!", '@absent', p=-9)
    for v in VERBS:
        if v in ('go', 'look'): continue
        rule(v, "It's too dark to see!", '@absent', [DARK], p=30, free=True)
        rule(v, "You can't see any {said_context} here!", '*', p=130, context='@absent'); rule(v, "You can't see any {said_instrument} here!", '*', p=130, instrument='@absent')
    for v in ('give', 'drop', 'put', 'throw', 'wave', 'turn off'):
        if v in VERBS: rule(v, "You don't have that!", '@absent', p=9, free=True)
    for v in ('attack', 'break', 'cut', 'dig'):
        if v in VERBS: rule(v, "You don't have that!", '*', p=210, instrument='@absent', free=True)
    rule('throw', "(at the you)\nYou don't have that!", '@absent', p=10, free=True, context='@none')
    rule('go', "You can't go that way.", '@absent'); rule('go', 'Use compass directions for movement.', '@none', p=-9)

def lamp(name, stages, last):
    """The lantern, its battery and what happens without light."""
    rule('turn on', 'It is already on.', 'lamp', [lit('lamp')], p=1)
    rule('turn on', f'The {name} is now on.', 'lamp', [lit('lamp', False)], [chg('lamp', 'light', False, True)])
    rule('turn on', f'The {name} is now on.', 'lamp', [lit('lamp', False), DARK], [chg('lamp', 'light', False, True), AGAIN], p=2)
    rule('turn on', "You can't turn that on.", '*', p=-3); rule('turn off', "You can't turn that off.", '*', p=-1)
    rule('turn off', f'The {name} is now off.', 'lamp', [lit('lamp')], [chg('lamp', 'light', True, False), setf('light_out')], p=1); rule('turn off', 'It is already off.', 'lamp')
    rule('examine', 'The lamp is on.', 'lamp', [lit('lamp')], p=9); rule('examine', 'The lamp is turned off.', 'lamp', p=8)
    tick('It is now pitch black.', [on('light_out'), DARK], [setf('light_out', False)], 41); tick('', [on('light_out')], [setf('light_out', False)], 40)
    tick('', [lit('lamp')], [add('oil', 1)], -1)
    for at_, text in stages: tick(text, [lit('lamp'), eq('oil', at_), near('lamp')], p=-2)
    tick('', [lit('lamp'), eq('oil', last)], [chg('lamp', 'light', True, False), setf('light_out')], -3)
    spent = FL('oil', 'gte', last)
    rule('turn on', "A burned-out lamp won't light.", 'lamp', [spent], p=9); rule('turn off', 'The lamp has already burned out.', 'lamp', [spent], p=9); rule('examine', 'The lamp has burned out.', 'lamp', [spent], p=12)
    # Walking in the dark.
    rule('go', '', '@absent', [DARK], [setf('groping')], p=5)
    tick('', [DARK], [roll('grue')], 75)
    for text, when, p in (('Oh, no! You have walked into the slavering fangs of a lurking grue!', [on('groping')], 74), ('Oh, no! A lurking grue slithered into the room and devoured you!', [CAME, DARK, on('was_dark')], 72)):
        tick(text, [*when, upto('grue', 80), off('sprayed')], [setf('groping', False), die], p)
    tick('There are odd noises in the darkness, and there is no exit in that direction.', [on('groping'), upto('grue', 80)], [setf('groping', False)], 73.5)
    tick('There are sinister gurgling noises in the darkness all around you!', [CAME, DARK, on('was_dark'), on('sprayed'), upto('grue', 80)], p=71.5)
    tick("You can't go that way.", [on('groping')], [setf('groping', False)], 73)
    tick('', [on('was_dark')], [setf('was_dark', False)], -30); tick('', [DARK], [setf('was_dark')], -31)

def scoring(total, ranks, worth, visits):
    """Points for what is taken and where one has been."""
    tick('', ops=[add('moves', 1), roll('quip', 60)], p=-90)
    for t, n in worth.items(): tick('', [held(t), off(f'took_{t}')], [setf(f'took_{t}'), add('score', n)], 80)
    for r, n in visits.items(): tick('', [isin('player', r), off(f'been_{r}')], [setf(f'been_{r}'), add('score', n)], 80)
    for least, rank in ranks:
        for one, moves in (([FL('moves', 'ne', 1)], 'moves'), ([eq('moves', 1)], 'move')):
            rule('score', f'Your score would be {{flag:score}} (total of {total} points), in {{flag:moves}} {moves}.\nThis score gives you the rank of {rank}.', '@none', [FL('score', 'gte', least), *one], p=least, free=True)

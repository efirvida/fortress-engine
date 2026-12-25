# ---- the button and the beam, the hallway and the box of mirrors
LINE = ['mreye', 'mra', 'mrb', 'mrc', 'mrg', 'mrd', 'front_door']
NORTHS = dict(zip(LINE, LINE[1:])); SOUTHS = dict(zip(LINE[1:], LINE))
EASTS = {r_: r_+'e' for r_ in LINE[1:6]}; WESTS = {r_: r_+'w' for r_ in LINE[1:6]}; NARROWS = [*EASTS.values(), *WESTS.values()]
POINTS = ['north', 'northeast', 'east', 'southeast', 'south', 'southwest', 'west', 'northwest']  # 0 to 7
ANGLE = {'north': 0, 'ne': 1, 'east': 2, 'se': 3, 'south': 4, 'sw': 5, 'west': 6, 'nw': 7}
box_at = lambda r: eq('mloc', r); facing = lambda *n: eq('mdir', n[0]) if len(n) == 1 else any_of(*(eq('mdir', x) for x in n)); along = facing(0, 4); across = [FL('mdir', 'ne', 0), FL('mdir', 'ne', 4)]
westward = FL('mdir', 'gt', 4); eastward = between('mdir', 1, 3)  # the first mirror looks north, or south
m1, m2 = on('mirror_1'), on('mirror_2'); no1, no2 = off('mirror_1'), off('mirror_2'); ajar = on('mirror_open'); pine = on('pine_open'); seen_g = on('guardians_seen')
START[:] = [x_ for x_ in START if x_.get('flag') != 'cell']

# What the hallway looks like, by where the box is and how it stands.
LONG_ = t('This is a part of the long hallway.'); STATUES = t(', identical stone statues face'); GOES_ON = 'The corridor continues '
ON_PANEL = {True: 'The mirror is mounted on a panel which has been opened outward.', False: 'The panel has been opened outward.'}
def look_to(here, before, tells=''):
    """The descriptions of *here*: (text, conditions), the box being to the north, to the south or away."""
    north, south = NORTHS.get(here) if here != 'front_door' else None, SOUTHS.get(here) if here not in ('mra', 'mreye') else None
    ends = lambda n, s: {(False, False): '\n'+GOES_ON+'north and south.', (False, True): '\n'+GOES_ON+'north.', (True, False): '\n'+GOES_ON+'south.', (True, True): ''}[n, s]
    n0, s0 = 'n' in tells, 's' in tells
    yield before+ends(n0, s0), [FL('mloc', 'ne', x) for x in (north, south) if x]
    for side, where, first in (('nor', north, [westward]), ('sou', south, eastward)):
        if not where: continue
        tail = ends(n0 or side == 'nor', s0 or side == 'sou')
        yield before+f'\nThe {side}th side of the room is divided by a wooden wall into small hallways to the {side}theast and {side}thwest.'+tail, [box_at(where), along]
        second = eastward if side == 'nor' else [westward]
        for turned_, whole, broken, leaf in ((first, m1, no1, True), (second, m2, no2, False)):
            for good, c_ in ((True, whole), (False, broken)):
                fills = before+f"\nA large {'mirror' if good else 'panel'} fills the {side}th side of the hallway."
                yield fills+tail, [box_at(where), *turned_, c_, *([off('mirror_open')] if leaf else [])]
                if leaf: yield fills+'\n'+ON_PANEL[good]+tail, [box_at(where), *turned_, c_, ajar]
BEAM_ROOM = t('You are in the middle of a long north-south')
HALLWAYS = {'mra': [(LONG_+'\nThe hallway continues to the south.', [], 's')], 'mrb': [(LONG_, [], '')], 'mrc': [(LONG_+'\nSomewhat to the north'+STATUES, [], 'n')], 'mrd': [(LONG_+'\nSomewhat to the south'+STATUES, [], 's')],
    'mrg': [(LONG_+'\n'+t('On either side of you are identical'), [], '')], 'mreye': [(BEAM_ROOM, [off('beam_by')], ''), (BEAM_ROOM+'\nThe beam is blocked by a {flag:beam_by} lying on the floor.', [on('beam_by')], '')]}
for r_, forms_ in HALLWAYS.items():
    for before_, c_, tells_ in forms_:
        for i_, (text_, when_) in enumerate(look_to(r_, before_, tells_)): room(r_, text_, [*c_, *when_], i_)
ENTRY = t('You are in a north-south hallway which ends'); GRILLE = '\n'+t('The wooden door has a barred panel')
for i_, (text_, when_) in enumerate(look_to('front_door', ENTRY, 'n')):
    for w_, c_ in (('closed', off('dungeon_open')), ('open', on('dungeon_open'))): room('front_door', text_+GRILLE+f' {w_}.', [*when_, c_], i_)
def first_side(r):
    """How the box stands when its first mirror gives on the narrow room *r*."""
    return 4 if r.endswith('e') else 0
for r_ in NARROWS:
    base_ = r_[:-1]; told_ = 4 if r_ in ('mrae', 'mrbe', 'mrce', 'mrge') else 0  # as it was written, one of them is told the other way round
    last_ = {'mra': 'To the north is a large hallway.', 'mrb': 'To the north and south are large hallways.', 'mrc': 'Somewhat to the north'+STATUES, 'mrd': 'Somewhat to the south'+STATUES, 'mrg': t('To the east and west are the Guardians')}[base_]
    side_ = 'west' if told_ else 'east'
    for angle_, one_ in ((told_, True), (4-told_, False)):
        for good_ in (True, False):
            head_ = f'You are in a narrow room, whose {side_} wall is a large '+('mirror.' if good_ else 'wooden panel which once contained a mirror.'); is_ = [facing(angle_), ((m1 if good_ else no1) if one_ else (m2 if good_ else no2))]
            room(r_, head_+'\nThe opposite wall is solid rock.\n'+last_, [*is_, *([off('mirror_open')] if one_ else [])])
            if one_: room(r_, head_+'\n'+ON_PANEL[good_]+'\nThe opposite wall is solid rock.\n'+last_, [*is_, ajar])
WATCHED = ('mrg', 'mrc', 'mrd', 'mrde', 'mrdw', 'mrce', 'mrcw')
tick('', [at(*WATCHED), off('guardians_seen')], [setf('guardians_seen')], 30)
PULP = t('The Guardians awake, and in perfect unison, pulverize')
tick(PULP, [at('mrg', 'mrge', 'mrgw'), notin('eye', '@anchor'), off('unseen'), off('dying')], [die], 91)

# From one part of it to the next.
MIRRORED = 'There is a large mirror blocking your way.'; SHATTERED = 'There is a large broken mirror blocking your way.'
for r_, exits_ in ((r_, T[zil(r_)]['exits']) for r_ in LINE):
    for d_, x_ in exits_.items():
        if x_.get('by') != 'MRGO': continue
        d_ = d_.lower(); to_ = (NORTHS if d_ in ('north', 'nw', 'ne') else SOUTHS)[r_]
        ahead_ = box_at(to_); flip_ = d_ == 'south'
        broken_ = [(SHATTERED, [ahead_, facing(2 if flip_ else 6), no1], r_), (SHATTERED, [ahead_, facing(6 if flip_ else 2), no2], r_), (MIRRORED, [ahead_], r_)]
        if d_ in ('north', 'south'):
            inside_ = [ahead_, ajar, *([westward] if d_ == 'north' else eastward)]
            gate(r_, d_, ('There is a wooden wall blocking your way.', [ahead_, along], r_), ('', inside_, 'in_mirror'), *broken_, ('', [], to_))
        else: gate(r_, d_, ('', [ahead_, along], (EASTS if d_ in ('ne', 'se') else WESTS)[to_]) if to_ in EASTS else ('', [ahead_, along], to_), *broken_, ('', [], to_))
for r_ in NARROWS:
    for d_, x_ in T[zil(r_)]['exits'].items():
        if x_.get('by') != 'MIRIN': continue
        one_ = facing(first_side(r_)); d_ = d_.lower()
        gate(r_, d_, ('', [one_, ajar], 'in_mirror'), ('A mirror blocks your way.', [one_, off('mirror_opened'), m1], r_), ('The panel is closed.', [one_], r_), ('The structure blocks your way.', [], r_))
# Out of the box.
for d_ in ('out', *ANGLE):
    cases_ = []
    for loc_ in LINE[1:6]:
        for n_ in range(8):
            if d_ != 'out' and (n_+6) % 8 != ANGLE[d_]: continue
            to_ = {0: WESTS, 4: EASTS}.get(n_, NORTHS if n_ < 4 else SOUTHS)[loc_]; cases_.append(('', [ajar, box_at(loc_), facing(n_)], to_))
    cases_.append(("There's a wall there.", [ajar], 'in_mirror'))
    for loc_ in LINE[1:6]:
        for n_ in (0, 4):
            if d_ == 'out' or (n_+4) % 8 == ANGLE[d_]: cases_.append(('As you leave, the door swings shut.', [pine, box_at(loc_), facing(n_)], (NORTHS if n_ else SOUTHS)[loc_]))
    cases_ += [('You would hit one of the panels.', [pine], 'in_mirror'), ('You are inside a closed box!', [], 'in_mirror')]
    gate('in_mirror', d_, *cases_)
tick('', [on('pine_open'), isin('eye', 'in_mirror'), notin('player', 'in_mirror'), off('dying')], [setf('pine_open', False)], 60)

# The mirrors and the panels behind them, from outside.
def shows(which):
    """Whether the mirror *which* is what one has in front: (place, conditions)."""
    for r in NARROWS: yield r, [facing(first_side(r) if which == 1 else 4-first_side(r))]
    for r in LINE:
        if r in NORTHS and NORTHS[r] != 'front_door' and r != 'front_door': yield r, [box_at(NORTHS[r]), *([westward] if which == 1 else eastward)]
        if r in SOUTHS and r != 'mra': yield r, [box_at(SOUTHS[r]), *(eastward if which == 1 else [westward])]
BREAKS = t('The mirror breaks, revealing'); FIRST_ = 'To break the panel you would have to break the mirror first.'
rule('@any', "You can't see any mirror here.", 'mirror', p=5); rule('@any', "You can't see any panel here.", 'panel', p=5)
for which_, whole_, gone_, flag_ in ((1, m1, no1, 'mirror_1'), (2, m2, no2, 'mirror_2')):
    for s_, (r_, c_) in enumerate(shows(which_)):
        s_ *= 10
        k_ = dict(location=r_)
        for x_ in ('mirror', 'panel'): rule('examine', "There's nothing special about the {name}.", x_, c_, p=60+s_, **k_)
        for v_ in ('open', 'move', 'pull'): rule(v_, "You don't see a way to open the mirror here.", 'mirror', c_, p=60+s_, **k_); rule(v_, "You don't see a way to open the panel here.", 'panel', c_, p=60+s_, **k_)
        rule('look in', 'You have destroyed the mirror, or have you forgotten?', 'mirror', c_, p=60+s_, **k_); rule('look in', 'A disheveled adventurer stares back at you.', 'mirror', [*c_, any_of(whole_, m2)], p=61+s_, **k_); rule('look in', 'Amazingly, you have no reflection!', 'mirror', [*c_, any_of(whole_, m2), on('unseen')], p=62+s_, **k_)
        for x_ in ('mirror', 'panel'): rule('break', 'What do you want to break the {said_target} with?', x_, c_, p=60+s_, free=True, **k_)
        for how_ in (dict(instrument='*'),):
            rule('break', 'The mirror has already been broken.', 'mirror', c_, p=60+s_, **k_, **how_); rule('break', BREAKS, 'mirror', [*c_, whole_], [setf(flag_, False)], p=61+s_, **k_, **how_)
            rule('break', 'The panel is not that easily destroyed.', 'panel', c_, p=60+s_, **k_, **how_); rule('break', FIRST_, 'panel', [*c_, whole_], p=61+s_, **k_, **how_)
        rule('push', "There's no mirror left.", 'mirror', c_, p=60+s_, **k_)
        rule('push', t('The mirror is mounted on a wooden panel') if which_ == 1 else 'The mirror is unyielding, but seems fragile.', 'mirror', [*c_, *([m1, m2] if which_ == 1 else [m2])], p=61+s_, **k_)
        rule('push', t('The wooden panel moves slightly') if which_ == 1 else 'The panel is unyielding.', 'panel', c_, p=60+s_, **k_)
rule('@any', "You can't see any wooden wall here.", 'wooden_wall', p=5)
for r_ in LINE:
    near_ = [box_at(x_) for x_ in (NORTHS.get(r_), SOUTHS.get(r_)) if x_ in EASTS]
    if near_: rule('push', "The structure won't budge.", 'wooden_wall', [along, any_of(*near_)], p=60, location=r_)

# The beam and the button.
tick('', [on('beam_by')], [setf('beam_by', False)], 86)
for i_ in LOOSE: tick('', [isin(i_, 'mreye')], [setf('beam_by', by[i_]['name'])], 85)
clear_ = off('beam_by'); LIES = 'The beam is now interrupted by a {name} lying on the floor.'
rule('drop', t('You conveniently drop the')+' {name} '+t('in position to block'), '*', [held('@target'), clear_], [mv('*', 'mreye')], p=5, location='mreye')
change('beam', opens=False); JUMPS = 'You jump over the beam and into the hallway.'
for v_ in ('jump', 'jump over'): rule(v_, JUMPS, 'beam', ops=[tp('player', 'mra')], p=20)
rule('follow', t('It simply crosses the northern'), 'beam', p=20); rule('take', 'No doubt you have a bottle of moonbeams as well.', 'beam', p=60)
RED_ = t('The red beam of light crosses'); rule('examine', RED_, 'beam', p=20); rule('examine', RED_+' The beam is broken by a {flag:beam_by} lying on the ground.', 'beam', [on('beam_by')], p=21)
rule('put', "You're not holding the {name}.", '*', p=170, context='beam'); rule('put', 'The {name} already breaks the beam.', '*', [isin('@target', 'mreye')], p=171, context='beam'); rule('put', LIES, '*', [held('@target')], [mv('*', 'mreye')], p=172, context='beam'); rule('put', 'The beam is broken briefly as it passes through.', 'hands', p=173, context='beam')
rule('break', "You're not holding the {said_instrument}.", 'beam', p=170, instrument='*'); rule('break', 'The beam is now interrupted by a {said_instrument} lying on the floor.', 'beam', [held('@instrument')], [mv('@instrument', 'mreye')], p=172, instrument='*'); rule('break', 'The beam is broken briefly as it passes through.', 'beam', p=173, instrument='hands')
rule('push', 'Click.', 'red_button', p=20); rule('push', 'Click. Snap!', 'red_button', [on('beam_by'), off('mirror_open')], [setf('mirror_in', 7), setf('mirror_open'), setf('mirror_opened'), setf('hall_new')], p=21)
tick('', [on('hall_new'), has('mra', 'seen', True)], [chg('mra', 'seen', True, False)], 80); tick('', [on('hall_new')], [setf('hall_new', False)], 79.9)
SHUTS = 'The mirror quietly swings shut.'; shut_ = [setf('mirror_open', False)]
alarm('mirror_in', (SHUTS, [isin('player', 'in_mirror')], shut_), *((SHUTS, [isin('player', r_), *c_], shut_) for r_, c_ in shows(1)), ('The button pops back to its original position.', [isin('player', 'mr_ante')], shut_), ('', [], shut_))
rule('@any', 'The torches are out of reach.', 'wall_torches', p=60)

# Inside the box.
INSIDE = t('You are inside a rectangular box of wood'); LONG_POLE = '\n\n'+t('The long pole at the center'); up_ = FL('pole', 'gt', 0); down_ = off('pole'); SHORT = [x for x in TEXTS if x.lstrip().startswith('You are inside a rectangular box')][0]
IN_HOLE = t('has been dropped into a hole'); LIFTED_ = t('has been lifted out'); ABOVE = t('is positioned above'); DROPPED = t('has been dropped into the stone channel')
CENTRE = [box_at('mrb'), facing(6)]
for text_, c_, p_ in ((LIFTED_, [*CENTRE, up_], 5), (IN_HOLE, [*CENTRE, down_], 5), (ABOVE, [along, up_], 5), (DROPPED, [along, down_], 5), (t('is resting on the'), [], 0)):
    for more_, w_, p2_ in (('', [], 0), ('\nThe pine panel has been opened outward.', [pine], 1)): room('in_mirror', INSIDE+' '+text_+LONG_POLE+' {flag:points}.'+more_, [*c_, *w_], p_+p2_)
START += [setf('points', 'west')]
SMASHED = t('The Guardians awake, and in perfect unison, utterly') ; CLOSES = 'The pine wall closes quietly.'
for ids_, by_, word_ in ((('red_panel', 'yellow_panel'), 1, 'clockwise'), (('black_panel', 'white_panel'), 7, 'counterclockwise')):
    for i_ in ids_:
        rule('push', "The structure shakes slightly but doesn't move.", i_, p=20); rule('push', 'The short pole prevents the structure from rotating.', i_, [along], p=21)
        for n_ in range(8):
            to_ = (n_+by_) % 8; TURNS = f'The structure rotates {word_}.\nThe arrow on the compass rose now indicates {POINTS[to_]}.'; ops_ = [setf('mdir', to_), setf('points', POINTS[to_])]
            rule('push', TURNS, i_, [up_, facing(n_)], ops_, p=30); rule('push', TURNS+'\n'+CLOSES, i_, [up_, facing(n_), pine], [*ops_, setf('pine_open', False)], p=31)
        rule('push', t('All at once, two immense'), i_, [up_, box_at('mrg')], [die], p=40); rule('push', SMASHED, i_, [up_, box_at('mrg'), seen_g], [die], p=41)
ROCKS = t('The structure rocks back and forth')
for i_ in ('mahogany_panel', 'pine_panel'): rule('push', ROCKS, i_, across, p=60); rule('close', "You can't do that to the panel.", i_, p=20)
rule('open', ROCKS, 'pine_panel', across, p=60)
for v_ in ('push', 'open'):
    rule(v_, 'The pine wall swings open.', 'pine_panel', [along], [setf('pine_open'), setf('pine_in', 5)], p=30)
    danger_ = any_of(both(box_at('mrd'), facing(0)), both(box_at('mrc'), facing(4)), box_at('mrg'))
    rule(v_, 'The pine wall swings open.\n'+t('The pine door opens into the field of view of the Guardians of')+'\n'+SMASHED, 'pine_panel', [along, danger_], [die], p=31); rule(v_, 'The pine wall swings open.\nThe pine door opens into the field of view of the Guardians.\n'+SMASHED, 'pine_panel', [along, danger_, seen_g], [die], p=32)
alarm('pine_in', (CLOSES, [pine], [setf('pine_open', False)]))
for n_, way_, next_ in ((0, 'north', NORTHS), (4, 'south', SOUTHS)):
    for loc_ in LINE[1:6]:
        to_ = next_[loc_]
        if to_ not in EASTS: rule('push', t('The structure has reached the end'), 'mahogany_panel', [facing(n_), box_at(loc_)], p=30); continue
        for how_, c_, p_ in (('slides', down_, 0), ('sways unsteadily', up_, 1)):
            MOVES_ = f'The structure {how_} {way_} and stops over another compass rose.'
            rule('push', MOVES_, 'mahogany_panel', [facing(n_), box_at(loc_), c_], [setf('mloc', to_)], p=30+p_)
            if to_ != 'mrg': continue
            lose_ = [] if how_ != 'slides' else [any_of(no1, no2, ajar, pine)]
            rule('push', MOVES_+'\n'+t('Suddenly, two identical stone'), 'mahogany_panel', [facing(n_), box_at(loc_), c_, *lose_], [setf('mloc', to_), die], p=35+p_); rule('push', MOVES_+'\n'+t('Suddenly the Guardians realize'), 'mahogany_panel', [facing(n_), box_at(loc_), c_, *lose_, seen_g], [setf('mloc', to_), die], p=37+p_)
for v_ in ('raise', 'move', 'pull'): rule(v_, 'The pole is now slightly above the floor.', 'short_pole', ops=[setf('pole', 2)], p=20); rule(v_, 'The pole cannot be raised further.', 'short_pole', [eq('pole', 2)], p=21)
for v_, k_ in (('lower', {}), ('push', {}), ('put', dict(context='channel'))):
    rule(v_, 'The pole now rests on the stone floor.', 'short_pole', [up_], [setf('pole', 1)], p=220, **k_); rule(v_, 'The pole is already resting on the floor.', 'short_pole', [eq('pole', 1)], p=221, **k_)
    rule(v_, 'The pole is lowered into the stone hole.', 'short_pole', [up_, *CENTRE], [setf('pole', 0)], p=222, **k_); rule(v_, 'The pole is lowered into the channel.', 'short_pole', [up_, along], [setf('pole', 0)], p=222, **k_); rule(v_, 'The pole cannot be lowered further.', 'short_pole', [down_], p=223, **k_)
rule('turn', t("You don't have enough leverage"), 't_bar', p=20); rule('turn', t("You don't have enough leverage"), 't_bar', p=20, context='*'); rule('turn', t("You don't have enough leverage"), 't_bar', p=20, instrument='*')
for v_ in ('turn', 'move', 'pull'): bold(v_, t('The compass rose is made of stone'), 'rose', p=20)
G_ = 'guardian'
rule('hello', 'The {name} bows his head to you in greeting.', G_, p=20)

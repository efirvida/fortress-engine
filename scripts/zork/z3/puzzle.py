# ---- the Royal Puzzle: a six by six grid of walls that slide
GRID = [0, -1, 0, 0, -1, 0, -1, 0, 1, 0, -2, 0, 0, 0, 0, 0, 1, 0, -3, 0, 0, -1, -1, 0, 0, 0, -1, 0, 0, 0, 1, 1, 0, 0, 0, 1]
FREE_, MARBLE, SAND = '  ', 'MM', 'SS'
FIXED = {n_ for n_, x_ in enumerate(GRID, 1) if x_ == 1}; CELLS = [n_ for n_ in range(1, 37) if n_ not in FIXED]
STEP = {'north': (-1, 0), 'south': (1, 0), 'east': (0, 1), 'west': (0, -1), 'ne': (-1, 1), 'nw': (-1, -1), 'se': (1, 1), 'sw': (1, -1)}
def beside(n, d):
    """The cell next to *n* that way, or None at the edge."""
    r, c = divmod(n-1, 6); r += STEP[d][0]; c += STEP[d][1]
    return r*6+c+1 if 0 <= r < 6 and 0 <= c < 6 else None
solid = lambda n: n is None or n in FIXED
free = lambda n: on(f'open_{n}'); filled = lambda n: off(f'open_{n}')
START += [setf(f'wall_{n_}', SAND if GRID[n_-1] < 0 else FREE_) for n_ in CELLS]+[setf('good_ladder', 11), setf('bad_ladder', 19)]+[setf(f'open_{n_}') for n_ in CELLS if not GRID[n_-1]]
for n_ in CELLS: rooms.append({'entity_id': f'cp_{n_}', 'type': 'room', 'name': 'Room in a Puzzle', 'spatial_anchor': None, 'components': {'description': '', 'seen': False, 'visited': False, 'dim': False, 'puzzle': True, 'has_cpdoor': n_ == 33}})
change('lore_book', 'cp_22'); change('cp_slot', 'cp_33', reach_inside=True, opens=False)
in_puzzle = has('@anchor', 'puzzle', True)
tick('', [in_puzzle, has('@anchor', 'seen', True)], [chg('@anchor', 'seen', True, False)], -60)  # each step is told in full

# In and out.
for r_ in ('cp_ante', 'mid_cp_ante'):
    blocked_ = [any_of(on('cp_block'), any_of(mid, later, old))]
    gate(r_, 'down', ('The hole is blocked by sandstone.', blocked_, r_), ('', [], 'cp_1'))
    HOLE = 'This is a small square room, in the middle of which is a round hole '
    room(r_, HOLE+t('through which you can discern')); room(r_, HOLE+'which is blocked by smooth sandstone.', blocked_, 1)
    rule('go through', '', 'cp_hole', ops=[tp('player', 'threshold_down')], p=20, location=r_)
NARROW_ = 'You are in a narrow room, lit from above. A flight of steps leads up to the north, and a {} leads to the east.'
for r_ in ('cp_out', 'mid_cp_out'): room(r_, NARROW_.format('metal door')); room(r_, NARROW_.format('passage'), [on('cp_flag')], 1)
ways[:] = [w_ for w_ in ways if not (w_['from_anchor'] == 'cp_out' and w_['passage_name'] == 'east')]
way('cp_out', 'east', 'cp_33', shown='cp_flag'); way('cp_out', 'east', 'cp_out', 'The steel door is closed.', key='_shut')
gate('cp_1', 'up', ('With the help of the ladder, you exit the puzzle.', [eq('good_ladder', 2)], 'cp_ante'), ('The exit is too far above your head.', [], 'cp_1'))
WALL_ = 'There is a wall there.'
for n_ in CELLS:
    here = f'cp_{n_}'
    if n_ != 1: way(here, 'up', here, 'There is no way up.')
    if n_ == 33: way(here, 'west', 'cp_out', shown='cp_flag'); way(here, 'west', here, 'The metal door bars the way.', key='_shut')
    for d_, (dr_, dc_) in STEP.items():
        to_ = beside(n_, d_)
        if n_ == 33 and d_ == 'west': continue
        if solid(to_): way(here, d_, here, WALL_)
        elif not (dr_ and dc_): way(here, d_, f'cp_{to_}', shown=f'open_{to_}'); way(here, d_, here, WALL_, key='_shut')
        else:
            sides_ = [s_ for s_ in (beside(n_, 'north' if dr_ < 0 else 'south'), beside(n_, 'east' if dc_ > 0 else 'west')) if not solid(s_)]
            gate(here, d_, *(('', [free(to_), free(s_)], f'cp_{to_}') for s_ in sides_), (WALL_, [], here))

# What one sees: the walls around, as a diagram.
room('cp_1', t('You are in a small square room bounded'), [off('cp_pushed')], 50)
for n_ in CELLS:
    here = f'cp_{n_}'; side = {d_: beside(n_, d_) for d_ in STEP}
    face = lambda d: MARBLE if solid(side[d]) else f'{{flag:wall_{side[d]}}}'
    more = {1: '\nIn the ceiling above you is a large circular opening.', 22: '\nThe center of the floor here is noticeably depressed.'}.get(n_, '')
    loose_ = [d_ for d_ in ('north', 'south', 'east', 'west') if not solid(side[d_])]
    for bits in range(1 << len(loose_)):
        shut = {d_: True for d_ in ('north', 'south', 'east', 'west')}; shut.update({d_: bool(bits >> i_ & 1) for i_, d_ in enumerate(loose_)})
        corner = lambda d, a, b: '??' if shut[a] and shut[b] else face(d)
        drawn = f"      +{corner('nw', 'north', 'west')} {face('north')} {corner('ne', 'north', 'east')}+\nWest  +{face('west')} .. {face('east')}+  East\n      +{corner('sw', 'south', 'west')} {face('south')} {corner('se', 'south', 'east')}+"
        now_ = [(filled if shut[d_] else free)(side[d_]) for d_ in loose_]
        for w_, c_ in ((('closed', [off('cp_flag')]), ('open', [on('cp_flag')])) if n_ == 33 else (('', []),)):
            room(here, drawn+more+(f'\nIn the center of the west wall is a steel door which is {w_}.\nOn one side of the door is a narrow slot.' if w_ else '')+'{flag:ladder_note}', [*now_, *c_], 10)
tick('', [in_puzzle], [setf('ladder_note', ' '), setf('ladder', False)], 70)
for n_ in CELLS:
    for d_, l_, w_ in (('east', 'good_ladder', 'east'), ('west', 'bad_ladder', 'west')):
        if beside(n_, d_) in CELLS: tick('', [isin('player', f'cp_{n_}'), eq(l_, beside(n_, d_))], [setf('ladder', l_), setf('ladder_note', f'\nThere is a ladder here, firmly attached to the {w_} wall.')], 69)

# Pushing.
SLIDES = 'The wall slides forward and you follow it'; SNAP = '\nYou hear a soft "snap" from behind the wall you were pushing.'
LEGEND = SLIDES+t('....\nThe architecture of this region')+'\n\n       .. = your position (middle of grid)\n       MM = marble wall\n       SS = sandstone wall\n       ?? = unknown (blocked by walls)\n'
for d_ in ('north', 'south', 'east', 'west'):
    wall_ = f'{d_}_wall'
    for v_ in ('push', 'slide'):
        rule(v_, "You can't budge it; at least from here.", wall_, p=20); rule(v_, 'You should specify which panel you want to push.', wall_, p=21, location='in_mirror')
        if v_ == 'slide': continue
        for n_ in CELLS:
            here = f'cp_{n_}'; a_ = beside(n_, d_); b_ = a_ and beside(a_, d_)
            if solid(a_): rule(v_, "The wall doesn't budge.", wall_, p=30, location=here); continue
            rule(v_, 'There is only a passage in that direction.', wall_, [free(a_)], p=40, location=here); rule(v_, 'The wall barely gives.', wall_, p=30, location=here)
            if solid(b_): continue
            slid = [setf(f'wall_{a_}', FREE_), setf(f'open_{a_}'), setf(f'wall_{b_}', SAND), setf(f'open_{b_}', False), tp('player', f'cp_{a_}'), mv('eye', None), *([setf('cp_block')] if b_ == 1 else [])]
            for text_, c_, o_, p_ in ((SLIDES+' to this position:', [on('cp_pushed')], [], 0), (LEGEND, [off('cp_pushed')], [setf('cp_pushed'), add('score', 1)], 20)):
                if n_ != 1 and p_: continue
                for l_, p2_ in ((None, 0), ('good_ladder', 5), ('bad_ladder', 8)):
                    for snap_, p3_ in (((), 1), (('snap',), 0)):
                        rule(v_, text_+(SNAP if snap_ else ''), wall_, [filled(a_), free(b_), *c_, *([eq(l_, a_)] if l_ else []), *([] if snap_ else [empty(f'cp_{b_}')])], [*slid, *o_, *([setf(l_, b_)] if l_ else []), *([swap(f'cp_{b_}', 'cp_out')] if snap_ else [])], p=31+p_+p2_+p3_, location=here)
    for v_ in ('move', 'pull'):
        for n_ in CELLS: rule(v_, "You can't grab the wall to pull it.", wall_, p=20, location=f'cp_{n_}')
# The ladder, the door and its slot.
L_ = 'cpladder'
rule('@any', 'Come, come!', L_, [on('ladder')], p=60); rule('@any', "You can't see any ladder here.", L_, [off('ladder')], p=61)
for v_ in ('climb up', 'climb'):
    rule(v_, 'You hit your head on the ceiling and fall off the ladder.', L_, [on('ladder')], p=62); rule(v_, '', L_, [eq('ladder', 'good_ladder')], [tp('player', 'cp_ante')], p=63, location='cp_1')
for v_, shut_, open_ in (('open', "You can't force it open.", 'The steel door has already opened.'), ('close', "Do you think it isn't already?", "There doesn't seem to be any way to close it.")): rule(v_, shut_, 'cpdoor', p=20); rule(v_, open_, 'cpdoor', [on('cp_flag')], p=21)
bold('break', 'The door is, to a first approximation, indestructible.', 'cpdoor'); rule('knock', 'Besides a great amount of reverberation, nothing happens.', 'cpdoor', p=20)
rule('put', t('The item vanishes into the slot.')+' {name} (now atomized).', '*', [held('@target')], [mv('*', None)], p=170, context='cp_slot')
for i_ in LOOSE:
    if by[i_]['components'].get('weight', 5) > 10: rule('put', "It doesn't fit.", i_, [held(i_)], p=171, context='cp_slot')
rule('put', t('The book drops into the slot'), 'lore_book', [held('lore_book')], [mv('lore_book', None), setf('cp_flag')], p=172, context='cp_slot')
rule('burn', t('The book is consumed'), 'lore_book', [notin('lore_book', 'player')], [mv('lore_book', None)], p=20, instrument='torch')
rule('open', 'The book can be perused but not left open.', 'lore_book', p=20)
for v_ in ('open', 'examine', 'read'): rule(v_, t('The book seems to will itself open'), 'lore_book', [on('in_dungeon')], p=21)

# ---- the volcano: the balloon, the library, the box in the dusty room and what blows it open
R_ = 'receptacle'; FIRE = on('bag_fire'); AIR = ('vair_1', 'vair_2', 'vair_3', 'vair_4'); LEDGES = ('ledge_1', 'ledge_2'); LANDS = {'vair_2': 'ledge_1', 'vair_4': 'ledge_2'}
OUTSIDE = ('ledge_1', 'ledge_2', 'volcano_bottom')
change(R_, opens=True, reach_inside=False); lidded = has(R_, 'reach_inside', False)
fuels = [t for t in LOOSE if by[t]['components'].get('weight', 5) <= 6]
tick('', [on('fuel')], [setf('fuel', False)], 97)
for t in fuels: tick('', [isin(t, R_)], [setf('fuel', t)], 96)
change('dead_balloon', None)
objs += [marker('explosion_debris')] if 'explosion' not in by else []
change('explosion', None)
TIED = [(' The balloon is tied to a hook by the braided wire.', '. A piece of wire tied to a hook holds the balloon in place.', [on('tied')], 1), (' A braided wire is dangling over the side of the basket.', '. Dangling from the basket is a piece of braided wire.', [], 0)]
DRAPED = 'The cloth bag is draped over the side of the basket. Directly in the middle of the basket is a metal receptacle which is '
WICKER = 'There is a large and extremely heavy wicker basket here. An enormous cloth bag '; FLAT = WICKER+'is draped over the side and is firmly attached to the basket. A metal receptacle is fastened to the center of the basket'; FULLBAG = WICKER+'attached to the basket is inflated. A metal receptacle is fastened to the center of the basket. '
for in_, out_, tied_, p_ in TIED:
    views = [(DRAPED+'closed.', FLAT, [], 0), (DRAPED+'open.', FLAT, [has(R_, 'reach_inside', True)], 2), ('The cloth bag is inflated and some smoke is leaking out of the closed receptacle.', FULLBAG+'Some smoke leaks out around its closed lid', [FIRE], 4)]
    for t in fuels:
        n_ = by[t]['name']; views += [(DRAPED+f'open. A {n_} is nestled inside.', FLAT, [has(R_, 'reach_inside', True), eq('fuel', t)], 3), (f'The cloth bag is inflated and there is a {n_} burning in the receptacle.', FULLBAG+f'In it is a burning {n_}', [FIRE, has(R_, 'reach_inside', True), eq('fuel', t)], 5)]
    for i_, o_, when_, q_ in views:
        rule('@scene', o_+out_, 'balloon', [*tied_, *when_], p=70+2*q_+p_)
        for v_ in ('@room', '@flash'): rule(v_, '\n'+i_+in_, 'balloon', [IN_BASKET, *tied_, *when_], p=100+2*q_+p_)
rule('@scene', '', 'balloon', [IN_BASKET], p=99); rule('@room', '', 'balloon', [IN_BASKET, at('ledge_2')], p=200)
# The parts of it.
for t in (R_, 'cloth_bag', 'braided_wire'):
    PART = 'The {name} is an integral part of the basket and cannot be removed.'
    rule('take', PART+(' The wire might possibly be tied, though.' if t == 'braided_wire' else ''), t, p=20)
    for v_ in ('find', 'examine'): rule(v_, 'The {name} is part of the basket. It may be manipulated within the basket but cannot be removed.', t, p=200)
rule('examine', 'The receptacle is closed.', R_, p=201); rule('examine', 'The receptacle is open.', R_, [has(R_, 'reach_inside', True)], p=202)
rule('open', 'The bag is enormous. The concept of opening it here is ludicrous.', 'cloth_bag', p=20); rule('look in', "It doesn't appear that there's anything inside.", 'cloth_bag', p=20)
HOOKS = {'hook_1': 'ledge_1', 'hook_2': 'ledge_2'}
for h_ in HOOKS: rule('tie', 'The balloon is fastened to the hook.', 'braided_wire', ops=[setf('tied', h_), setf('float_in', 0)], p=20, context=h_); rule('@scene', '', h_, [eq('tied', h_)], p=20)
rule('untie', 'The wire is not tied to anything.', 'braided_wire', p=20); rule('untie', 'The wire falls off of the hook.', 'braided_wire', [on('tied')], [setf('tied', False), setf('float_in', 3)], p=21)
bold('inflate', 'It takes more than words to inflate a balloon.', 'balloon', [IN_BASKET]); bold('inflate', 'It takes more than words to inflate a balloon.', 'cloth_bag', [IN_BASKET])
# What burns in it.
rule('put', 'The receptacle is already occupied.', '*', [any_of(*(isin(t, R_) for t in fuels))], p=170, context=R_)
for t in fuels:
    size_ = by[t]['components'].get('weight', 5); lighted = [isin(t, R_)]; n_ = by[t]['name']
    rule('open', f'Opening it reveals a burning {n_}.', R_, [lidded, FIRE, eq('fuel', t)], [chg(R_, 'reach_inside', False, True)], p=30)
    rule('take', "You don't really want to hold a burning {name}.", t, [FIRE, isin(t, R_)], p=70)
    for f_ in FLAMES:
        BURNS_ = 'The {name} burns inside the receptacle.'
        rule('burn', BURNS_, t, [lit(f_), *lighted], [setf('fire_in', size_*20)], p=40, instrument=f_)
        rule('burn', BURNS_+'\nThe cloth bag inflates as it fills with hot air.', t, [lit(f_), *lighted, off('bag_fire')], [setf('fire_in', size_*20), setf('bag_fire'), setf('float_in', 3)], p=41, instrument=f_)
        rule('burn', BURNS_+'\nThe cloth bag inflates as it fills with hot air.\nA small label drops from the bag into the basket.', t, [lit(f_), *lighted, off('bag_fire'), off('label_fell')], [setf('fire_in', size_*20), setf('bag_fire'), setf('label_fell'), mv('balloon_label', 'balloon'), setf('float_in', 3)], p=42, instrument=f_)
# In a basket or a bucket, what is let go stays in it.
for v_, (_, in_) in VEHICLES.items(): rule('drop', 'Dropped.', '*', [held('@target'), in_], [mv('*', v_)], p=5)
for v_, (n_, in_) in VEHICLES.items(): rule('@scene', '{here} (outside the '+n_+')', '*', [in_, notin('@target', v_)], p=7)
# Steering.
rule('go', "You can't go there in a basket.", '@passage', [IN_BASKET], [setf('float_in', 3)], p=40); rule('go', 'You are tied to the ledge.', '@passage', [IN_BASKET, on('tied')], p=42); rule('go', "You can't control the balloon this way.", '@absent', [IN_BASKET], p=42)
for a_, b_ in LANDS.items(): rule('go', 'The balloon lands.', '@passage', [IN_BASKET], [mv('balloon', b_), tp('player', b_), setf('float_in', 3)], p=41, location=a_)
for l_ in LEDGES: ways[:] = [w_ for w_ in ways if (w_['from_anchor'], w_['passage_name']) != (l_, 'west')]; way(l_, 'west', 'volcano_bottom', shown='gnome_door')
for a_ in AIR:
    for t_ in ('@none', 'balloon'):
        for v_ in ('disembark', 'stand'): rule(v_, 'You realize that getting out here would be fatal.', t_, [IN_BASKET], p=25, location=a_)
# Up while there is fire under the open lid, down otherwise.
rising = any_of(both(FIRE, has(R_, 'reach_inside', True)), at(*LEDGES)); watched = [at(*OUTSIDE), off('seat')]; again_ = setf('float_in', 3)
WATCH = 'You watch as the balloon slowly '
def fly(from_, to_, in_text, out_text, when=(), more=()):
    when = [isin('balloon', from_), *when]; there_ = isin('balloon', from_)
    return [(in_text+'\n', [*when, IN_BASKET], [again_, mv('balloon', to_), tp('player', to_)]), (WATCH+out_text, [*when, *watched], [again_, mv('balloon', to_), *more]), ('', when, [again_, mv('balloon', to_), *more])]
OUT = 'The balloon floats majestically out of the volcano, revealing a breathtaking view of a wooded river valley surrounded by impassable mountains. In a clearing stands a white house. You drift into high winds, which carry you towards the snow-capped peaks. Oh, no! You crash into the jagged cliffs of the Flathead Mountains!'
top_ = [isin('balloon', 'vair_4'), rising]; away_ = [mv('balloon', None), setf('fire_in', 0)]
flights = [(OUT, [*top_, IN_BASKET], [*away_, die]), ('You watch the balloon drift out over the rim and away on the wind.', [*top_, *watched], away_), ('', top_, away_)]
for i_ in (0, 1, 2): flights += fly(AIR[i_], AIR[i_+1], 'The balloon ascends.', 'ascends.', [rising])
for b_, a_ in (('ledge_1', 'vair_2'), ('ledge_2', 'vair_4')): flights += fly(b_, a_, 'The balloon leaves the ledge.', 'floats away. It seems to be ascending, due to its light load.', [rising], [setf('gnome_in', 10), setf('lid_blown')])
flights += fly('volcano_bottom', 'vair_1', 'The balloon rises slowly from the ground.', 'lifts off.', [rising])
flights += [('You have landed, but the balloon did not survive.\n', [isin('balloon', 'vair_1'), IN_BASKET, off('bag_fire')], [mv('balloon', None), mv('dead_balloon', 'volcano_bottom'), setf('seat', False), tp('player', 'volcano_bottom')])]
flights += fly('vair_1', 'volcano_bottom', 'The balloon has landed.', 'lands.')
for i_ in (3, 2, 1): flights += fly(AIR[i_], AIR[i_-1], 'The balloon descends.', 'descends.')
alarm('float_in', *flights, ('', [], [again_]))
tick('', [on('lid_blown'), lidded], [chg(R_, 'reach_inside', False, True)], 86); tick('', [on('lid_blown')], [setf('lid_blown', False)], 85)
alarm('fire_in', *((f"The {by[t]['name']} has now burned out, and the cloth bag starts to deflate.", [isin(t, R_), any_of(IN_BASKET, *(both(isin('balloon', r_), isin('player', r_)) for r_ in OUTSIDE))], [mv(t, None), setf('bag_fire', False)]) for t in fuels), *(('', [isin(t, R_)], [mv(t, None), setf('bag_fire', False)]) for t in fuels))

# The ledges, and the gnome who knows the way out.
WIDE = 'You are on a wide ledge high in the volcano. The rim of the volcano is about 200 feet above and there is a precipitous drop to the bottom. '
room('ledge_2', WIDE+'There is a small door to the south.'); room('ledge_2', WIDE+'The way to the south is blocked by rubble.', [on('debris_safe_room')], 1)
G_ = 'gnome'; NERVOUS = 'The gnome appears increasingly nervous.'; gone_ = [mv(G_, None)]
APPEARS = 'A volcano gnome seems to walk straight out of the wall and '
alarm('gnome_in', (APPEARS+'noticing the wand, straight back in.', [at(*LEDGES), held('wand')], []), *((APPEARS+'says "I have a busy appointment schedule and little time to waste on trespassers, but for a small fee I\'ll show you the way out." You notice the gnome nervously glancing at his watch.', [at(l_)], [mv(G_, l_)]) for l_ in LEDGES), ('', [], [setf('gnome_in', 1)]))
spoken(G_, NERVOUS); rule('@any', NERVOUS, G_, p=10); spoken(G_, NERVOUS, [off('gnome_told')], [setf('gnome_told'), setf('nervous_in', 5)], p=21); rule('@any', NERVOUS, G_, [off('gnome_told')], [setf('gnome_told'), setf('nervous_in', 5)], p=11)
alarm('nervous_in', ('The gnome glances at his watch. "Oops. I\'m late for an appointment!" He disappears, leaving you alone on the ledge.', [isin(G_, '@anchor')], gone_), ('', [], gone_))
for v_ in ('give', 'throw'):
    rule(v_, '"That wasn\'t quite what I had in mind," he says, crunching the {name} in his rock-hard hands.', '*', [held('@target')], [mv('*', None)], p=30, context=G_)
    rule(v_, '"That certainly wasn\'t what I had in mind," he says, and disappears.', 'brick', [held('brick'), *BOMB], [mv('brick', '@anchor'), *gone_, setf('gnome_in', 0), setf('nervous_in', 0)], p=33, context=G_)
    for t in VALUES: rule(v_, '"Thank you very much for the {name}. I don\'t believe I\'ve ever seen one as beautiful. Follow me," he says, and a door appears on the west end of the ledge. Through the door, you can see a narrow chimney sloping steeply downward. The gnome moves quickly, and disappears from sight.', t, [held(t)], [mv(t, None), *gone_, setf('gnome_door')], p=32, context=G_)

# The books: moving one, all look disturbed.
BOOKS = ('purple_book', 'green_book', 'blue_book', 'white_book')
for b_ in BOOKS:
    tick('', [held(b_)], [setf('books_moved')], 80)
    tick('', [on('books_moved'), has(b_, 'fresh', True)], [chg(b_, 'fresh', True, False)], 79)
for t_, c_, o_, p_ in (('', [], [], 30), ('(Taken)\n', [notin('purple_book', 'player')], [mv('purple_book', 'player')], 31)): rule('read', t_+by['purple_book']['components']['text']+'\nOpening the purple book reveals a Flathead stamp.', 'purple_book', [has('purple_book', 'reach_inside', False), isin('stamp', 'purple_book'), *c_], [*o_, chg('purple_book', 'reach_inside', False, True)], p=p_)

# The rusty box.
change('brick', opens=False, reach_inside=True); rule('examine', "There's nothing special about the brick.", 'brick', p=20); rule('look in', "You can't look inside a brick.", 'brick', p=20); rule('examine', 'The box is closed.', 'safe', p=20)
DUSTY = 'You are in a dusty old room which is featureless, except for an exit on the north side.\n'
room('safe_room', DUSTY+'Imbedded in the far wall is a rusty box. It appears to be somewhat damaged, since an oblong hole has been chipped out of the front of it.'); room('safe_room', DUSTY+'On the far wall is a rusty box, whose door has been blown off.', [on('safe_blown')], 1)
change('safe', opens=False, reach_inside=False); change('slot', opens=False, reach_inside=True); blown = [on('safe_blown')]
rule('@scene', 'The {name} contains:\n{inside:@listed|newest}', 'slot', [any_of(*(isin(t_, 'slot') for t_ in LOOSE))], p=30)
rule('take', 'The box is imbedded in the wall.', 'safe', p=20)
for v_, t_ in (('open', 'The box is rusted and will not open.'), ('close', "The box isn't open!")): rule(v_, t_, 'safe', p=20); rule(v_, 'The box has no door!', 'safe', blown, p=21)
rule('@scene', '{inside:@fresh}\nThe box contains:\n{inside:@listed|newest}', 'safe', blown, p=20)
rule('@scene', '{inside:@fresh}', 'safe', [*blown, notin('card', 'safe')], p=21); rule('@scene', '', 'safe', [*blown, empty('safe')], p=22)
OTHER = "Now you've done it. It seems that the brick has other properties than weight, namely the ability to blow you to smithereens."
rule('burn', OTHER, 'brick', ops=[mv('brick', None), die], p=60, instrument='match')
for v_ in ('burn', 'turn on'):
    more_ = {'instrument': 'match'} if v_ == 'burn' else {}
    rule(v_, 'The string starts to burn.', 'fuse', [lit('match')], [setf('fuse_lit'), setf('fuse_in', 2)], p=60, **more_)
NEARBY = 'There is an explosion nearby.'; brick_ = isin('fuse', 'brick'); done_ = [mv('fuse', None), mv('brick', None), setf('fuse_lit', False)]
blast = lambda r: [*done_, setf('munged', r), setf('safe_in', 6), mv('explosion', r)]
alarm('fuse_in', (OTHER, [brick_, near('brick')], [*done_, setf('blast_here'), die]), (OTHER, [brick_, isin('brick', 'slot'), at('safe_room')], [*done_, setf('blast_here'), die]),
    (NEARBY, [brick_, isin('brick', 'slot')], [*blast('safe_room'), setf('safe_blown'), mv('slot', None), setf('safe_opens')]),
    *((NEARBY, [brick_, isin('brick', low(r_))], blast(low(r_))) for r_ in ROOMS), ('', [brick_, gone('brick')], [mv('fuse', None), setf('fuse_lit', False)]), (NEARBY, [brick_], done_),
    ('The string rapidly burns into nothingness.', [near('fuse')], [mv('fuse', None), setf('fuse_lit', False)]), ('', [], [mv('fuse', None), setf('fuse_lit', False)]))
tick('', [on('safe_opens')], [setf('safe_opens', False), chg('safe', 'reach_inside', False, True)], -45)
for r_ in map(low, ROOMS):
    tick('', [on('blast_here'), isin('player', r_)], [setf(f'debris_{r_}'), mv('explosion', r_), setf('blast_here', False)], -19)
    tick('', [eq('munged', r_), eq('safe_in', 1)], [setf(f'debris_{r_}')], 79); tick('', [eq('munged', r_), has(r_, 'seen', True)], [chg(r_, 'seen', True, False), setf('munged_seen')], -46)
FELL = 'You may recall that recent explosion. Probably as a result of it, you hear an ominous rumbling, as if a nearby room had collapsed.'
alarm('safe_in', *(('The room trembles and 5000 tons of rock fall on you, turning you into a pancake.', [eq('munged', low(r_)), at(low(r_))], [die]) for r_ in ROOMS), (FELL, [off('dead'), eq('munged', 'safe_room')], [setf('ledge_falls_in', 9)]), (FELL, [off('dead')], []))
fallen = [setf('fallen_ledge_2'), mv('hook_2', None)]
alarm('ledge_falls_in', ('The ledge collapses, probably as a result of the explosion, and plummets to the ground far below. Sadly, you were still attached to the ledge.', [at('ledge_2'), IN_BASKET, on('tied')], [*fallen, mv('balloon', None), mv('dead_balloon', 'volcano_bottom'), setf('tied', False), setf('bag_fire', False), setf('float_in', 0), setf('fire_in', 0), die]),
    ('The ledge collapses, leaving you with no place to land.', [at('ledge_2'), IN_BASKET], fallen), ('The force of the recent explosion has caused the ledge to collapse.', [at('ledge_2')], [*fallen, die]),
    ('The ledge collapses. (That was a narrow escape!)', [off('dead')], fallen), ('', [], fallen))

# A coin at hand is what «zorkmid» means.
tick('', [near('coin'), notin('zorkmid', 'void')], [mv('zorkmid', 'void')], 88); tick('', [{'or': [both(notin('coin', 'player'), notin('coin', '@anchor'))]}, isin('zorkmid', 'void')], [mv('zorkmid', 'self')], 88)

# Matches.
rule('turn off', 'The match is out.', 'match', [lit('match')], [chg('match', 'light', True, False), setf('match_in', 0), setf('light_out')], p=5)
out_ = FL('struck', 'gte', 5)
for v_ in ('turn on', 'burn'):
    rule(v_, "I'm afraid you have run out of matches.", 'match', [out_], p=9); strike = [add('struck', 1), setf('match_in', 2)]; STRIKES = 'One of the matches starts to burn.'
    rule(v_, STRIKES, 'match', [held('match'), lit('match')], strike, p=7); rule(v_, STRIKES, 'match', [held('match'), DARK], [*strike, chg('match', 'light', False, True), AGAIN], p=6); rule(v_, STRIKES, 'match', [held('match')], [*strike, chg('match', 'light', False, True)], p=5)
    rule(v_, "You're not holding the matchbook.", 'match', p=4) if v_ == 'turn on' else None
for n_ in range(6): rule('count', f"You have {5-n_} match{'' if n_ == 4 else 'es'}.", 'match', [eq('struck', n_)], p=19)
rule('examine', 'No match is burning.', 'match', p=8); rule('examine', 'A match is burning.', 'match', [lit('match')], p=9)
alarm('match_in', ('The match has gone out.', [lit('match')], [chg('match', 'light', True, False), setf('light_out')]))
rule('throw', 'The lamp has smashed into the floor, and the light has gone out.', 'lamp', [held('lamp')], [mv('lamp', None), mv('broken_lamp', '@anchor'), setf('light_out')], p=300); rule('throw', 'The lamp has smashed into the floor, and the light has gone out.', 'lamp', [held('lamp')], [mv('lamp', None), mv('broken_lamp', '@anchor'), setf('light_out')], p=300, context='*')

# Ways that something has blocked.
for w_ in list(ways):
    for k_, text_ in BLOCKED.items():
        to_ = w_['to_anchor']
        if to_ == w_['from_anchor'] or k_ == 'rubble' and to_ not in SMALL or k_ == 'gas' and to_ != 'cage_room' or k_ == 'fallen' and to_ != 'ledge_2' or w_['from_anchor'] == 'carousel_room' and not w_['macro_edge_id'].endswith('_fixed'): continue
        ways.insert(0, {**w_, 'macro_edge_id': w_['macro_edge_id']+'_'+k_, 'to_anchor': w_['from_anchor'], 'crossing_text': text_, 'revealed_by': f'{k_}_{to_}'})

# What is worn.
for t in LOOSE:
    if 'WEARBIT' in T[zil(t)].get('FLAGS', []):
        rule('@held', '  A {name} (being worn)', t, p=5)
        for v_ in ('take', 'wear'): rule(v_, 'You are now wearing the {name}.', t, [has(t, 'fresh', True)], [mv(t, 'player'), chg(t, 'fresh', True, False)], p=32)
        rule('take', 'You are now wearing the {name}.', t, ops=[mv(t, 'player')], p=30); rule('wear', 'You are now wearing the {name}.', t, ops=[mv(t, 'player')], p=30); rule('wear', 'You are already wearing it.', t, [held(t)], p=31)
rule('read', '{text}', 'stamp', [isin('stamp', 'purple_book'), held('purple_book')], p=40)
rule('examine', "There's nothing special about the {name}.", 'balloon', p=30); rule('look in', "You can't look inside a {name}.", 'balloon', p=30)

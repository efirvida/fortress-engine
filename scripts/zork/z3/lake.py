# ---- the lake, the table with views, the grues, the key and the aqueduct
SHORES = ('lake_shore', 'far_shore', 'south_shore'); on_lake = isin('player', 'on_lake'); under = isin('player', 'in_lake')
change('algae', hidden=True)
# Whoever goes in lets go of everything but what they wear.
WORN = ('amulet', 'hood', 'cloak', 'ring')
for v_ in ('go through', 'jump', 'jump over', 'board', 'climb in'):
    rule(v_, 'Just where do you think you are?', 'lake', p=20)
    for r_ in SHORES: rule(v_, '', 'lake', ops=[setf('plunge')], p=21, location=r_)
    rule(v_, '', 'lake', ops=[tp('player', 'in_lake')], p=21, location='on_lake')
rule('look under', "You can't see under the surface from here.", 'lake', p=20); rule('look under', t("You can't quite make out the bottom"), 'lake', p=21, location='on_lake')
rule('jump', '', '@none', ops=[tp('player', 'in_lake')], p=20, location='on_lake')
for r_ in ('on_lake', 'in_lake'): rule('swim', "What do you think you're doing?", '@none', p=20, location=r_); rule('swim', "What do you think you're doing?", 'lake', p=20, location=r_)
SPOILT = {'torch': 'fried_torch', 'lamp': 'fried_lamp', 'waybread': None}
for i_ in LOOSE:
    if i_ in WORN: continue
    wet_ = [mv(i_, 'in_lake')] if i_ not in SPOILT else [mv(i_, None), *([mv(SPOILT[i_], 'in_lake')] if SPOILT[i_] else [])]
    tick('', [on('plunge'), held(i_)], [*wet_, setf('soaked')], 89)
tick(t('The shock of entering the frigid'), [on('plunge'), on('soaked')], p=88.9); tick(t('You are nearly paralyzed by the icy'), [on('plunge'), off('soaked')], p=88.9)
tick('', [on('plunge')], [setf('plunge', False), setf('soaked', False), setf('lake_time', 0), setf('swimming'), tp('player', 'on_lake')], 88.8)
worth('lake', on_lake)
tick('', [on_lake], [setf('lake_in', 0)], 81)
tick('', [under, CAME], [setf('lake_in', 3)], 81)
# Under water every way leads to more water.
WATERS = [d_ for d_, x_ in T['IN-LAKE']['exits'].items() if x_.get('to') == 'IN-LAKE']
ways[:] = [w_ for w_ in ways if not (w_['from_anchor'] == 'in_lake' and w_['to_anchor'] == 'in_lake' and w_['passage_name'].upper() in WATERS)]
for d_ in WATERS:
    way('in_lake', d_.lower(), f'threshold_{d_.lower()}')
    tick('', [isin('player', f'threshold_{d_.lower()}'), isin('eye', 'in_lake')], [tp('player', 'in_lake'), mv('eye', None)], 95)
rule('take', "You can't take that!", '*', [has('@target', 'takeable', False)], p=60, location='in_lake')
rule('take', 'The {name} is yours for a moment, but drops from your grasp.', '*', [upto('quip', 18), notin('@target', 'player'), has('@target', 'takeable', True)], p=61, location='in_lake')
HEAVY_ONES = [i_ for i_ in LOOSE if by[i_]['components'].get('weight', 5) > 25]
rule('take', "You can't carry that much underwater.", '*', [any_of(*(held(i_) for i_ in HEAVY_ONES))], p=62, location='in_lake')
change('shiny_object', takeable=False, wanted=False); change('amulet', hidden=True, wearable=True)
for v_ in ('take', 'find'):
    rule(v_, t('The shiny object slips'), 'shiny_object', p=70); rule(v_, t('You reach the shiny object'), 'shiny_object', [upto('quip', 30)], [mv('shiny_object', None), mv('amulet', 'player'), chg('amulet', 'hidden', True, False)], p=71)
every('deep', [under], ('A large and hungry-looking fish is swimming in the neighborhood.', [upto('fish', 10)], []), ('Oh, no! A tremendous fish just swallowed you whole!', [upto('bite', 4), off('unseen')], [setf('lake_in', 0), setf('swimming', False), die]),
    (t('Out of the corner of your eye, a small'), [isin('shiny_object', 'in_lake'), upto('gleam', 40)], []), (t('You catch a brief glimpse'), [isin('shiny_object', 'in_lake'), upto('gleam', 82)], []), (t('Something sparkling'), [isin('shiny_object', 'in_lake')], []), rolls=('fish', 'bite', 'gleam'))
alarm('lake_in', ('You run out of air and return to the surface.', [under], [tp('player', 'on_lake')]))
in_water = at('on_lake', 'in_lake')
every('swim', [on('swimming')], (t('A giant roc, previously'), [upto('roc', 10), on_lake, off('unseen')], [add('lake_time', 1), setf('roc_in', 2)]), ('', [notin('player', 'on_lake'), notin('player', 'in_lake')], [setf('swimming', False), setf('lake_in', 0), setf('roc_in', 0)]),
    (t('The icy waters are taking'), [eq('lake_time', 3)], [add('lake_time', 1)]), (t('You are becoming very weak'), [eq('lake_time', 5)], [add('lake_time', 1)]),
    ('Your strength gives out, and you drown in the frigid waters.', [FL('lake_time', 'gte', 7)], [setf('swimming', False), setf('lake_in', 0), setf('roc_in', 0), die]), ('', [], [add('lake_time', 1)]), rolls=('roc',))
alarm('roc_in', ('The roc snatches you in its jaws and has you for lunch.', [on_lake, off('unseen')], [setf('swimming', False), die]))
rule('dig', "You don't come across anything unusual.", 'sand', p=20); rule('dig', "You don't come across anything unusual.", 'sand', p=20, instrument='*')
rule('examine', t('There is nothing notable on'), 'sand', p=20); rule('take', 'It slips through your fingers.', 'sand', p=70); rule('eat', 'Yeecchhhh!', 'algae', p=20)
rule('go through', 'Yucko.', 'swamp', p=20); rule('dig', "There's nothing there.", 'shore', p=20); rule('dig', "There's nothing there.", 'shore', p=20, instrument='*')
rule('turn on', t("The lamp isn't functioning"), 'fried_lamp', p=20); rule('turn on', "It's hopeless. The torch is wet.", 'fried_torch', p=20)
rule('turn on', "It's already lit.", 'torch', [lit('torch')], p=20); rule('turn on', 'You have nothing to light it with.', 'torch', p=19)
rule('turn off', 'You manage to extinguish the flame.', 'torch', [lit('torch')], [chg('torch', 'light', True, False), setf('light_out')], p=20); rule('turn off', 'It has already been extinguished.', 'torch', p=19)

# The room with a view of other places, and of other games.
VISTA = t('You are in a small chamber carved in the rock, with the sole')
room('view_room', VISTA+'{flag:roman}".')
ROMANS = ('I', 'II', 'III', 'IV'); PLACES = ('timber_room', 'room_8', 'damp_passage', 'zork_iv')
VIEWS = [t('You see a passage cluttered'), t('You see a tiny room with rough'), t('You see a wide room with two'), t('You see the interior of a huge temple')]
START.append(setf('roman', 'I'))
for n_, (r_, v_) in enumerate(zip(PLACES, VIEWS)):
    rule('rub', t('You touch the table and'), 'viewing_table', [eq('view', n_+1)], [tp('player', r_), setf('snap_back', 3), setf('looked')], p=20)
    for verb_ in ('examine', 'look in'): rule(verb_, t('The surface is pale and')+'\n'+v_+'\nThe image slowly fades.', 'viewing_table', [eq('view', n_+1)], p=20)
worth('view', on('looked'))
for v_ in ('examine', 'read'): rule(v_, 'The indicator reads "{flag:roman}".', 'view_indicator', p=20)
alarm('view_in', *(('' if not here_ else f'The indicator above the table flickers briefly, then changes to "{ROMANS[(n_+1) % 4]}".', [eq('view', n_+1), *([isin('player', 'view_room')] if here_ else [])], [setf('view', (n_+1) % 4+1), setf('roman', ROMANS[(n_+1) % 4]), setf('view_in', 4)]) for here_ in (True, False) for n_ in range(4)))
alarm('snap_back', ('You suddenly find yourself back in the viewing room!', [], [tp('player', 'view_room'), tp('eye', 'view_room')]))
ALTAR = next(x for x in TEXTS if x.startswith('Sacrificial Altar\n')).strip()
tick(ALTAR, [isin('player', 'zork_iv'), off('dying')], [setf('snap_back', 0), die], 91)
tick('', [isin('player', 'timber_room')], [setf('empty_handed')], 91); tick('', [isin('player', 'timber_room'), any_of(*(held(i_) for i_ in LOOSE if by[i_]['components'].get('weight', 5) > 4))], [setf('empty_handed', False)], 90.9)

# The repellent, and the lair where it is needed.
SPRAY = t('The spray smells like a mixture'); empty_can = on('spray_used')
rule('shake', 'There is a sloshing sound from inside.', 'repellent', p=20); rule('shake', 'The can seems empty.', 'repellent', [empty_can], p=21)
rule('burn', 'The can explodes and you die a horribly smelly death.', 'repellent', ops=[die], p=20, instrument='*')
rule('spray', 'What do you want to spray the {said_target} on?', 'repellent', p=20, free=True)
ON_ME = [setf('spray_used'), setf('sprayed'), setf('spray_in', 5)]
for v_ in ('spray', 'put'):
    rule(v_, SPRAY, 'repellent', ops=[setf('spray_used')], p=170, context='*'); rule(v_, SPRAY, 'repellent', ops=ON_ME, p=171, context='me'); rule(v_, 'The repellent is all gone.', 'repellent', [empty_can], p=180, context='*')
rule('spray', SPRAY, '*', [near('repellent')], [setf('spray_used')], p=170, instrument='repellent'); rule('spray', SPRAY, 'me', [near('repellent')], ON_ME, p=171, instrument='repellent'); rule('spray', 'The repellent is all gone.', '*', [empty_can], p=180, instrument='repellent')
alarm('spray_in', ('That horrible smell is much less pungent now.', [], [setf('sprayed', False)]))
SLOPES = '\n'+'The ground continues to slope upwards away from the lake. You can barely detect a dim light from the east.'
for w_, pre_ in ((BLACK, [off('sprayed')]), ('It is pitch black.', [on('sprayed')])):
    rule('look', w_+SLOPES, '@none', [DARK, *pre_], p=20, location='dark_2')
    for p_ in (52.06, -9.94, -24.94): tick(w_+SLOPES, [CAME, DARK, isin('player', 'dark_2'), *pre_], [EYE], p_)
lair = at('dark_1', 'dark_2')
tick("Oh, no! You have walked into a den of hungry grues and it's dinner time!", [on('groping'), upto('grue', 80), off('sprayed'), lair], [setf('groping', False), die], 74.1)
tick('Oh, no! Dozen of lurking grues attack and devour you! You must have stumbled into an authentic grue lair!', [CAME, DARK, on('was_dark'), upto('grue', 80), off('sprayed'), lair], [die], 72.1)

# The key and the way down.
KEYROOM = t('You are between some rock')
room('key_room', KEYROOM+'\nTo one side of the room is a large manhole cover.'); room('key_room', KEYROOM+'\n'+t('A heavy manhole cover has been'), [on('cover_moved')], 1)
for v_ in ('move', 'raise', 'open'): rule(v_, t('The cover is moved a bit'), 'cover', ops=[setf('cover_moved')], p=20)
rule('take', 'The cover is far too heavy to take.', 'cover', p=20)
pick('examine', [k_+'\nStrange, though. The key seems to change shape constantly.' for k_ in (t('The key is a long and heavy'), t('The key is short and stubby'), t('The key is round and thin'), 'The key is shiny with many prongs.', 'The key is sharp as an awl, and rusted badly.')], 'key', p=20)
MISFIT = t('The key, which initially')
for i_ in ('chest', 'jewel_door', 'wooden_door', 'iron_door', 'secret_door', 'dungeon_door', 'cell_door'): rule('unlock', MISFIT, i_, p=70, instrument='key')

# The aqueduct, until it falls.
ARCHES = t('You are now on one of the tallest'); SLIDE = t('You are near the northern end')
room('aq_2', ARCHES); room('aq_2', ARCHES+'\n'+t('The channel ends abruptly'), [off('aq_flag')], 1); room('aq_3', SLIDE); room('aq_3', SLIDE+'\n'+t('The southern part of the aqueduct'), [off('aq_flag')], 1)
rule('examine', t('The aqueduct is large'), 'aqueduct', p=20)
for v_ in ('jump', 'jump over'): rule(v_, 'You execute a perfect swan dive into the rocks below!', 'aqueduct', ops=[die], p=20)
rule('examine', t('The channel is a few feet'), 'water_channel', p=20)
for v_ in ('board', 'climb in'): rule(v_, t("You're standing in it."), 'water_channel', p=20); rule(v_, "Getting into the channel wouldn't be of much use.", 'water_channel', p=21, location='damp_passage')
for v_ in ('take', 'move', 'pull'): rule(v_, "Don't be silly.", 'moss', p=20)
rule('climb up', "It's much too slippery.", 'waterfall', p=20); rule('climb', "It's much too slippery.", 'waterfall', p=20)
rule('examine', 'The arches all show some signs of decay.', 'arch', p=20); rule('examine', t('The arch before you is broken. The'), 'arch', [off('aq_flag')], p=21)
START += [roll('cleft_in', 70), add('cleft_in', 70)]
TREMOR = t('There is a great tremor'); FAR_AWAY = ('zork_iv', 'room_8', 'timber_room', 'lower_shaft', 'ladder_bottom', 'ladder_top')
SPLIT = [setf('cleft_flag'), setf('aq_flag', False)]
FALLS = lambda way_: TREMOR+f'\nThe channel beneath your feet trembles. Then the channel just to the {way_} collapses and falls into the chasm!'
alarm('cleft_in', (t('You feel a mild tremor'), [at(*FAR_AWAY)], SPLIT), (TREMOR+'\n'+t('To the east, next to the great'), [isin('player', 'museum_ante')], SPLIT), (TREMOR+'\n'+t('One of the giant pillars'), [isin('player', 'aq_view')], SPLIT),
    (FALLS('north'), [isin('player', 'aq_2')], SPLIT), (FALLS('south'), [isin('player', 'aq_3')], SPLIT), (TREMOR, [], SPLIT))

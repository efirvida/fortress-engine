# ---- the sword's warnings, the lamp thrown away, and the words this episode adds
FOES = ('shadow', 'man', 'old_man', 'dungeon_master')
glowing = [held('sword'), on('sword_on')]
D('', glowing, [setf('near_foe', 0)])
for r_ in ROOMS:
    if r_ in MIRRORS and r_ != 'FRONT-DOOR': continue
    beyond = sorted({low(x['to']) for x in T[r_]['exits'].values() if x.get('to', 'CP') != 'CP'})
    if beyond: D('', [*glowing, isin('player', low(r_)), any_of(*(isin(f_, n_) for n_ in beyond for f_ in FOES))], [setf('near_foe', 1)])
D('', [*glowing, any_of(both(box_at('mrg'), isin('player', 'in_mirror')), at('mrge', 'mrg', 'mrgw'))], [setf('near_foe', 1)])
D('', [*glowing, any_of(*(isin(f_, '@anchor') for f_ in FOES))], [setf('near_foe', 2)])
D('', [*glowing, any_of(both(isin('player', 'cliff'), off('man_gone')), both(isin('player', 'cliff_ledge'), on('man_flag')))], [setf('near_foe', 1)])
for n_, t_ in enumerate(('Your sword is no longer glowing.', 'Your sword is glowing with a faint blue glow.', 'Your sword has begun to glow very brightly.')): D(t_, [*glowing, eq('near_foe', n_), FL('glow', 'ne', n_)], [setf('glow', n_)])
D('', [on('sword_on'), notin('sword', 'player')], [setf('sword_on', False)])
SMASH = [mv('lamp', None), mv('broken_lamp', '@anchor'), setf('light_out')]
for k_ in ({}, dict(context='*')): rule('throw', 'The lamp smashes. The light is now out.', 'lamp', [held('lamp')], SMASH, p=300, **k_)
# What is worn is worn as soon as it is taken.
for i_ in WORN:
    rule('@held', '  A {name} (being worn)', i_, p=6)
    for v_ in ('take', 'wear'):
        rule(v_, 'You are already wearing it.', i_, [held(i_)], p=68); rule(v_, 'You are now wearing the {name}.', i_, [notin(i_, 'player')], [mv(i_, 'player')], p=32); rule(v_, 'You are now wearing the {name}.', i_, [notin(i_, 'player'), has(i_, 'hidden', True)], [mv(i_, 'player'), chg(i_, 'hidden', True, False)], p=33)
for i_ in ('sceptre', 'jewelled_knife'): rule('take', 'Taken.', i_, [notin(i_, 'player'), has(i_, 'hidden', True)], [mv(i_, 'player'), chg(i_, 'hidden', True, False)], p=33)
GAP = "You look before leaping and realize you would never survive."
for v_ in ('jump', 'jump over'): rule(v_, GAP, 'chasm', p=20)
rule('cross', "You'll have to find a bridge.", 'chasm', p=20)
LOST = ['You should have looked before you leaped.', 'In the movies, your life would be passing before your eyes.', 'Geronimo...']
for r_, c_ in (('cliff', [off('rope_flag')]), ('aq_view', []), ('in_lake', []), ('key_room', [off('cover_moved')]), ('aq_2', [])):
    pick('jump', ['This was not a very safe place to try jumping.\n'+x_ for x_ in LOST], '@none', when=c_, ops=[die], p=10, location=r_)
rule('examine', 'A good trick, as you are currently invisible.', 'me', [on('unseen')], p=400)
MORE = {'turn': ['rotate'], 'tie': ['tie up'], 'push': [], 'hide': ['conceal'], 'climb on': ['sit down on'], 'follow': ['follow me']}

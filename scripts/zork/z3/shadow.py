# ---- the junction and its sword, the land of shadow and who walks there, the sea and its sailor
rule('@scene', 'Standing before you is a great rock.', 'stone', p=70)
rule('@scene', 'Standing before you is a great rock. Imbedded within it is an Elvish sword.', 'stone', [isin('sword', 'stone')], p=71)
change('stone', opens=False); change('sword', at='stone')
stuck = isin('sword', 'stone')
for v_ in ('take', 'move', 'pull'):
    rule(v_, "The sword is deeply imbedded in the rock. You can't budge it.", 'sword', [stuck], p=60); rule(v_, 'Who do you think you are? Arthur?', 'sword', [stuck, upto('quip', 6)], p=61)
    rule(v_, t('The stone is far too massive'), 'stone', p=20)
rule('push', t('The stone is far too massive'), 'stone', p=20); rule('look under', t("Since it can't be moved"), 'stone', p=20)
for v_ in ('open', 'close'): rule(v_, "You can't be serious.", 'stone', p=20)
rule('put', "You can't force anything into the stone.", '*', p=170, context='stone')
rule('take', 'Taken.', 'sword', [has('sword', 'takeable', True), notin('sword', 'player'), notin('sword', 'stone')], [mv('sword', 'player'), setf('sword_on')], p=5)

# The hooded figure.  Strength is five less the wounds.
FIGURE = 'hooded figure'
STATE = [' has a great deal of strength, perhaps matching your own.', " has a light wound which hasn't affected its seemingly great strength.", ' has some wounds and is probably not capable of hindering your movement.', ' is hurt, and its strength appears to be fading.', ' appears to be badly hurt and defenseless.']
SHADOWS = [f'shadow_{n}' for n in range(1, 9)]
NAMES = {'north': 'north', 'south': 'south', 'east': 'east', 'west': 'west', 'nw': 'northwest', 'ne': 'northeast', 'se': 'southeast', 'sw': 'southwest'}
FREE = [setf('blocked', False), *(setf(f'blocked_{d_}', False) for d_ in NAMES)]
VANISH = [mv('shadow', None), setf('shadow_gone'), *FREE]
here_ = isin('shadow', '@anchor'); in_shadow = at(*SHADOWS); fighting = setf('fighting')
change('shadow', None, reach_inside=True, opens=False)
for i_ in ('hood', 'cloak'): change(i_, 'shadow')
for n_, s_ in enumerate(STATE): rule('@scene', 'A cloaked and hooded person, carrying a sword not unlike your own, is '+('standing blocking the way to the {flag:blocked}.' if n_ < 2 else 'here.')+f'\nThe {FIGURE}'+s_, 'shadow', [eq('s_hurt', n_)], p=70)
ahead = len(ways)
for r_ in SHADOWS:
    for d_ in T[zil(r_)]['exits']:
        if d_.lower() in NAMES: way(r_, d_.lower(), r_, 'Your way is blocked by the hooded figure.', shown=f'blocked_{d_.lower()}', key='_blocked')
ways[:] = ways[ahead:]+ways[:ahead]
FIGHT = [setf('fighting'), setf('cure_in', 11)]
STRUCK = [setf('strike'), setf('figure_told', False)]
for more_, w_, p_ in ((['with the sword'], [], 30), (None, [], 30)):
    how_ = dict(instrument='sword') if more_ else {}
    text_ = '' if more_ else '(with the sword)\n'
    for x_, y_ in ((off('point_fight'), POINT('fight')[1]), (on('point_fight'), [])):
        for f_, g_ in ((off('fighting'), FIGHT), (on('fighting'), [])): rule('attack', text_, 'shadow', [held('sword'), x_, f_], [*y_, *g_, *STRUCK], p=p_, **how_)
rule('attack', 'The hooded figure ignores your feeble attack.', 'shadow', ops=FIGHT, p=20, instrument='*')
rule('give', "The hooded figure isn't interested in your gifts.", '*', p=170, context='shadow'); spoken('shadow', 'The hooded figure does not respond to your words.')
THRUSTS = ['A good parry! Your sword wounds the hooded figure!', t('A quick stroke catches'), t('The hooded figure is hit with a quick slash')]
PMISS = [t('Your move was not quick'), t('A quick stroke, but'), t('A good stroke'), t('A good slash'), t('You charge, but')]
SHITS = [t('The hooded figure catches'), t('You are wounded by'), t('Your quick reflexes')]
SMISS = [t('The hooded figure stabs'), t('You dodge'), t('The hooded figure tries'), t('The hooded figure thrusts')]
told = on('figure_told')
D('', [on('strike')], [roll('hit'), roll('deep'), roll('say', 60), setf('hits', False)])
for h_ in range(5): D('', [on('strike'), eq('p_hurt', h_), upto('hit', 60-10*h_)], [setf('hits')])
shallow = [on('strike'), on('hits'), upto('deep', 85)]; deep = [on('strike'), on('hits'), FL('deep', 'gt', 85)]
D(t('The hooded figure, fatally'), [*shallow, eq('s_hurt', 4)], [*VANISH, setf('strike', False)]); D(t('The hooded figure, fatally'), [*deep, eq('s_hurt', 4)], [*VANISH, setf('strike', False)])
for x_, w_, o_ in one_of(THRUSTS, shallow): D(x_, w_, [add('s_hurt', 1), setf('figure_told'), setf('strike', False)])
D(t('A sharp thrust'), [*deep, eq('s_hurt', 3)], [add('s_hurt', 1), setf('figure_told'), setf('strike', False)]); D(t('A sharp thrust'), deep, [add('s_hurt', 2), setf('figure_told'), setf('strike', False)])
for n_, s_ in enumerate(STATE): D('The figure'+s_, [told, eq('s_hurt', n_)], [setf('figure_told', False)])
D('Your opponent blocks your attack with its sword.', [on('strike'), eq('s_hurt', 4)], [setf('strike', False)])
for x_, w_, o_ in one_of(PMISS, [on('strike')]): D(x_, w_, [setf('strike', False)])
# It comes and it goes.
for r_ in SHADOWS: D('', [isin('shadow', r_), notin('player', r_)], [mv('shadow', None), *FREE])
D('', [in_shadow], [setf('stalk'), roll('steps'), roll('comes'), roll('way', 840), setf('appears', False)])
D('', [on('stalk'), on('shadow_gone')], [setf('stalk', False)])
D('', [on('stalk'), here_, off('fighting'), upto('steps', 30)], [*FIGHT, setf('stalk', False)]); D('', [on('stalk'), here_], [setf('stalk', False)])
D('You can hear quiet footsteps nearby.', [on('stalk'), upto('steps', 30)], [setf('stalk', False)])
D('', [on('stalk')], [setf('lit_here')]); D('', [on('stalk'), DARK], [setf('lit_here', False)])
D('', [on('stalk'), upto('comes', 30), upto('s_hurt', 1), on('lit_here')], [setf('appears')]); D('', [on('stalk')], [setf('stalk', False)])
COMES = 'Through the shadows, a cloaked and hooded figure appears before you, blocking the {flag:blocked}ern exit from the room and carrying a brightly glowing sword.'
for r_ in SHADOWS:
    ds_ = [d_.lower() for d_ in T[zil(r_)]['exits'] if d_.lower() in NAMES]
    for i_, d_ in enumerate(ds_): D('', [on('appears'), isin('player', r_), *between('way', 840*i_//len(ds_)+1, 840*(i_+1)//len(ds_))], [setf('blocked', NAMES[d_]), setf(f'blocked_{d_}')])
D(COMES, [on('appears')], [mv('shadow', '@anchor')])
D(t('From nowhere, the sword'), [on('appears'), stuck], [mv('sword', 'player')]); D('Your sword, glowing wildly, appears in your hand!', [on('appears'), notin('sword', 'player')], [mv('sword', 'player')])
D('', [on('appears'), off('point_shadow')], POINT('shadow')[1]); D('', [on('appears')], [setf('appears', False)])
# It answers blow with blow.
D('', [on('fighting'), any_of(on('shadow_gone'), *(both(isin('player', low(r_)), notin('shadow', low(r_))) for r_ in ROOMS if low(r_) not in SHADOWS), gone('shadow'))], [setf('fighting', False)])
D('Your sword, glowing wildly, leaps into your hand!', [on('fighting'), notin('sword', 'player')], [mv('sword', 'player')])
D('', [on('fighting')], [setf('riposte'), roll('hit'), roll('deep', 100), roll('say', 60), setf('hits', False)])
for h_ in range(4): D('', [on('riposte'), eq('s_hurt', h_), upto('hit', 60-10*h_)], [setf('hits')])
over = setf('riposte', False); light = [on('riposte'), on('hits'), upto('deep', 90)]
D(t('The hooded figure swings its sword'), [*light, eq('p_hurt', 4)], [over])
for x_, w_, o_ in one_of(SHITS, light): D(x_, w_, [add('p_hurt', 1), over])
D(t('In your wounded state'), [on('riposte'), on('hits'), FL('p_hurt', 'gte', 3)], [over, die]); D(t('A brilliant feint'), [on('riposte'), on('hits')], [add('p_hurt', 2), over])
D(t('The hooded figure attempts a thrust'), [on('riposte'), FL('s_hurt', 'gte', 3)], [over])
for x_, w_, o_ in one_of(SMISS, [on('riposte')]): D(x_, w_, [over])
D('', [on('riposte')], [over])
alarm('cure_in', ('', [], [setf('cured')])); D('', [on('cured'), FL('p_hurt', 'gt', 0)], [add('p_hurt', -1)]); D('', [on('cured'), FL('s_hurt', 'gt', 0), off('shadow_gone')], [add('s_hurt', -1)])
D('', [on('cured'), any_of(FL('p_hurt', 'gt', 0), both(FL('s_hurt', 'gt', 0), off('shadow_gone')))], [setf('cure_in', 10)]); D('', [on('cured')], [setf('cured', False)])
# What it wears.
FACE = t('You slowly remove the hood')
for i_, far_ in (('hood', 'You cannot get close enough to the hooded figure to remove the hood.'), ):
    worn_ = isin('hood', 'shadow')
    for v_ in ('take', 'put', 'wear'):
        rule(v_, far_, 'hood', [worn_], p=60); rule(v_, t('The hooded figure, though recovering'), 'hood', [worn_, eq('s_hurt', 3)], p=61)
        rule(v_, FACE, 'hood', [worn_, eq('s_hurt', 4)], [mv('hood', 'player'), mv('cloak', '@anchor'), chg('hood', 'hidden', True, False), chg('cloak', 'hidden', True, False), *VANISH], p=62)
rule('look under', t("The figure's hood casts"), 'hood', [isin('hood', 'shadow')], p=20); rule('look under', 'You cannot get close enough to look underneath the cloak.', 'cloak', [isin('cloak', 'shadow')], p=20)
for v_ in ('take', 'wear'): rule(v_, t('The cloak is fastened around'), 'cloak', [isin('cloak', 'shadow')], p=60)
for i_ in ('hood', 'cloak'): rule('@listed', '', i_, [isin(i_, 'shadow')], p=60)
DIAG = ['You are in perfect health.', t('You are wounded lightly'), t('You have a few wounds'), t('You are hurt quite badly'), t('You are very seriously')]
for n_, x_ in enumerate(DIAG): rule('diagnose', x_, '@none', [eq('p_hurt', n_)])
# The mist, the sand that swallows, and the sea.
rule('look in', "You can't make anything out through the mist.", 'mist', p=20); rule('smell', 'It smells vaguely salty.', 'mist', p=20)
for v_ in ('go through', 'jump', 'jump over'): rule(v_, t('You enter the quicksand'), 'quicksand', ops=[die], p=20)
rule('rub', "It's quicksand all right!", 'quicksand', p=20); rule('look in', "It's hard to tell what's in there.", 'quicksand', p=20)
SEA = t('You are at the shore of an amazing'); SHIP = t('An ancient Viking ship'); aboard = isin('viking_ship', 'flathead_ocean')
room('flathead_ocean', SEA); room('flathead_ocean', SEA+'\n'+SHIP, [aboard], 1); change('viking_ship', None, hidden=True)
beach = isin('player', 'flathead_ocean')
D('', [beach, off('ship_seen')], [roll('sail')]); D(t('Passing alongside the shore'), [beach, off('ship_seen'), upto('sail', 20)], [setf('ship_seen'), setf('ship_in', 3), mv('viking_ship', 'flathead_ocean')])
alarm('ship_in', (t('The boat sails silently'), [beach, aboard], [mv('viking_ship', None), setf('ship_gone')]), (t('The boat sails silently'), [beach], [setf('ship_gone')]), ('', [], [mv('viking_ship', None), setf('ship_gone')]))
rule('hello', 'Nothing happens yet.', 'sailor', p=210, location='flathead_ocean'); rule('hello', 'Nothing happens anymore.', 'sailor', [on('ship_gone')], p=211, location='flathead_ocean')
rule('hello', t('The seaman looks up'), 'sailor', [aboard], [mv('viking_ship', None), mv('vial', '@anchor')], p=212, location='flathead_ocean'); rule('examine', 'He looks like a sailor.', 'sailor', [aboard], p=212)
rule('@any', 'There is no ocean here.', 'ocean', [notin('player', 'flathead_ocean')], p=60)
objs.append(marker('surf', 'Flathead Ocean', None, 'water sea')); by['surf'] = objs[-1]
tick('', [beach, notin('surf', 'flathead_ocean')], [mv('surf', 'flathead_ocean')], 90)
SURF = 'You would be killed by the pounding surf!'
rule('swim', "Between the rocks and waves, you wouldn't last a minute!", '@none', p=5, location='flathead_ocean')
for sea_ in ('ocean', 'surf'):
    rule('drink', "I don't think that the {name} would agree with you.", sea_, p=62)
    for v_ in ('go through', 'board', 'swim'): rule(v_, SURF, sea_, p=62, location='flathead_ocean')
    for v_ in ('put', 'throw'): rule(v_, 'The {name} falls into the ocean and is lost forever.', '*', [held('@target')], [mv('*', None)], p=170, context=sea_, location='flathead_ocean')

# The vial and what cannot be seen in it.
full_ = isin('potion', 'vial'); change('potion', 'vial', portable=False)
rule('fill', "You can't seem to put anything in it.", 'vial', p=20)
DRUNK = t('You "drink" the contents'); unseen = [setf('unseen'), setf('visible_in', 4), mv('potion', None)]
open_vial = has('vial', 'reach_inside', True)
for v_, x_ in (('drink', 'potion'), ('drink from', 'vial')): rule(v_, DRUNK, x_, [full_], unseen, p=20)
SWEET = 'The vial (or something in it) smells sweet.'
rule('smell', SWEET, 'potion', p=20); rule('smell', SWEET, 'vial', [full_], p=20)
rule('shake', 'Nothing seems to come out, although the vial is lighter now.', 'vial', [full_, open_vial], [mv('potion', None)], p=20)
rule('open', 'The vial is open.', 'vial', p=20); rule('open', 'The vial is open.', 'vial', [has('vial', 'reach_inside', False)], [chg('vial', 'reach_inside', False, True)], p=21)
ODOR = 'The vial is open. '+t('There is a sweet odor'); rule('open', ODOR, 'vial', [full_], p=22); rule('open', ODOR, 'vial', [full_, has('vial', 'reach_inside', False)], [chg('vial', 'reach_inside', False, True)], p=23)
rule('examine', 'It is a small, transparent vial which is light and empty.', 'vial', p=20); rule('examine', 'It is a small, transparent vial which looks empty but is strangely heavy.', 'vial', [full_], p=21)
rule('examine', t("It feels like there's something inside"), 'potion', p=20)
for v_ in ('drop', 'take'): rule(v_, t('Nothing seems to come out, although the sweet'), 'potion', ops=[mv('potion', None)], p=60)
rule('pour', 'It spills onto the {said_context} and vanishes.', 'potion', ops=[mv('potion', None)], p=60, context='*'); rule('pour', 'It spills onto the {said_instrument} and vanishes.', 'potion', ops=[mv('potion', None)], p=60, instrument='*')
alarm('visible_in', (t('One of the stone figures'), [at('mrg', 'mrge', 'mrgw')], [setf('unseen', False), die]), ('', [], [setf('unseen', False)]))

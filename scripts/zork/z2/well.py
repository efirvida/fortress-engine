# ---- the carousel, the riddle, the well and what is above it: cakes, pool, robot
# The carousel sends one anywhere until it is fixed.
EIGHT = ['north', 'east', 'south', 'ne', 'se', 'sw', 'nw']
WHERE = {d.lower(): low(x['to']) for d, x in T['CAROUSEL-ROOM']['exits'].items()}
HAZE = "You're not sure which direction is which. This room is very disorienting.\n"
ways[:] = [w_ for w_ in ways if w_['from_anchor'] != 'carousel_room']
for d_, to_ in WHERE.items():
    way('carousel_room', d_, to_, shown='carousel_fixed', key='_fixed')
    if d_ != 'west': way('carousel_room', d_, to_, HAZE, shown='carousel_kind', key='_right')
    for i_, e_ in enumerate(EIGHT): way('carousel_room', d_, WHERE[e_], HAZE, shown=f'carousel_{e_}' if i_ else None, key=f'_{e_}') if i_ else None
    way('carousel_room', d_, WHERE['north'], HAZE, key='_north')
way('carousel_room', 'out', 'carousel_room', NOWAY, shown='carousel_fixed', key='_fixed')
for e_ in EIGHT[1:]: way('carousel_room', 'out', WHERE[e_], 'Feeling dizzy, you pick a direction at random.\n', shown=f'carousel_{e_}', key=f'_{e_}')
way('carousel_room', 'out', WHERE['north'], 'Feeling dizzy, you pick a direction at random.\n', key='_north')
turning = [isin('player', 'carousel_room'), off('carousel_fixed')]
tick('', turning, [roll('whirl', 7), roll('kindness'), *(setf(f'carousel_{e_}', False) for e_ in EIGHT), setf('carousel_kind', False)], -40)
for i_, e_ in enumerate(EIGHT): tick('', [*turning, eq('whirl', i_+1)], [setf(f'carousel_{e_}')], -41)
tick('', [*turning, FL('kindness', 'gt', 80)], [setf('carousel_kind')], -41)
ROUND = 'You are in a large circular room whose high ceiling is lost in gloom. Eight identical passages leave the room.'
room('carousel_room', ROUND, [on('carousel_fixed')], 1); room('carousel_room', ROUND+'\nA loud whirring sound comes from all around, and you feel sort of disoriented in here.')
rule('play', 'An amazingly offensive noise issues from the violin.', 'violin', p=20)
change('iron_box', None, position=0)
objs.append(marker('distance'))

# The riddle.
RIDDLE = 'This is a room which is bare on all sides. There is an exit down in the northwest corner of the room. To the east is a great {} door made of stone. Above the stone, the following words are written: "No man shall pass this door without solving this riddle:\n\nWhat is tall as a house,\nround as a cup,\nand all the king\'s horses\ncan\'t draw it up?"'
room('riddle_room', RIDDLE.format('closed')); room('riddle_room', RIDDLE.format('open'), [on('riddle_open')], 1)
objs.append(marker('answer', 'well', 'riddle_room', 'well')); by['answer'] = objs[-1]; by['answer']['components']['aliases'] = ['well', '"well"', '"a well"', '"well', 'well"']
THUNDER = 'There is a deafening clap of thunder and the stone door quietly swings open to reveal a passageway beyond.'
for v_ in ('answer', 'say'):
    for t_ in ('*', '@none', '@absent'): rule(v_, 'A hollow laugh seems to come from the stone door.', t_, [off('riddle_open')], p=60, location='riddle_room')
    rule(v_, THUNDER, 'answer', [off('riddle_open')], [setf('riddle_open'), add('score', 5)], p=62, location='riddle_room')
rule('@any', "You can't see any well here!", 'answer', p=1)
for v_, no_, yes_ in (('open', 'The door can only be opened by answering the riddle.', 'It is open!'), ('close', 'It is closed!', 'Not a chance. The door weighs many tons.')):
    rule(v_, no_, 'riddle_door', p=20); rule(v_, yes_, 'riddle_door', [on('riddle_open')], p=21)
rule('examine', 'Use the "Look" command.', 'riddle', p=20)

# Things made to be read.
WELLTOP = '       o  b  o\n    r             z\n f   M  A  G  I  C   z\n c    W  E   L  L    y\n    o             n\n       m  p  a'
WELLBOTTOM = '       o  b  o\n\n         A  G  I\n          E   L\n\n       m  p  a'
SWEETS = '       Frobozz Magic Candy Company\n         >>Special Assortment<<\n         Candied Grasshoppers\n            Chocolated Ants\n             Worms Glacee\n (By Appointment to His Majesty, Dimwit I)'
for v_ in ('examine', 'read'): rule(v_, WELLTOP, 'top_etchings', p=20); rule(v_, WELLBOTTOM, 'bottom_etchings', p=20); rule(v_, SWEETS, 'candy', p=20)
for v_ in ('eat', 'open'): rule(v_, 'Such rich food would probably not be good for you.', 'candy', p=20)

# In a vehicle: the bucket and, in its own file, the balloon.
IN_BUCKET = eq('seat', 'bucket'); IN_BASKET = eq('seat', 'balloon')
VEHICLES = {'bucket': ('wooden bucket', IN_BUCKET), 'balloon': ('basket', IN_BASKET)}
for i_, (v_, (name_, in_)) in enumerate(VEHICLES.items()):
    change(v_, reach_inside=True, opens=False)
    rule('@aboard', f', in the {name_}', 'eye', [in_], p=5+i_)
    ride_ = isin(v_, '@anchor')
    for b_ in ('board', 'climb on', 'climb in', 'go through'):
        rule(b_, f'You are now in the {name_}.', v_, [ride_, off('seat')], [setf('seat', v_)], p=20)
        for w_, (other_, there_) in VEHICLES.items(): rule(b_, f'You are already in the {other_}!', v_, [there_], p=21)
    for d_, t_ in (('disembark', '@none'), ('disembark', v_), ('stand', '@none'), ('drop', v_)):
        rule(d_, 'You are on your own feet again.', t_, [in_], [setf('seat', False)], p=22)
    rule('@scene', '', v_, [in_], p=60); rule('@vessel', '{inside:@fresh}\nThe '+name_+' contains:\n{inside:@listed|newest}', v_, [in_, any_of(*(isin(x_, v_) for x_ in LOOSE))], p=61)
    rule('@each take', '', '*', [has('@target', 'wanted', True), isin('@target', v_), in_], p=1+i_, context='@none')
    rule('launch', 'You can\'t launch that by saying "launch"!', v_, p=20)
rule('disembark', NOWAY, '@none', p=-5)

# The bucket goes up with water in it, and down without.
WATERS = ('water', 'salty_water')
change('water', None, portable=True); change('salty_water', None, portable=True)
GOING = "You can't go there in a wooden bucket."
rule('go', GOING, '@passage', [IN_BUCKET], p=40)
rule('burn', "The bucket is fireproof, and won't burn.", 'bucket', p=20, instrument='*'); rule('kick', 'If you insist.', 'bucket', ops=[die], p=20)
ride = lambda r: [mv('bucket', r), tp('player', r)]
CLIMBS = 'The bucket rises and comes to a stop.\n'; SINKS = 'The bucket descends and comes to a stop.\n'; DRIES = 'The last of the water evaporates, and the bucket descends.\n'
D(CLIMBS, [isin('water', 'bucket'), off('bucket_up'), IN_BUCKET], [setf('bucket_up'), setf('evaporated', False), *ride('well_top'), setf('bucket_in', 101)])
for text_, when_ in ((DRIES, [on('evaporated')]), (SINKS, [off('evaporated')])):
    D(text_, [on('bucket_up'), notin('water', 'bucket'), IN_BUCKET, *when_], [setf('bucket_up', False), setf('evaporated', False), *ride('well_bottom')])
alarm('bucket_in', ('', [isin('water', 'bucket')], [setf('evaporated'), mv('water', None)]))
rule('take', "You'll need to get in the bucket to reach it.", '*', [isin('@target', 'bucket'), off('seat')], p=48); rule('take', "You'll need to get in the bucket to reach it.", '*', [isin('@target', 'bucket'), off('seat')], p=48, context='bucket')
# Water, and the pot that holds it.
pot = held('teapot'); potless = empty('teapot'); GW = ('global_water', 'water')
change('teapot', opens=False, reach_inside=True)
FULLPOT = 'The teapot is now full of water.'; SLIPS = 'The water slips through your fingers.'; LEAKS = 'The water leaks out of the {said_context} and evaporates immediately.'
def puddle(who): return f"There is now a puddle in the bottom of the {VEHICLES[who][0]}."
inbucket = [IN_BUCKET]
for g_ in GW:
    from_ = [] if g_ == 'global_water' else []
    rule('take', SLIPS, g_, p=20); rule('take', "The teapot isn't currently empty.", g_, [pot], p=21); rule('take', FULLPOT, g_, [pot, potless], [mv('water', 'teapot')], p=22)
    rule('put', LEAKS, g_, ops=[mv('water', None)], p=60, context='*'); rule('put', "The teapot isn't currently empty.", g_, [pot], p=61, context='teapot'); rule('put', FULLPOT, g_, [pot, potless], [mv('water', 'teapot')], p=62, context='teapot')
    rule('fill', "The teapot isn't currently empty.", 'teapot', [pot], p=21, instrument=g_); rule('fill', FULLPOT, 'teapot', [pot, potless], [mv('water', 'teapot')], p=22, instrument=g_)
    rule('drink', 'Thank you very much. I was rather thirsty (from all this talking, probably).', g_, p=20)
    rule('throw', 'The water splashes on the walls and evaporates.', g_, ops=[mv('water', None)], p=20); rule('throw', 'The water splashes on the walls and evaporates.', g_, ops=[mv('water', None)], p=20, context='*')
    for v_ in ('drop', 'pour', 'give'):
        spill_ = 'The water spills to the floor and evaporates.'
        for c_ in ('@none', '*'):
            rule(v_, spill_, g_, ops=[mv('water', None)], p=20, context=c_)
            rule(v_, puddle('bucket'), g_, [IN_BUCKET], [mv('water', 'bucket')], p=22, context=c_); rule(v_, puddle('balloon'), g_, [IN_BASKET], [mv('water', 'balloon')], p=22, context=c_)
            rule(v_, "You don't have any water.", g_, [notin('water', 'teapot')], p=23, context=c_)
SWIFT = 'The bucket swiftly rises up, and is gone.'
for v_ in ('put', 'pour', 'drop', 'give'):
    away_ = [mv('water', 'bucket'), mv('bucket', 'well_top'), setf('bucket_up'), setf('bucket_in', 101)]
    rule(v_, puddle('bucket'), 'water', [isin('water', 'teapot')], [mv('water', 'bucket')], p=64, context='bucket')
    rule(v_, SWIFT, 'water', [isin('water', 'teapot'), isin('bucket', 'well_bottom'), off('seat')], away_, p=65, context='bucket')
rule('pour', "You can't pour that.", '*', p=-5); rule('pour', "You can't pour that.", '*', p=-5, context='*')
rule('fill', 'There is nothing to fill it with.', '*', p=-4); rule('fill', "You may know how to do that, but I don't.", '*', p=-4, instrument='*')
has_water = has('@anchor', 'has_global_water', True)
rule('fill', FULLPOT, 'teapot', [pot, potless, has_water], [mv('water', 'teapot')], p=20); rule('fill', "The teapot isn't currently empty.", 'teapot', [pot, has_water], p=19); rule('fill', SLIPS, 'teapot', [has_water], p=18)
for v_ in ('swim', 'board'): rule(v_, "Swimming isn't usually allowed in the dungeon.", 'global_water', p=20)
rule('go through', "Swimming isn't usually allowed in the dungeon.", 'global_water', p=20); rule('swim', "Swimming isn't usually allowed in the .", '@none', [has_water], p=5)
change('global_water', hidden=True)
# The well, from above.
tossed = [held('@target')]
for v_ in ('throw', 'put', 'drop'): rule(v_, 'The {name} is now sitting at the bottom of the well.', '*', tossed, [mv('*', 'well_bottom')], p=50, context='well')
for v_ in ('climb up', 'climb down', 'climb'): rule(v_, "You can't climb the well.", 'well', p=20)
WISHES = 'No one is listening.'; COINGOES = 'A whispering voice replies: "Water makes the bucket go." Unfortunately, wishing makes the coin go....'
for v_, t_ in (('make', 'wish'), ('wish', '@none')): rule(v_, WISHES, t_, p=20); rule(v_, COINGOES, t_, [isin('coin', 'well_bottom')], [mv('coin', None)], p=21, location='well_bottom')

# Wonderland.  Whatever stays in the tea room when one shrinks waits beside the posts, enormous.
SMALL = ('tea_room', 'posts_room', 'pool_room'); SAFE_CAKE = (*SMALL, 'machine_room', 'magnet_room', 'cage_room', 'well_top', 'in_cage')
CAKES = {'eat_me_cake': None, 'blue_icing': 'Enlarge', 'orange_icing': 'Explode', 'red_icing': 'Evaporate'}
change('candy', None); change('pool', opens=False)
hides = ('robot', 'alice_table')
SHRINK = 'Suddenly, the room appears to have become very large (although everything you are carrying seems to be its normal size).\n'
leave = [mv('eat_me_cake', None), setf('small'), mv('alice_table', 'void'), mv('eye', None), tp('player', 'posts_room')]
for with_, more_, p_ in (([], [], 30), ([isin('robot', 'tea_room')], [mv('robot', 'void')], 31)):
    rule('eat', SHRINK, 'eat_me_cake', with_, [*more_, *leave], p=p_, location='tea_room')
GROW = 'The room around you seems to be getting smaller.\n'
rule('eat', GROW, 'blue_icing', ops=[mv('blue_icing', None), setf('grown'), mv('eye', None), mv('alice_table', 'tea_room'), tp('player', 'tea_room')], p=30, location='posts_room')
for t_ in LOOSE:
    tick('', [on('small'), isin(t_, 'tea_room')], [mv(t_, 'posts_room')], 89); tick('', [on('grown'), isin(t_, 'posts_room')], [mv(t_, 'tea_room')], 89)
tick('', [on('grown'), isin('robot', 'void')], [mv('robot', 'tea_room')], 88.9); tick('', [on('small')], [setf('small', False)], 88.8); tick('', [on('grown')], [setf('grown', False)], 88.8)
tick('', [isin('player', 'posts_room'), off('dying')], [setf('tiny')], 88.7)
for t_ in LOOSE:
    tick('', [isin('player', 'posts_room'), isin(t_, 'player')], [setf(f'own_{t_}')], -50); tick('', [isin(t_, 'posts_room'), notin('player', 'posts_room'), notin('player', 'pool_room')], [setf(f'own_{t_}', False)], -50)
    rule('take', 'The {name} is now much larger than you are. You have no hope of taking it.', t_, [isin(t_, 'posts_room'), off(f'own_{t_}')], p=60, location='posts_room')
for r_ in ('tea_room', 'pool_room'):
    rule('eat', GROW+'\nThe room seems to have become too small to hold you. The walls are not as compressible as your body, which is demolished.', 'blue_icing', ops=[mv('blue_icing', None), die], p=30, location=r_)
RUBBLE = 'You have been blasted to smithereens (wherever they are).'
for r_ in SMALL:
    for v_ in ('eat',): rule(v_, RUBBLE, 'orange_icing', ops=[mv('orange_icing', None), setf(f'rubble_{r_}'), die], p=30, location=r_); rule(v_, 'That was delicious, but your dying memory is of feeling horribly dehydrated and thirsty.', 'red_icing', ops=[mv('red_icing', None), die], p=30, location=r_)
    for v_ in ('throw', 'put'):
        rule(v_, RUBBLE, 'orange_icing', [held('orange_icing')], [mv('orange_icing', None), setf(f'rubble_{r_}'), die], p=70, location=r_); rule(v_, RUBBLE, 'orange_icing', [held('orange_icing')], [mv('orange_icing', None), setf(f'rubble_{r_}'), die], p=70, location=r_, context='*')
for v_ in ('throw', 'put'):
    rule(v_, 'The cake sinks majestically into the pool.', 'blue_icing', [held('blue_icing')], [mv('blue_icing', None)], p=50, context='pool')
    rule(v_, 'Most of the pool evaporates, revealing a (slightly damp but still valuable) package of rare candies. The red cake must be pretty strong stuff, since it remains intact!', 'red_icing', [held('red_icing')], [mv('red_icing', '@anchor'), mv('pool', None), mv('candy', 'pool_room')], p=50, context='pool')
for t_, says_ in CAKES.items():
    if says_:
        rule('read', 'The first letter is a capital E. The rest is too small to read.', t_, p=30)
        rule('read', 'The cake is much too tall now for you to read the lettering.', t_, [isin(t_, 'posts_room'), off(f'own_{t_}')], p=33, location='posts_room')
        rule('read', "You can't see through that!", t_, p=31, instrument='*'); rule('read', f'The letters, now visible, say "{says_}".', t_, p=32, instrument='flask')
    # In the hand first.
    for r_ in [q_ for q_ in rules if q_['clique'].get('target') == t_ and q_['clique']['verb'] in ('eat', 'read') and 30 <= q_['priority'] < 33 and 'instrument' not in q_['clique']]:
        c_ = {k_: v_ for k_, v_ in r_['clique'].items() if k_ == 'location'}
        rule(r_['clique']['verb'], '(Taken)\n'+r_['output'], t_, [notin(t_, 'player'), *r_.get('when', [])], r_.get('operators') or [mv(t_, 'player')], p=r_['priority']+10, **c_)
    # Away from Wonderland they do not last.
    tick('', [held(t_), *(notin('player', r_) for r_ in SAFE_CAKE)], [setf('stale')], 39)
    for v_ in ('eat', 'read', 'examine', 'drop', 'throw', 'put', 'give', 'smell', 'rub', 'shake'):
        for r_ in ('*',): rule(v_, 'The {name} has crumbled to dust.', t_, [on('stale'), *(notin('player', q_) for q_ in SAFE_CAKE)], [mv(t_, None)], p=80)
rule('drink', 'The water is extremely salty.', 'pool', p=20); rule('look under', "You'd probably have to enter the pool to see what's below the surface.", 'pool', p=20)
for v_ in ('go through', 'swim', 'board'): rule(v_, 'You enter the pool, thrash around for a good while, and then drown. Sad, but true.', 'pool', ops=[die], p=20)
rule('plug', 'The leak is too high above you to reach.', 'leak', p=20); rule('plug', 'The leak is too high above you to reach.', 'leak', p=20, instrument='*')
# The flask.
VAPORS = "As you pass out, you realize that the vapors from the flask's contents are fatal."
MAGNIFIES = 'The flask distorts and magnifies the {name}, showing details not noticed earlier.'
rule('examine', MAGNIFIES, '*', p=20, instrument='flask')
for t_, says_ in CAKES.items():
    if says_: rule('examine', MAGNIFIES+f'\nThe letters, now visible, say "{says_}".', t_, p=21, instrument='flask')
rule('look in', 'You notice that objects behind the flask appear to be magnified. You might try looking at something through the flask.', 'flask', p=20)
change('flask', opens=False)
rule('open', VAPORS, 'flask', ops=[setf('poisoned'), die], p=20)
bold('break', 'The flask breaks into pieces.\n'+VAPORS, 'flask', (), [mv('flask', None), die], p=20)
rule('throw', 'The flask breaks into pieces.\n'+VAPORS, 'flask', [held('flask')], [mv('flask', None), die], p=60); rule('throw', 'The flask breaks into pieces.\n'+VAPORS, 'flask', [held('flask')], [mv('flask', None), die], p=60, context='*')
BLOCKED = {'vapors': 'Noxious vapors prevent your entry.', 'rubble': 'The entrance is blocked by sticky orange rubble. Probably some careless adventurer was playing with blasting cakes.', 'debris': 'The way is blocked by debris from an explosion.', 'gas': 'You are stopped by a cloud of poisonous gas.', 'fallen': 'The ledge has collapsed and cannot be landed on.'}
for r_ in map(low, ROOMS): tick('', [on('poisoned'), isin('player', r_)], [setf(f'vapors_{r_}'), setf('poisoned', False)], 85)

# The low room, the buttons and the robot.
LOWWAYS = ['north', 'south', 'west', 'ne', 'nw', 'sw', 'se', 'east', 'out']
for d_ in LOWWAYS:
    way('magnet_room', d_, 'machine_room', 'You cannot get your bearings...\n', shown='bearings_east', key='_lost'); way('magnet_room', d_, 'tea_room', 'You cannot get your bearings...\n', shown='bearings_se', key='_lost2')
    to_ = {'east': 'machine_room', 'se': 'tea_room', 'out': 'tea_room'}.get(d_); way('magnet_room', d_, to_, key='_plain') if to_ else None
tick('', [], [setf('bearings_east', False), setf('bearings_se', False), roll('bearing')], -42)
tick('', [on('carousel_fixed'), upto('bearing', 50)], [setf('bearings_east')], -42.1); tick('', [on('carousel_fixed'), FL('bearing', 'gt', 50)], [setf('bearings_se')], -42.1)
into = [isin('player', 'magnet_room'), CAME, on('carousel_fixed')]
TAA = 'According to Prof. TAA of GUE Tech, the '
tick(TAA+"rapidly changing magnetic fields in the room are intense enough to electrocute you. I really don't know, but in any event, something just killed you.", [*into, on('carousel_fast')], [die], 60)
tick('As you enter, your compass starts spinning wildly.\nWhat compass, you ask? The one which allows you to specify compass directions for movement.', [*into, off('compass_told'), off('carousel_fast')], [setf('compass_told'), setf('compass_just')], 60)
tick('As you enter, your compass starts spinning wildly.', [*into, on('compass_told'), off('compass_just'), off('carousel_fast')], p=59); tick('', [on('compass_just')], [setf('compass_just', False)], 58)
BUTTONS = ('square_button', 'round_button', 'triangular_button'); NOTHING = 'Nothing seems to happen.'
for b_ in BUTTONS: rule('push', 'There is a giant spark and you are fried to a crisp.', b_, ops=[die], p=20)
WHIRR = [('"Whirr, buzz, click!"\n', 0), ('"Buzz, click, whirr!"\n', 1)]
def robot(verb, text, target=None, when=(), ops=(), p=20, **k):
    """The robot does it, with one of its two noises first."""
    for noise_, i_ in WHIRR: rule(verb, noise_+text, target, [*when, *([FL('quip', 'gt', 48)] if i_ else [])], ops, p=p+i_, who='robot', **k)
def robot_says(verb, text, target=None, when=(), ops=(), p=20, **k): rule(verb, text, target, when, ops, p=p, who='robot', **k)
for v_ in sorted(VERBS): robot_says(v_, 'The robot seems confused. "I don\'t see any {said_target} here!"', '@absent', p=2)
robot_says('@any', '"My programming is insufficient to allow me to perform that task."', p=1)
robot_says('follow', '"My memory circuits are not that advanced. I can move as directed, though."', '*', p=5); robot_says('follow', '"My memory circuits are not that advanced. I can move as directed, though."', '@none', p=5); robot_says('follow', '"My memory circuits are not that advanced. I can move as directed, though."', '@absent', p=5); robot_says('follow', '"My memory circuits are not that advanced. I can move as directed, though."', 'me', p=5)
for v_ in ('eat', 'drink'): robot_says(v_, '"I am sorry but that is difficult for a being with no mouth."', '*', p=5)
for v_ in ('read', 'examine'): robot_says(v_, '"My vision is not sufficiently acute to do that."', p=4)
for v_ in ('drop', 'put', 'throw'):
    for c_ in ({}, {'context': '*'}): robot_says(v_, '"Click! I don\'t have that. Buzz! Whirr!"', '*', p=5, **c_)
robot_says('drop', '"Whirr, buzz, click!"\nDropped.', '*', [isin('@target', 'robot')], [mv('*', '@anchor')], p=8)
robot_says('put', '"Whirr, buzz, click!"\nDone.', '*', [isin('@target', 'robot'), has('@context', 'reach_inside', True)], [mv('*', '@context')], p=8, context='*')
robot_says('throw', '"Whirr, buzz, click!"\nThrown.', '*', [isin('@target', 'robot')], [mv('*', '@anchor')], p=8, context='*')
robot('take', 'Taken.', '*', [has('@target', 'takeable', True)], [mv('*', '@subject')], p=8); robot('take', YUKS[0], '*', p=6); robot('push', 'Pushing the {name} doesn\'t seem to work.', '*', p=6); robot('turn', "Your bare hands don't appear to be enough.", '*', p=6)
for a_ in (*ACTORS, 'me'): robot_says('take', '"My programming is insufficient to allow me to perform that task."', a_, p=9)
robot('go', 'The robot leaves the room.', '@passage', ops=[tp('@subject', '@passage')], p=8, refusal=NOWAY); robot('go', NOWAY, '@absent', p=8)
for noise_, i_ in WHIRR:
    q_ = [FL('quip', 'gt', 48)] if i_ else []
    for text_, when_, ops_ in ((NOTHING, [on('carousel_fast')], []), ('The whirring increases in intensity.', [off('carousel_fast')], [setf('carousel_fast')])): rule('push', noise_+text_, 'square_button', [*q_, *when_], ops_, p=20+i_, who='robot')
    for text_, when_, ops_ in ((NOTHING, [off('carousel_fast')], []), ('The whirring decreases in intensity.', [on('carousel_fast')], [setf('carousel_fast', False)])): rule('push', noise_+text_, 'round_button', [*q_, *when_], ops_, p=20+i_, who='robot')
    for fixed_ in (True, False):
        flip_ = [off('carousel_fixed') if fixed_ else on('carousel_fixed')]; set_ = [setf('carousel_fixed', fixed_)]; THUMP = 'A dull thump is heard in the distance.'
        rule('push', noise_+THUMP, 'triangular_button', [*q_, *flip_, off('box_shown')], [*set_, setf('box_shown'), setf('box_left'), mv('iron_box', 'carousel_room'), setf('forget_carousel')], p=22+i_, who='robot')
        rule('push', noise_+THUMP, 'triangular_button', [*q_, *flip_, isin('iron_box', 'carousel_room')], [*set_, setf('box_shown', False), mv('iron_box', None)], p=20+i_, who='robot')
        rule('push', noise_+'Click.', 'triangular_button', [*q_, *flip_, on('box_shown'), notin('iron_box', 'carousel_room')], set_, p=20+i_, who='robot')
tick('', [on('forget_carousel'), has('carousel_room', 'seen', True)], [chg('carousel_room', 'seen', True, False)], 79); tick('', [on('forget_carousel')], [setf('forget_carousel', False)], 78)
FRIES = '\n****  The robot has died  ****\n'
tick(TAA+"magnetic fields in the room are intense enough to fry the delicate innards of the robot. I really don't know, but in any event, smoke pours from its ears and it has stopped moving."+FRIES, [isin('robot', 'magnet_room'), on('robot_out'), on('carousel_fixed'), on('carousel_fast')], [mv('robot', None)], 59)
tick('', [notin('robot', 'magnet_room')], [setf('robot_out')], -50); tick('', [isin('robot', 'magnet_room')], [setf('robot_out', False)], -50)
for v_ in ('open', 'look in', 'close'): rule(v_, "There's no access panel or door on the robot.", 'robot', p=20)
rule('give', 'The robot gladly takes the {name} and nods his head-like appendage in thanks.', '*', [held('@target')], [mv('*', 'robot')], p=20, context='robot')
SHODDY = 'The robot falls to the ground and (being of shoddy construction) disintegrates before your eyes.'
bold('break', SHODDY, 'robot', (), [mv('robot', None)], p=20); rule('throw', SHODDY, '*', [held('@target')], [mv('robot', None)], p=20, context='robot'); rule('throw', '(at the robot)\n'+SHODDY, '*', [held('@target'), isin('robot', '@anchor')], [mv('robot', None)], p=30, context='@none')
rule('@scene', '{here}\nThe robot is holding:\n{inside:@listed|newest}', 'robot', p=10); rule('@scene', '{here}', 'robot', [empty('robot')], p=11)
change('robot', opens=False, reach_inside=True)

# The cage.
change('cage', None); solved = on('cage_solved'); trapped = isin('player', 'in_cage')
FALLS = 'As you reach for the sphere, a solid steel cage falls from the ceiling to entrap you. To make matters worse, poisonous gas starts coming into the room.\n'
RESCUE = 'The cage shakes and is hurled across the room. It\'s hard to say, but the robot appears to be smiling.\n'
for v_ in ('take', 'move'):
    for with_, more_, p_ in (([], [], 60), ([isin('robot', 'cage_room')], [mv('robot', 'in_cage'), chg('robot', 'hidden', False, True)], 61)):
        rule(v_, FALLS, 'palantir_1', [off('cage_solved'), isin('palantir_1', 'cage_room'), *with_], [*more_, mv('cage', 'in_cage'), chg('cage', 'hidden', False, True), setf('sphere_in', 6), tp('player', 'in_cage')], p=p_, location='cage_room')
    robot_says(v_, 'As the robot reaches for the sphere, a solid steel cage falls from the ceiling, trapping him. You can faintly hear his last words: "Whirr, buzz, click!" A cloud of smoke rising from beneath the cage confirms your fears about the fate of your brave mechanical friend.'+FRIES, 'palantir_1', [off('cage_solved')], [mv('robot', None), mv('palantir_1', None), mv('cage', 'cage_room')], p=60)
    for t_ in ('cage',): robot_says(v_, RESCUE, t_, [trapped], [setf('sphere_in', 0), setf('cage_solved'), chg('robot', 'hidden', True, False), mv('robot', None), mv('cage', None), setf('rescued'), tp('player', 'cage_room')], p=61)
robot_says('raise', RESCUE, 'cage', [trapped], [setf('sphere_in', 0), setf('cage_solved'), chg('robot', 'hidden', True, False), mv('robot', None), mv('cage', None), setf('rescued'), tp('player', 'cage_room')], p=61)
change('robot', hidden=False); change('cage', hidden=False); rule('@scene', '', 'robot', [has('robot', 'hidden', True)], p=12)
tick('', [on('rescued')], [setf('rescued', False), mv('mangled_cage', 'cage_room'), mv('robot', 'cage_room')], 42)
alarm('sphere_in', ('Time passes...and you die from some obscure poisoning.', [at('cage_room', 'in_cage')], [setf('gas_cage_room'), mv('palantir_1', None), die]))
rule('knock', "Nobody's home.", 'riddle_door', p=20)

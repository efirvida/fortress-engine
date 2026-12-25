# ---- the oddly-angled rooms, which are a baseball diamond: first, second, third and home
EVEN = {'diamond_2': 'diamond_4', 'diamond_4': 'diamond_8', 'diamond_8': 'diamond_6', 'diamond_6': 'diamond_2'}; ODD = [f'diamond_{n}' for n in (1, 3, 5, 7, 9)]
PITCH = ('se', 'ne', 'nw', 'sw'); ANYWHERE = ('north', 'south', 'east', 'west', 'ne', 'nw', 'se', 'sw', 'up', 'down', 'in', 'out')
solved = on('diamond_solved'); unsolved = off('diamond_solved')
real = {}
for w_ in ways:
    if w_['from_anchor'].startswith('diamond_'): real[w_['from_anchor'], w_['passage_name']] = w_['to_anchor']
ways[:] = [w_ for w_ in ways if not w_['from_anchor'].startswith('diamond_')]
objs.append(marker('adrift'))  # neither here nor there: where one is while the maze decides
way('diamond_5', 'up', 'stairway_top')
for r_ in (*EVEN, *ODD):
    for d_ in ANYWHERE:
        if (r_, d_) == ('diamond_5', 'up'): continue
        if (r_, d_) in real: way(r_, d_, real[r_, d_], shown='diamond_solved', key='_solved')
        else: way(r_, d_, r_, NOWAY, shown='diamond_solved', key='_solved')
        if r_ in EVEN and d_ in PITCH: way(r_, d_, EVEN[r_], shown=f'base_{PITCH.index(d_)+1}', key='_run')
        way(r_, d_, 'adrift')
LOSTWAY = 'There is no way to go in that direction.'
BASES = ('first', 'first', 'first', 'second', 'third', 'home')
adrift = [isin('player', 'adrift')]; from_even = any_of(*(eq('maze_from', r_) for r_ in EVEN))
order = Clock(94)
order('', adrift, [roll('maze'), roll('maze_even', 4), roll('maze_odd', 5), setf('maze_lost', False)])
order('', [*adrift, from_even], [setf('maze_lost')])
for r_ in ODD: order(LOSTWAY, [*adrift, eq('maze_from', r_), upto('maze', 33)], [setf('diamond_count', 0), tp('player', r_)])
order('', [*adrift, off('maze_lost')], [setf('diamond_count', 0)])
order('', [*adrift, off('maze_lost'), upto('maze', 50)], [setf('maze_lost')])
order('', [*adrift, off('maze_lost')], [setf('diamond_count', 1), setf('maze_step')])
order('', [on('maze_lost')], [add('diamond_moves', 1)])
for n_, b_ in enumerate(BASES): order(f'As you thrash about in the maze, the mirthful voice of the Wizard taunts you: "Fool! You\'ll never get past {b_} base at this rate!"', [on('maze_lost'), eq('diamond_moves', 20), eq('diamond_base', n_)])
for i_, r_ in enumerate(ODD): order('', [*adrift, on('maze_lost'), eq('maze_odd', i_+1)], [tp('player', r_)])
order('', [on('maze_lost')], [setf('maze_lost', False)])
for i_, r_ in enumerate(EVEN):
    order('', [*adrift, eq('maze_even', i_+1), off('bat_shown')], [setf('bat_shown'), mv('bat', r_)]); order('', [*adrift, eq('maze_even', i_+1)], [tp('player', r_)])
for r_, to_ in EVEN.items(): order('', [isin('player', to_), eq('maze_from', r_), unsolved, off('maze_step')], [add('diamond_count', 1), setf('maze_step')])
for n_ in range(1, 6): order('', [on('maze_step'), eq('diamond_count', n_), FL('diamond_base', 'lt', n_)], [setf('diamond_base', n_), setf('diamond_moves', 0)])
order('You hear a strange rusty squeal echoing in the distance.', [on('maze_step'), eq('diamond_count', 5), unsolved], [setf('diamond_solved'), add('score', 5), setf('maze_opened')])
order('', [on('maze_step')], [setf('maze_step', False)])
order('', [on('maze_opened'), has('diamond_5', 'seen', True)], [chg('diamond_5', 'seen', True, False)]); order('', [on('maze_opened')], [setf('maze_opened', False)])
change('bat', None)
tick('', [], [setf('maze_from', False), *(setf(f'base_{n_}', False) for n_ in (1, 2, 3, 4))], -50)
for r_ in (*EVEN, *ODD): tick('', [isin('player', r_), unsolved], [setf('maze_from', r_)], -51)
for n_ in (1, 2, 3, 4): tick('', [eq('diamond_count', n_), unsolved], [setf(f'base_{n_}')], -51)
# The window in the floor tells how far one has got.
ANGLES = 'This is a room with oddly angled walls and passages in all directions. The walls are made of some glassy substance.\n'
PANE = 'On the floor is a very small diamond shaped window which is '
glows = [(PANE+t_+'.', [eq('diamond_count', n_)], 1) for n_, t_ in enumerate(('dark', 'flickering dimly', 'dimly glowing', 'glowing', 'glowing brightly'))]+[(PANE+'glowing serenely.', [solved], 2)]
for t_, when_, p_ in glows:
    for r_ in (*EVEN, *ODD):
        if r_ != 'diamond_5': room(r_, ANGLES+t_, when_, p_)
    for v_ in ('examine', 'look in'): rule(v_, t_, 'dwindow', when_, p=20+p_)
    rule('@flash', '\n'+t_, 'dwindow', when_, p=20+p_)
room('diamond_5', ANGLES+'A marble stairway leads upward.'); room('diamond_5', ANGLES+'A marble stairway leads upward. The floor has swung down at the end of the stairway to reveal a secret passage leading down into unrelieved darkness.', [solved], 1)
rule('take', 'The window is an integral part of the floor.', 'dwindow', p=200); bold('break', 'The window is diamond-hard and cannot be broken.', 'dwindow', p=200)

# ---- the menhir
QUARRY = 'This is a large room which was evidently used once as a quarry. Many large limestone chunks lie helter-skelter around the room. Some are rough-hewn and unworked, others smooth and well-finished. One side of the room appears to have been used to quarry building blocks, the other to produce menhirs (standing stones). Obvious passages lead north and south.'
STANDS = {1: 'There is a huge menhir lying on the floor near a southwest passage.', 2: 'A dark opening leads southwest.', 3: 'There is a huge menhir here.'}
LEANS = 'One particularly large menhir, at least twenty feet tall and eight feet thick, is leaning against the wall blocking a dark opening leading southwest. On this side of the menhir is carved an ornate letter "F".'
room('menhir_room', QUARRY+'\n'+LEANS); rule('@flash', '', 'menhir', p=20)
for n_, t_ in STANDS.items(): room('menhir_room', QUARRY+'\n'+t_, [eq('menhir_position', n_)], 1); rule('@flash', '\n'+t_, 'menhir', [eq('menhir_position', n_)], p=21, location='menhir_room')
objs.append(obj('MENHIR', at=None)) if 'menhir' not in {o_['entity_id'] for o_ in objs} else None
by['menhir'] = next(o_ for o_ in objs if o_['entity_id'] == 'menhir')
for r_ in ('menhir_room', 'kennel'): tick('', [isin('player', r_), notin('menhir', r_), notin('menhir', 'void')], [mv('menhir', r_)], 90)
GAP = 'The gap between the menhir and the wall is very narrow, but it is clear that there is a sizeable room in there. Your light only reveals a part of the far wall.'
for v_ in ('look under', 'look behind'): rule(v_, GAP, 'menhir', p=20); rule(v_, 'Behind the menhir is some air and then a wall.', 'menhir', [on('menhir_position')], p=21)
for v_ in ("take", "move", "turn", "pull"): bold(v_, "The menhir weighs many tons and is eight feet wide. You can't even get a grip on it, much less move it.", 'menhir', p=20)
rule('read', '"F"', 'menhir', p=20); rule('examine', 'It is nicely finished, and the letter "F" on it is particularly well carved.', 'menhir', p=20)

# ---- Cerberus
C_ = 'cerberus'; leashed = on('cerberus_leashed')
change(C_, opens=False, reach_inside=False)
spoken(C_, '"Grrrr!"', p=30); spoken(C_, '"Arf! Arf! Arf!"', [leashed], p=31)
for v_ in ('attack', 'break'):
    bold(v_, 'The dog-thing snaps at you viciously, and succeeds. Your head, it seems, is only a small mouthful for the poor animal, who is just as hungry afterward.', C_, (), [die], p=30); bold(v_, 'The maddened dog-thing snaps viciously at you.', C_, [FL('quip', 'gt', 30)], p=31)
    bold(v_, 'With a quiet bark of disappointment, the creature expires. Its six eyes look at you reproachfully. As it dies, it collapses into a small pile of dust which blows away into nothing.', C_, [leashed], [mv(C_, None), mv('collar', None)], p=32)
rule('put', 'The creature whines happily, then the center head licks your face (which is roughly like experiencing a sandpaper washcloth). The other two heads look about, as though the monster felt a sudden need to find a pair of slippers somewhere. Its huge tail wags enthusiastically, knocking small rocks around and almost blowing you over from the breeze it creates.', 'collar', [held('collar')], [mv('collar', 'cerberus_room'), setf('cerberus_leashed')], p=170, context=C_)
rule('@any', 'The three-headed dog snaps at you viciously!', C_, [off('cerberus_leashed')], p=12); rule('rub', 'The dog is now insanely happy, slobbering all over the place and whining with uncontained doggish joy.', C_, [leashed], p=30)
rule('@scene', 'An insipidly grinning three-headed dog is wagging its tail here. It is wearing a huge dog collar.', C_, [leashed], p=20); rule('@scene', '', 'collar', [leashed], p=20); rule('@fresh', '', 'collar', [leashed], p=20)
rule('take', "That wasn't such a good idea. The creature was enjoying being your pet. As you unfasten the collar, the disappointed monster hound begins to growl, and then its three fang-crammed mouths rend you into little doggy biscuits.", 'collar', [leashed], [die], p=60)
for d_ in ('go through',): rule(d_, 'The huge dog snaps nastily at you.', 'tomb', [off('cerberus_leashed')], p=20); rule(d_, '', 'tomb', [leashed], [tp('player', 'crypt_anteroom')], p=21)

# ---- the crypt of the Flatheads, and the way down
def said_open(flag): return (('closed.', [], 0), ('open.', [on(flag)], 1))
for t_, when_, p_ in said_open('crypt_open'):
    room('crypt_anteroom', f'The anteroom is large and empty. Marble bas reliefs depict the stirring times and afterlife of the Flatheads (the latter a bit optimistically). The exit is to the west. A huge marble door stands to the south. The door is {t_} Above the door is the cryptic inscription: "Feel Free".', when_, p_)
    HEADS = f'The room contains the earthly remains of the mighty Flatheads, twelve somewhat flat heads mounted securely on poles. While the room might be expected to contain funerary urns or other evidence of the ritual practices of the ancient Zorkers, it is empty of all such objects. There is writing carved on the crypt. The only apparent exit is to the north through the door to the anteroom. The door is {t_}'
    room('crypt_room', HEADS, when_, p_); room('crypt_room', HEADS+'\nLooking closely at the south wall, you can see the dim outline of a secret door labelled with the letter "F".', [*when_, on('dim_seen')], p_+2)
SHINES = 'It is dark, but on the south wall is a faint outline of a rectangle, as though light were shining around a doorway. You can also make out a faintly glowing letter in the center of this area. It might be an "F".'
in_crypt = isin('player', 'crypt_room'); room('crypt_room', SHINES, [off('crypt_lit')], 9)
for r_ in rooms:
    if r_['entity_id'] == 'crypt_room': r_['components'].pop('dark', None); r_['components']['dim'] = False
tick('', [in_crypt], [setf('was_crypt_lit', False)], 97.5); tick('', [in_crypt, on('crypt_lit')], [setf('was_crypt_lit')], 97.4)
tick('', [in_crypt], [setf('crypt_lit', False)], 97.3)
for l_ in ('lamp', 'match'): tick('', [in_crypt, near(l_), lit(l_)], [setf('crypt_lit')], 97.2)
tick(SHINES, [in_crypt, on('was_crypt_lit'), off('crypt_lit'), notin('player', 'void')], p=39); tick('', [in_crypt, off('crypt_lit'), off('dim_seen')], [setf('dim_seen')], 38.9)
tick('', [notin('player', 'crypt_room')], [setf('crypt_lit')], 97.1)
objs.append(obj('DIM-DOOR', at=None)) if 'dim_door' not in {o_['entity_id'] for o_ in objs} else None
tick('', [on('dim_seen'), gone('dim_door')], [mv('dim_door', 'crypt_room')], 38.8)
rule('knock', 'A hollow echo responds.', 'dim_door', p=20); door('dim_door', 'dim_door_flag', 'The secret door opens noiselessly.', 'The secret door closes noiselessly.')
door('crypt_door', 'crypt_open', 'The crypt door squeaks open.', 'The crypt door squeaks closed.')
rule('go through', '', 'crypt_door', [on('crypt_open')], [tp('player', 'crypt_room')], p=20, location='crypt_anteroom'); rule('go through', '', 'crypt_door', [on('crypt_open')], [tp('player', 'crypt_anteroom')], p=20, location='crypt_room'); rule('go through', '', 'dim_door', [on('dim_door_flag')], [tp('player', 'zork3')], p=20)
rule('hello', 'The Flatheads are dead; therefore they do not respond.', 'heads', p=20)
for v_ in ('kick', 'attack', 'break', 'rub', 'open', 'take', 'burn'):
    if v_ != 'break': bold(v_, 'Although the Flatheads are dead, they foresaw that some cretin might tamper with their remains. Therefore, they took steps to punish such actions.', 'heads', (), [die], p=200)
rule('open', 'The crypt is sealed for all time.', 'crypt', p=20); rule('rub', 'The marble is cool.', 'crypt', p=20)
LANDING = 'Beyond the door is a roughly hewn staircase leading down into darkness. The landing on which you stand is covered with carefully drawn magical runes like those sketched upon the workbench of the Wizard of Frobozz. These have been overlaid with sweeping green lines of enormous power, which undulate back and forth across the landing. '
room('zork3', LANDING+'The green curves begin to vibrate toward you, as if searching for something. One by one your possessions glow bright green. Finally, you are attacked by these magical wardens, and destroyed!')
room('zork3', LANDING+'The wand begins to vibrate in harmony with the motion of the lines. You feel yourself compelled downward, and you yield, stepping onto the staircase. As you pass the green lines, they flare and disappear with a burst of light, and you tumble down the staircase!\n\nAt the bottom, a vast red-lit hall stretches off into the distance. Sinister statues guard the entrance to a dimly visible room far ahead. With courage and cunning you have conquered the Wizard of Frobozz and become the master of his domain, but the final challenge awaits!', [held('wand')], 1)
tick('', [isin('player', 'zork3'), held('wand')], [setf('won')], 51); tick('', [isin('player', 'zork3'), notin('wand', 'player')], [die], 51)

# ---- the repellent
SPRAY = 'The spray smells like a mixture of old socks and burning rubber. If I were a grue I\'d sure stay clear!'; empty_can = on('spray_used')
rule('shake', 'There is a sloshing sound from inside.', 'repellent', p=20); rule('shake', 'The can seems empty.', 'repellent', [empty_can], p=21)
rule('spray', 'What do you want to spray the {said_target} on?', 'repellent', p=20, free=True)
for v_ in ('spray', 'put'):
    rule(v_, SPRAY, 'repellent', ops=[setf('spray_used')], p=170, context='*'); rule(v_, SPRAY, 'repellent', ops=[setf('spray_used'), setf('sprayed'), setf('spray_in', 8)], p=171, context='me'); rule(v_, 'The repellent is all gone.', 'repellent', [empty_can], p=180, context='*')
rule('spray', SPRAY, '*', [near('repellent')], [setf('spray_used')], p=170, instrument='repellent'); rule('spray', SPRAY, 'me', [near('repellent')], [setf('spray_used'), setf('sprayed'), setf('spray_in', 8)], p=171, instrument='repellent'); rule('spray', 'The repellent is all gone.', '*', [empty_can], p=180, instrument='repellent')
alarm('spray_in', ('That horrible smell is much less pungent now.', [], [setf('sprayed', False)]))

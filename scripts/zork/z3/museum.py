# ---- the Royal Museum and its time machine: 776, 777-947, 948 and later
ENTRANCES = {'old': 'old_museum_entrance', 'mid': 'mid_museum_entrance', 'now': 'museum_entrance', 'later': 'museum_entrance'}
JEWELS = {'old': 'old_jewel_room', 'mid': 'mid_jewel_room', 'now': 'jewel_room', 'later': 'jewel_room'}
MACHINES = {'old': 'old_tech_museum', 'mid': 'mid_tech_museum', 'now': 'tech_museum', 'later': 'tech_museum'}
HALLS = (ENTRANCES, JEWELS, MACHINES)
old = eq('era', 'old'); mid = eq('era', 'mid'); now = eq('era', 'now'); later = eq('era', 'later')
START += [setf('era', 'now')]
stolen = on('ring_stolen'); guards = on('guards'); seated = eq('seat', 'time_machine')

# The great door and the cleft.
room('museum_ante', t('You are in the southern half of a monumental')); room('museum_ante', t('This is the south end of a monumental'), [on('cleft_flag')], 1)
for v_ in ('open', 'unlock', 'go through'):
    rule(v_, 'The iron door is rusted shut and cannot be opened.', 'iron_door', p=20); rule(v_, 'The iron door is locked from the outside.', 'iron_door', [any_of(old, mid)], p=21)
rule('@any', 'There is no cleft here.', 'cleft', [any_of(old, mid, later)], p=90); rule('@any', "You can't see any cleft here!", 'cleft', [now, off('cleft_flag')], p=90)
for a_, b_ in (('museum_ante', 'museum_entrance'), ('museum_entrance', 'museum_ante')): rule('go through', '', 'cleft', [on('cleft_flag')], [tp('player', b_)], p=20, location=a_)

# What each place looks like.
HALL = t('This is an entrance hall of some sort'); ROYAL = t('This is the entrance to the Royal Museum, the finest')+' {} and leads to the Museum of Technology. '
for r_ in ('museum_entrance', 'mid_museum_entrance'):
    for w_, c_, p_ in (('closed', [], 0), ('open', [on('tech_open')], 1)):
        for text_, era_ in ((t('To the west is a great iron door, rusted shut. To its left'), now), ('To the west is a great iron door, rusted shut.', any_of(old, mid)), (t('To the west is a great iron door, rusted shut. The cleft'), later)): room(r_, ROYAL.format(w_)+text_, [*c_, era_], p_+(2 if era_ in (now, later) else 0))
    room(r_, HALL, [stolen], 5)
CHAMBER = 'You are in a high-ceilinged chamber'
for r_ in ('jewel_room', 'mid_jewel_room'): room(r_, CHAMBER+' '+t('in the middle of which sits a tall')); room(r_, CHAMBER+' '+t('in the middle of which is a bare'), [stolen], 1)
for r_ in ('tech_museum', 'mid_tech_museum'):
    for w_, c_, p_ in (('closed', [], 0), ('open', [on('tech_open')], 1)): room(r_, t('This is a large hall which hosted')+f' {w_}.', c_, p_); room(r_, t('This is an exhibit of Empire')+f' {w_}.', [*c_, stolen], p_+2)
VOICES_ = '\n'+t('Through the door you can hear voices')
on_top = lambda *names: [isin(n_, 'pedestal') for n_ in names]
PEDESTAL_ = t('You are in a high-ceilinged chamber, in the center'); HOME = PEDESTAL_+' '+t('is the intended home of the Crown'); ROUGH = ' The room is, by appearances, unfinished.'
for v_, c_, p_ in (('', [], 0), (VOICES_, [guards], 10)):
    room('old_jewel_room', HOME+' Not all of the jewels are in place, however.'+ROUGH+v_, c_, p_); room('old_jewel_room', HOME+ROUGH+v_, [*c_, *on_top('sceptre', 'ring', 'jewelled_knife')], p_+1); room('old_jewel_room', PEDESTAL_+' is bare.'+ROUGH+v_, [*c_, stolen], p_+2)
    room('old_tech_museum', t('You are in a large, unfinished room, probably')+v_, c_, p_); room('old_museum_entrance', t('This appears to be an unfinished entranceway')+v_, c_, p_)

# The doors.
def swings(name, flag):
    """A door that opens and closes, which the guards may be behind."""
    rule('open', 'It is already open.', name, [on(flag)], p=21); rule('open', 'The {name} opens.', name, [off(flag)], [setf(flag)], p=20)
    rule('close', 'The {name} is now closed.', name, [on(flag)], [setf(flag, False)], p=20); rule('close', 'It is already closed.', name, [off(flag)], p=21)
    for r_ in ('old_jewel_room', 'old_tech_museum', 'old_museum_entrance'): rule('open', t('You open the door ever so slightly'), name, [guards], p=40, location=r_)
    rule('knock', 'You realize that calling attention to yourself would be fatal.', name, [guards], p=20)
swings('wooden_door', 'tech_open')
for v_ in ('open', 'unlock'):
    bold(v_, 'The door is now open.', 'jewel_door', ops=[setf('jewel_open')], p=30); bold(v_, 'It is already open.', 'jewel_door', [on('jewel_open')], p=31); rule(v_, t('The door is locked, probably'), 'jewel_door', [old, off('jewel_open')], p=32, location='old_museum_entrance')
swings('jewel_door', 'jewel_open')
for d_, f_ in (('wooden_door', 'tech_open'), ('jewel_door', 'jewel_open')):
    for v_ in ('examine', 'look in'): rule(v_, 'The {name} is closed.', d_, p=20); rule(v_, "The {name} is open, but I can't tell what's beyond it.", d_, [on(f_)], p=21)
TOPICS = ['wage scales for guards', 'the excessive nature of the Royal Government', 'the soon to be constructed Royal Puzzle', 'the proper way to execute trespassers', 'torturing thieves', 'the banishment of the Wizard of Frobozz']
MUFFLED = t('The voices are muffled by the door')
rule('@any', 'Are you hearing things now?', 'voices', p=60)
for v_, x_ in (('@any', 'voices'), ('listen', 'voices'), ('listen', 'wooden_door')): pick(v_, [f'{MUFFLED} {x}.' for x in TOPICS], x_, when=[guards, old], p=61)

# The guards.
in_old = at('old_jewel_room', 'old_tech_museum', 'old_museum_entrance')
tick('', [in_old, CAME, guards], [roll('guards_in', 12), add('guards_in', 3)], 81)
FLATHEAD = t('One particularly loud and grating'); CAUGHT = t('A particularly vicious-looking')
every('watch', [in_old, guards], (CAUGHT, [upto('caught', 3)], [setf('no_return'), die]), (FLATHEAD, [upto('overheard', 6), off('flathead_heard')], [setf('flathead_heard')]), rolls=('caught', 'overheard'))
alarm('guards_in', (t('You hear, from outside the door, guards'), [], [setf('guards', False)]))
ROBOT_ = t('An odd robot-like device glides'); mine_ = any_of(*(both(isin('player', r_), isin('time_machine', r_)) for r_ in ('jewel_room', 'mid_jewel_room')))
every('dusting', [mine_, off('seat')], (ROBOT_, [upto('robot_comes', 4)], [setf('jewel_open', False), setf('tech_open', False), mv('time_machine', 'tech_museum')]), rolls=('robot_comes',))
rule('@any', 'There is no robot here.', 'robot', p=60); rule('follow', 'It moved quickly and left the door closed.', 'robot', p=62)

# The jewels, their cage and the plaques.
caged = [notin('pedestal', 'old_jewel_room'), off('ring_stolen')]
for j_ in ('sceptre', 'jewelled_knife', 'ring'):
    rule('take', 'The jewels are inside a locked cage.', j_, [isin(j_, 'pedestal'), *caged], p=60)
    for v_ in ('put', 'put on top'): rule(v_, 'The {name} is now resting on the pedestal.', j_, [held(j_)], [mv(j_, 'pedestal'), chg(j_, 'hidden', False, True)], p=171, context='pedestal')
for v_ in ('put', 'put on top'): rule(v_, "You can't reach it through the cage.", '*', caged, p=175, context='pedestal')
rule('examine', 'The Royal Jewels are on the pedestal.', 'pedestal', [any_of(*on_top('sceptre', 'jewelled_knife', 'ring'))], p=20); rule('look on', 'The Royal Jewels are on the pedestal.', 'pedestal', [any_of(*on_top('sceptre', 'jewelled_knife', 'ring'))], p=20)
rule('take', "You can't reach it through the cage.", 'pedestal', caged, p=60)
rule('open', 'The cage is locked.', 'cage', p=20); rule('unlock', 'What do you want to unlock the {said_target} with?', 'cage', p=20, free=True)
for v_ in ('examine', 'look on', 'look in'): rule(v_, 'There is nothing on the {name}.', 'cage', p=30)
rule('close', 'The cage is already closed.', 'cage', p=20)
rule('@scene', '', 'pedestal', [any_of(*(both(isin(j_, 'pedestal'), has(j_, 'hidden', True)) for j_ in ('sceptre', 'jewelled_knife', 'ring')))], p=18)
change('cage', opens=False); change('pedestal', opens=False)
CROWN = next(x for x in TEXTS if '777 GUE' in x).strip('\n')
for v_ in ('examine', 'read'):
    rule(v_, CROWN, 'plaque', p=20); rule(v_, CROWN+'\n\n'+t('Underneath the plaque, in small lettering, is a description of a mysterious'), 'plaque', [on('mystery')], p=21); rule(v_, CROWN+'\n\n'+t('Underneath the plaque, in small lettering, is a description of a clumsy'), 'plaque', [on('clumsy')], p=22)
    rule(v_, t('The plaque explains that this room'), 'plaque', [stolen], p=23)
    rule(v_, 'The words cannot be made out.', 'tech_plaque', p=20); rule(v_, t('The plaque merely identifies'), 'tech_plaque', [old], p=21)
rule('take', "It's bolted to the wall.", 'tech_plaque', p=60)
EXHIBIT = t('A strange grey machine, shaped')
rule('@scene', EXHIBIT+' '+t('The writing is faded, however'), 'pressurizer', p=70); rule('@scene', EXHIBIT+' '+t('The grey machine, it turns out'), 'pressurizer', [old], p=71); rule('@scene', '', 'spinner', p=70)
for i_ in ('spinner', 'pressurizer'):
    for v_ in ('take', 'move', 'pull'): rule(v_, "It's massive and cannot even be moved.", i_, p=60)
    for v_ in ('push', 'slide'): bold(v_, "It's too heavy to be pushed.", i_, p=20); rule(v_, "It's too heavy to be pushed.", i_, p=20, context='*')
    bold('break', 'It seems quite indestructible.', i_, p=20); rule('put', "There's no good place to put anything there.", '*', p=170, context=i_)

# The golden machine and what is on it.
READS_ = '{flag:tm_year}'
TM = 'time_machine'; change(TM, reach_inside=True, opens=False)
for i_ in ('tm_seat', 'tm_hollow'): change(i_, reach_inside=True, opens=False)
rule('@scene', t('Directly in front of you is a large golden')+f' {READS_}'+t('. The machine is suprisingly'), TM, p=70)
rule('examine', t('The machine consists of a seat')+f' {READS_}.', TM, p=20)
for v_ in ('open', 'close'): rule(v_, 'This is a machine, not a box.', TM, p=20)
for v_ in ('take', 'raise'): rule(v_, t('The machine must weigh'), TM, p=60)
for v_ in ('push', 'move', 'slide'): rule(v_, t('You should specify in which direction'), TM, p=20)
rule('put', "You can't put anything on or inside the machine itself.", '*', p=170, context=TM)
rule('@aboard', ', in the gold machine', 'eye', [seated], p=5)
for x_ in (TM, 'tm_seat', 'tm_hollow'):
    for v_ in ('board', 'climb on', 'climb in', 'go through'):
        rule(v_, 'You are now in the gold machine.', x_, [off('seat')], [setf('seat', TM)], p=20); rule(v_, 'You are already in the gold machine!', x_, [seated], p=21)
        rule(v_, 'That will be somewhat uncomfortable!', x_, [off('seat'), any_of(*(isin(i_, 'tm_seat') for i_ in LOOSE))], p=22)
for d_, t_ in (('disembark', '@none'), ('disembark', TM), ('stand', '@none'), ('drop', TM)): rule(d_, 'You are on your own feet again.', t_, [seated], [setf('seat', False)], p=22)
rule('drop', 'Dropped.', '*', [held('@target'), seated], [mv('*', TM)], p=5)
rule('go', "You're not going anywhere in this heap.", '@passage', [seated], p=60); rule('go', "You're not going anywhere in this heap.", '@absent', [seated], p=60)
rule('move', 'You might be able to move the machine by pushing it.', '*', [seated], p=400)
for v_ in ('take', 'put', 'push', 'open', 'close'): rule(v_, "You can't do that from inside the machine.", '*', [seated, notin('@target', 'player'), *(notin('@target', x_) for x_ in (TM, 'tm_seat', 'self'))], p=400); rule(v_, "You can't do that from inside the machine.", '*', [seated, notin('@target', 'player'), *(notin('@target', x_) for x_ in (TM, 'tm_seat', 'self'))], p=400, context='*')
rule('@scene', '', TM, [seated], p=72)
# Pushed one way or another: each way is a name the machine answers to.
SAY_ = {'north': 'north n', 'south': 'south s', 'east': 'east e', 'west': 'west w', 'nw': 'northwest nw', 'ne': 'northeast ne', 'se': 'southeast se', 'sw': 'southwest sw', 'up': 'up u', 'down': 'down d', 'in': 'in', 'out': 'out'}
for d_, say_ in SAY_.items(): objs.append(marker(f'push_{d_}', 'gold machine '+d_, TM, f'time gold golden machine temporizer {say_} the')); by[f'push_{d_}'] = objs[-1]
ROLLS = [r_ for h_ in HALLS for r_ in dict.fromkeys(h_.values())]+['museum_ante', 'wide_hall', 'rocky_room', 'cp_ante', 'mid_cp_ante', 'cp_out', 'mid_cp_out']
for d_ in SAY_:
    for v_ in ('push', 'move', 'slide'):
        rule(v_, NOWAY, f'push_{d_}', p=20); rule(v_, 'That would be a good trick from inside it.', f'push_{d_}', [seated], p=410)
        for r_ in ROLLS:
            for n_, w_ in enumerate(w_ for w_ in ways if w_['from_anchor'] == r_ and w_['passage_name'] == d_):
                away_ = w_['to_anchor'] != r_
                rule(v_, w_.get('crossing_text', ''), f'push_{d_}', [on(w_['revealed_by'])] if w_.get('revealed_by') else [], [tp('player', w_['to_anchor']), setf('pushed')] if away_ else [], p=40-n_, location=r_)
PUSHED = 'With some effort, you push the machine into the room with you.'; moved = [setf('pushed', False), mv(TM, '@anchor')]; broken_ = setf('damaged')
tick(PUSHED+'\n'+t('However, the machine seems to have'), [on('pushed'), at('cp_ante', 'mid_cp_ante')], [*moved, broken_], 50); tick(PUSHED+'\n'+t('Pushing the machine through the cleft'), [on('pushed'), isin('player', 'museum_ante')], [*moved, broken_], 50); tick(PUSHED, [on('pushed')], moved, 49.9)
# The seat, and what can be hidden there.
for x_ in ('tm_seat', 'tm_hollow'):
    for v_ in ('put', 'hide'): rule(v_, "It's too big to hide under the seat.", '*', [held('@target')], p=170, context=x_); rule(v_, 'The ring is concealed underneath the seat.', 'ring', [held('ring')], [mv('ring', None), setf('ring_concealed')], p=171, context=x_)
    rule('examine', 'There is nothing on the seat.', x_, p=30)
    rule('rub', "There's nothing odd about the feel of the seat.", x_, p=20)
    for v_ in ('look under', 'raise', 'move', *(['look in'] if x_ == 'tm_hollow' else [])):
        rule(v_, 'You notice a small hollow area under the seat.', x_, p=20 if v_ != 'move' else 401); rule(v_, t('You find the ring under'), x_, [on('ring_concealed')], [mv('ring', 'player'), setf('ring_concealed', False)], p=21 if v_ != 'move' else 402)
for d_, f_, most_, no_ in (('tm_dial', 'tm_year', 999, "You can't set it beyond 999."),):
    rule('examine', 'The dial is set to {flag:tm_year}.', d_, p=20)
    rule('turn', 'The dial is set to {flag:tm_year}.', d_, ops=[{**setf(f_, '@number'), 'max': most_}, setf('turned')], p=140, context='@number', refusal='I don\'t know the word "{said_context}".')
    rule('turn', 'You should turn the dial to something.', d_, p=20); rule('turn', "You can't do that!", d_, p=20, context='*')

# The button, and the years it leads to.
change('tm_button'); push_ = 'tm_button'
rule('push', '', push_, ops=[setf('pressed')], p=20)
worth('built', on('pressed'), eq('tm_year', 776))
X = Clock(72); press = on('pressed'); let_go = setf('pressed', False); NOTHING = 'Nothing seems to have happened.'; BRIEF = 'You experience a brief period of disorientation. When your vision returns, '
X(NOTHING, [press, any_of(on('damaged'), off('seat'))], [let_go])
X(t('You experience a period of disorientation. The area'), [press, FL('tm_year', 'lt', 776)], [let_go, setf('no_return'), die])
X(NOTHING, [press, any_of(both(old, eq('tm_year', 776)), both(now, eq('tm_year', 948)), both(any_of(mid, later), off('turned')))], [let_go])
early = FL('tm_year', 'lt', 883); at_777 = eq('tm_year', 777); room_of_ = lambda h_: at(*dict.fromkeys(h_.values())); doom = [let_go, setf('no_return'), die]
SENTENCE = t('He speaks loudly, nearly deafening')
X(BRIEF+t('you are surrounded by a number of heavily')+'\n'+SENTENCE, [press, at_777, room_of_(ENTRANCES)], doom); X(BRIEF+t('you find yourself in the middle of some')+' '+SENTENCE, [press, at_777, room_of_(JEWELS)], doom)
trip = lambda to_: [let_go, setf('trip', to_)]
CHANGED = BRIEF+t('your surroundings appear to have changed')
for h_ in (JEWELS, MACHINES): X(CHANGED, [press, eq('tm_year', 776), room_of_(h_)], [*trip(h_['old']), setf('to_era', 'old')])
X('', [press, early], [roll('say', 60)])
for x_, w_, o_ in one_of([t('you are surrounded by heavily armed guards who'), t('you are confronted with many'), t('you see a row of military')], [press, early]): X(BRIEF+x_, w_, doom)
for h_ in HALLS:
    for e_, c_ in (('mid', FL('tm_year', 'lt', 948)), ('now', eq('tm_year', 948)), ('later', FL('tm_year', 'gt', 948))): X(BRIEF+'your surroundings appear somewhat altered.', [press, c_, room_of_(h_)], [*trip(h_[e_]), setf('to_era', e_)])
X('', [press], [let_go])
# It does not last.
D('', [on('snap_in'), now], [setf('snap_in', 0)])
alarm('snap_in', *((t('You start to feel light-headed'), [eq('snap_loc', r_)], [setf('tm_year', 948), setf('trip', r_), setf('to_era', 'now'), setf('snapping')]) for r_ in ('museum_entrance', 'jewel_room', 'tech_museum')))
def journey(X):
    """From one year to another: what is left behind, and what has changed since."""
    go_ = on('trip')
    X('', [go_], [add('moves', 1), setf('guards_in', 0), setf('unseen', False), setf('turned', False), setf('jewel_open', False), setf('tech_open', False), setf('cleft_flag', False)])
    X('', [go_, any_of(mid, now, later)], [setf('guards')])
    for r_ in ('museum_entrance', 'jewel_room', 'tech_museum'): X('', [go_, now, isin('player', r_)], [setf('snap_loc', r_), setf('snap_in', 41)])
    X('', [go_, eq('to_era', 'now')], [setf('cleft_flag')])
    robbed_ = [go_, old, off('robbed')]; done_ = setf('robbed')
    X('', [*robbed_, on('ring_concealed'), isin(TM, 'old_tech_museum'), *on_top('sceptre', 'jewelled_knife')], [done_, setf('ring_stolen'), mv('sceptre', None), mv('jewelled_knife', None), mv('cage', None)])
    X('', [*robbed_, any_of(notin(TM, 'old_tech_museum'), on('ring_concealed'))], [done_, setf('clumsy'), mv(TM, None)])
    X('', [*robbed_, any_of(*(notin(j_, 'pedestal') for j_ in ('ring', 'sceptre', 'jewelled_knife')))], [done_, setf('mystery')])
    X('', [go_], [setf('robbed', False)]); X('', [go_, eq('to_era', 'old')], [setf('mystery', False), setf('clumsy', False)])
    for i_ in LOOSE: X('', [go_, isin(i_, TM)], [mv(i_, '@anchor'), setf('machine_bare')])
    for i_ in LOOSE: X('', [go_, held(i_)], [mv(i_, '@anchor'), setf('hands_bare')])
    X('You notice that everything in the machine is gone: come to mention it, everything you were holding has vanished too!', [go_, on('machine_bare'), on('hands_bare')]); X('You notice that everything in the machine is gone!', [go_, on('machine_bare'), off('hands_bare')]); X('You notice that everything you were holding is gone!', [go_, off('machine_bare'), on('hands_bare')])
    X('', [go_], [setf('machine_bare', False), setf('hands_bare', False)])
    for e_ in ('old', 'mid', 'now', 'later'):
        there_ = [go_, eq('to_era', e_)]
        X('', [*there_, off('clumsy')], [mv(TM, MACHINES[e_])]); X('', [*there_, on('clumsy')], [mv(TM, None)])
        X('', there_, [mv('pedestal', JEWELS[e_]), setf('era', e_), *(mv(i_, MACHINES[e_]) for i_ in ('spinner', 'pressurizer', 'tech_plaque'))])
        if e_ != 'old': X('', [*there_, off('ring_stolen')], [mv('cage', JEWELS[e_])])
    for j_ in ('sceptre', 'jewelled_knife', 'ring'):
        X('', [go_, off('ring_stolen'), *([off('ring_concealed')] if j_ == 'ring' else [])], [mv(j_, 'pedestal')]); X('', [go_, isin(j_, 'pedestal'), has(j_, 'hidden', False)], [chg(j_, 'hidden', False, True)])
    for r_ in dict.fromkeys(r_ for h_ in HALLS for r_ in h_.values()): X('', [eq('trip', r_)], [tp('player', r_), tp('eye', r_)])
    left_ = any_of(on('clumsy'), *(isin('player', r_) for h_ in (ENTRANCES, JEWELS) for r_ in dict.fromkeys(h_.values())))
    X('You notice that the golden machine has disappeared!', [go_, left_, off('snapping')]); X('', [go_, left_], [setf('seat', False)]); X('', [go_, room_of_(MACHINES), off('clumsy')], [setf('seat', TM)])
    X('', [go_], [setf('trip', False), setf('snapping', False)])
    X('', [in_old, guards, off('guards_in')], [roll('guards_in', 12), add('guards_in', 3)])
journey(X); journey(D)
for r_ in ('jewel_room', 'mid_jewel_room'): tick('', [stolen, isin('player', r_), notin('plaque', r_)], [mv('plaque', r_)], 90)
change('cage', at='jewel_room')

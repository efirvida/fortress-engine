# ---- the oak door with its keyhole, the crystal spheres, and where the dead go
OAK = {'tiny_room': ('dreary_room', 'lid_1', 'lid_2', 'keyhole_1', 'keyhole_2'), 'dreary_room': ('tiny_room', 'lid_2', 'lid_1', 'keyhole_2', 'keyhole_1')}
HALLS = {'tiny_room': 'This is a tiny room carved out of the wall of the ravine. There is an exit down a precarious climb.', 'dreary_room': 'This is a small and rather dreary room, eerily illuminated by a red glow emanating from a crack in one wall. The light falls upon a dusty wooden table in the center of the room.'}
SIDE = {'tiny_room': 'north', 'dreary_room': 'south'}
for l_ in ('lid_1', 'lid_2'): change(l_, opens=False, reach_inside=False, open=l_ == 'lid_2')
for k_ in ('keyhole_1', 'keyhole_2'): change(k_, reach_inside=True, opens=False)
shut_lid = lambda l: has(l, 'open', False)
fits = ('letter_opener', 'key')
change('place_mat', opens=False)
for at_, (there_, lid_, lid2_, hole_, hole2_) in OAK.items():
    # The bits of the description, one after another.
    room(at_, HALLS[at_], [eq('gaze', 'window')], 90)
    for l_, (covered_, cl_) in enumerate((('', []), ('covered by a thin metal lid ', [shut_lid(lid_)]))):
        for k_, (in_, ck_) in enumerate((('', []), *((f" A {by[x_]['name']} is in place within the keyhole.", [isin(x_, hole_)]) for x_ in fits))):
            for m_, (mat_, cm_) in enumerate((('', []), (' The edge of a place mat is visible under the door.', [on('mat_under')]), *((f" The edge of a place mat is visible under the door. Lying on the place mat is a {by[x_]['name']}.", [on('mat_under'), eq('on_mat', x_)]) for x_ in fits))):
                rule('@room', f"{HALLS[at_]} On the {SIDE[at_]} side of the room is a massive wooden door, which has a small window barred with iron. A formidable bolt lock is set within the door frame. A keyhole {covered_}lies within the lock.{in_}{mat_}", 'eye', [*cl_, *ck_, *cm_], p=1+l_+2*k_+6*m_, location=at_)
    here_ = dict(location=at_)
    # The keyhole.
    rule('look in', 'No light can be seen through the keyhole.', hole_, p=20)
    rule('look in', 'You can see a lighted room at the other end.', hole_, [has('lid_1', 'open', True), has('lid_2', 'open', True), empty('keyhole_1'), empty('keyhole_2')], p=21)
    rule('look in', 'No light can be seen through the keyhole.', hole_, [{'type': 'is_dark', 'room': there_}], p=22)
    full_ = any_of(*(isin(x_, hole_) for x_ in fits))
    rule('put', 'The lid is in the way.', '*', [shut_lid(lid_)], p=30, context=hole_); rule('put', 'The keyhole is blocked.', '*', [full_], p=29, context=hole_); rule('put', "You don't have the {name}.", '*', [notin('@target', 'player')], p=200, context=hole_, free=True)
    rule('put', "The {name} doesn't fit.", '*', p=20, context=hole_)
    for x_ in fits:
        rule('put', 'Done.', x_, [held(x_)], [mv(x_, hole_)], p=22, context=hole_); rule('put', EASY, x_, [notin(x_, 'player')], p=28, context=hole_)
        o_ = fits[1-fits.index(x_)]; PUFF = 'There is a faint noise from behind the door and a small cloud of dust rises from beneath it.\nDone.'
        rule('put', PUFF, x_, [held(x_), isin(o_, hole2_)], [mv(o_, None), setf('pushed_out', o_), mv(x_, hole_)], p=24, context=hole_)
        rule('put', PUFF, x_, [held(x_), isin(o_, hole2_), on('mat_under')], [mv(o_, None), setf('on_mat', o_), mv(x_, hole_)], p=25, context=hole_)
    # The lid.
    for v_ in ('open', 'raise', 'move'): pick(v_, DUMMY, lid_, p=20); rule(v_, 'The lid is now open.', lid_, [shut_lid(lid_)], [chg(lid_, 'open', False, True)], p=21)
    for v_ in ('close', 'lower'): rule(v_, 'The lid covers the keyhole.', lid_, [has(lid_, 'open', True)], [chg(lid_, 'open', True, False)], p=20); rule(v_, 'The lid covers the keyhole.', lid_, p=19); rule(v_, 'The keyhole is occupied.', lid_, [full_], p=21)
    rule('look behind', "There's a keyhole behind the lid.", lid_, p=20)
    # The door.
    rule('unlock', 'The keyhole is blocked.', 'pdoor', [isin('letter_opener', hole_)], p=22, instrument='key', **here_)
    # The mat under it, and what falls on it.
    rule('look in', '', 'pwindow', [off('oak_open')], [setf('gaze', 'window')], p=20, **here_)
    rule('put', 'The paper is very small and vanishes under the door.', 'robot_label', ops=[mv('robot_label', there_)], p=20, context='pdoor', **here_)
rule('look in', 'The door is open, dummy.', 'pwindow', p=19); rule('go through', 'Perhaps if you were diced....', 'pwindow', p=20)
rule('look under', 'The place mat is under the door.', 'pdoor', [on('mat_under')], p=20)
for verb_, done_, value_ in (('unlock', 'The door is now unlocked.', True), ('lock', 'The door is locked.', False)):
    rule(verb_, f"It can't be {verb_}ed with that.", 'pdoor', p=20, instrument='*'); rule(verb_, "It doesn't fit the lock.", 'pdoor', p=21, instrument='gold_key')
    rule(verb_, done_, 'pdoor', ops=[setf('oak_unlocked', value_)], p=21, instrument='key'); rule(verb_, f'What do you want to {verb_} the {{said_target}} with?', 'pdoor', p=10, free=True)
rule('turn', 'The door is now unlocked.', 'key', [off('oak_unlocked')], [setf('oak_unlocked')], p=20, instrument='*'); rule('turn', 'The door is locked.', 'key', [on('oak_unlocked')], [setf('oak_unlocked', False)], p=20, instrument='*')
def door(name, flag, opened, closed, when=(), p=20):
    """A door that opens and closes: *flag* is whether it lets through."""
    pick('open', DUMMY, name, when=[*when, on(flag)], p=p+1); rule('open', opened, name, [*when, off(flag)], [setf(flag)], p=p)
    rule('close', closed, name, [*when, on(flag)], [setf(flag, False)], p=p); pick('close', DUMMY, name, when=[*when, off(flag)], p=p+1)
for v_ in ('open', 'close'): rule(v_, 'The door is locked.', 'pdoor', [off('oak_unlocked')], p=30)
door('pdoor', 'oak_open', 'The door is now open.', 'The door is now closed.', [on('oak_unlocked')])
rule('put', 'The newspaper crumples up and won\'t go under the door.', 'newspaper', p=20, context='pdoor')
for v_ in ('put', 'push', 'slide', 'move'): rule(v_, 'The place mat fits easily under the door.', 'place_mat', [held('place_mat')], [mv('place_mat', '@anchor'), setf('mat_under')], p=20, context='pdoor')
for d_ in ('wiz_door', 'riddle_door', 'crypt_door'):
    for v_ in ('put', 'push', 'slide', 'move'): rule(v_, "There's not enough room under this door.", 'place_mat', p=20, context=d_)
for x_ in fits:
    for v_ in ('take', 'move'): rule(v_, f"As the place mat is moved, a {by[x_]['name']} falls from it and onto the floor.", 'place_mat', [eq('on_mat', x_)], [mv(x_, '@anchor'), setf('on_mat', False), setf('mat_under', False)], p=30)
tick('', [held('place_mat'), on('mat_under')], [setf('mat_under', False)], 86)
for r_, o_ in (('tiny_room', 'dreary_room'), ('dreary_room', 'tiny_room')): tick('', [on('mat_under'), isin('player', r_), isin('place_mat', o_)], [mv('place_mat', r_)], 86)
rule('@scene', '', 'place_mat', [on('mat_under')], p=30); change('key', hidden=False)
for k_ in ('keyhole_1', 'keyhole_2'): rule('@scene', 'The keyhole contains:\n  A letter opener', k_, [isin('letter_opener', k_)], p=20)
rule('@scene', '', 'key', [any_of(isin('key', 'keyhole_1'), isin('key', 'keyhole_2'))], p=20)
rule('take', 'Taken.', 'key', [any_of(isin('key', 'keyhole_1'), isin('key', 'keyhole_2'))], [mv('key', 'player')], p=10)

# ---- seeing another place: one goes, looks and comes back in the same breath
SPHERES = {1: 'palantir_1', 2: 'palantir_2', 3: 'palantir_3'}
AFAR = [low(r) for r in ROOMS]
objs.append(marker('void'))
GAZING = ('gaze', 'gaze_inside', 'gaze_from', 'gaze_blind', 'gaze_seen', 'gaze_at')
there = lambda r: [tp('player', r), tp('eye', r), setf('gaze_seen')]
def visions(p):
    """A look through a sphere at the place where the next one is, or through the window."""
    through = [on('gaze'), FL('gaze', 'ne', 'window')]
    for r_ in AFAR: tick('', [on('gaze'), off('gaze_from'), isin('player', r_)], [setf('gaze_from', r_)], p)
    for r_ in AFAR:
        for n_, s_ in SPHERES.items():
            tick('', [eq('gaze', n_), off('gaze_seen'), isin(s_, r_), {'type': 'is_dark', 'room': r_}], [setf('gaze_blind')], p-.01)
            seen_ = [eq('gaze', n_), off('gaze_seen'), off('gaze_blind'), isin(s_, r_)]; look_ = [setf('gaze_at', s_), mv(s_, 'void'), *there(r_)]
            tick('As you peer through the mist, a strangely colored vision of a huge room takes shape...', [*seen_, on('gaze_inside')], look_, p-.02)
            tick('As you peer into the sphere, a strange vision takes shape of a distant room, which can be described clearly....', [*seen_, off('gaze_inside')], look_, p-.03)
    for r_, (there_, *_) in OAK.items(): tick('', [eq('gaze', 'window'), eq('gaze_from', r_), off('gaze_seen')], there(there_), p-.03)
    tick('You see only darkness.', [on('gaze'), off('gaze_seen')], p=p-.04)
    tick(BLACK, [on('gaze_seen'), DARK], p=p-.04); tick('', [on('gaze_seen'), DARK], [setf('gaze_blind')], p-.05)
    tick(FULL, [on('gaze_seen'), off('gaze_blind')], p=p-.06)
    for r_ in AFAR: tick('An astonished adventurer is staring into a crystal sphere.', [*through, on('gaze_seen'), eq('gaze_from', r_), isin('player', r_)], p=p-.07)
    for s_ in SPHERES.values(): tick('', [eq('gaze_at', s_)], [mv(s_, '@anchor')], p-.08)
    for r_ in AFAR: tick('', [on('gaze_seen'), eq('gaze_from', r_)], [tp('player', r_), tp('eye', r_)], p-.09)
    tick('The vision fades, revealing only an ordinary crystal sphere.', [*through, on('gaze_seen'), off('gaze_inside')], p=p-.1)
    tick('', [on('gaze')], [setf(f_, False) for f_ in GAZING], p-.11)
visions(65)
NEXT = {'palantir_1': 2, 'palantir_2': 3, 'palantir_3': 1}
MISTY = 'There is something misty in the sphere. Perhaps if you were to look into it...'
for s_, n_ in NEXT.items(): rule('examine', MISTY, s_, p=20); rule('look in', '', s_, ops=[setf('gaze', n_)], p=20)
rule('examine', MISTY, 'palantir_4', p=20); rule('look in', 'As you peer into the sphere, a strange vision takes shape...a huge and fearful face with yellow eyes. The face peers out at you expectantly.', 'palantir_4', p=20)

# ---- the dead
MISTS = [('dead_palantir_1', 'red', 'blue', 'You see a small room with a sign on the wall, but it is too blurry to read.'), ('dead_palantir_2', 'blue', 'white', 'You look out into a large, dreary room with a great door and a huge table. There is an odd glow to the mist.'), ('dead_palantir_3', 'white', 'black', 'A strange blurry room is barely visible.')]
for n_, (r_, thin_, west_, blur_) in enumerate(MISTS):
    sphere_ = SPHERES[n_+1]; MIST = f'You are inside a huge crystalline sphere filled with thin {thin_} mist. The mist becomes {west_} to the west.\nYou strain to look out through the mist... '
    fresh_ = [notin(sphere_, 'player'), off(f'touched_{sphere_}')]
    room(r_, MIST); room(r_, MIST+'\n'+blur_, fresh_, 2)
    if n_ == 2: room(r_, MIST+'\n'+blur_+' An odd sinuous shadow crosses the mist as you look.', [*fresh_, isin('serpent', 'aquarium'), upto('quip', 15)], 3)
    for v_ in ('look in', 'examine'):
        rule(v_, MIST, 'global_palantir', ops=[setf('gaze', n_+1), setf('gaze_inside')], p=20, location=r_); rule(v_, MIST+'\n'+blur_, 'global_palantir', fresh_, p=21, location=r_)
    tick('', [any_of(held(sphere_), has(sphere_, 'touched', True)), off(f'touched_{sphere_}')], [setf(f'touched_{sphere_}')], 79)
    tick('', [isin('player', r_), on(f'touched_{sphere_}'), any_of(CAME, on('look_again'))], [setf('peering', n_+1)], 88)
    tick('', [isin('player', r_), on(f'touched_{sphere_}'), CAME], [setf('peering', n_+1)], -24)
    rule('look', FULL, '@none', [on(f'touched_{sphere_}')], [setf('peering', n_+1)], p=5, location=r_)
    tick('', [eq('peering', n_+1), isin('player', r_)], [setf('peering', False), setf('gaze', n_+1), setf('gaze_inside')], 39.5)
for n_, (r_, *_) in enumerate(MISTS): tick('', [eq('peering', n_+1), isin('player', r_), notin('eye', 'void')], [setf('peering', False), setf('gaze', n_+1), setf('gaze_inside')], -25.5)
visions(39.4); visions(-25.6)
rule('break', 'The sphere is unbreakable.', 'global_palantir', p=20)
FACE = 'You follow a corridor of black mist into a black walled spherical room.'
WHO = ' As you enter, a huge and horrible face materializes out of the mist.\n\n"What brings you here to trouble my imprisonment, wanderer?" it asks. Hearing no immediate answer, it studies you for a moment.\n'
seen4 = isin('player', 'dead_palantir_4')
tick(FACE+" The room is empty. A huge face looks down on you from outside and laughs sardonically. It doesn't look like you're getting out of this predicament!", [seen4, on('genie_called')], [setf('lost_game')], 69)
tick(FACE+WHO+'"Not you again! This is getting tedious. You\'ll obviously never be much help to me. Better luck next time, oh wondrous adventurer." The face disappears and everything goes black.', [seen4, FL('deaths', 'gte', 3)], [setf('lost_game')], 68)
tick(FACE+WHO+'"Perhaps you may be of some use to me in gaining my freedom from this place. Return to your foolish quest! I shall not destroy you this time. Mayhap you will repay this favor in kind someday." The face vanishes and the mist begins to swirl. When it clears you are returned to the world of life.', [seen4], [setf('dead', False), tp('player', 'inside_barrow')], 67)
DIED = "****  You have died  ****\n\nNow, let's take a look here... Well, you probably deserve another chance. I can't quite fix you up completely, but you can't have everything."
tick(DIED, [on('dying')], [setf('dying', False), setf('dead'), setf('reborn'), setf('spell', 0), add('score', -10), add('deaths', 1), *(setf(f_, 0) for f_ in ('gnome_in', 'ledge_in', 'nervous_in', 'gnome_leaves_in', 'zurich_in', 'match_in', 'dragon_on', 'anger')), setf('seat', False)], -20)
again = on('reborn')
for n_ in (1, 2, 3): tick('', [again, has(f'dead_palantir_{n_}', 'seen', True)], [chg(f'dead_palantir_{n_}', 'seen', True, False)], -20.1)
tick('', [again, gone('dead_dragon')], [mv('dragon', 'dragon_room')], -20.1)
tick('', [again, held('lamp')], [mv('lamp', 'inside_barrow')], -20.1)
for t_ in ('bills', 'portrait'):
    for r_ in ('vault', 'depository', 'office', 'small_room'): tick('', [again, held(t_), isin('player', r_)], [mv(t_, r_)], -20.2)
for t_ in ('gold_key', 'candy', *SPHERES.values()): tick('', [again, held(t_)], [mv(t_, 'carousel_room')], -20.3)
for t_ in VALUES: tick('', [again, held(t_)], [mv(t_, 'wizard_case')], -20.4)
for t_ in LOOSE:
    if t_ not in VALUES: tick('', [again, held(t_)], [mv(t_, 'gazebo_room')], -20.5)
tick('', [again, lit('match')], [chg('match', 'light', True, False)], -20.6)
tick('', [again], [setf('reborn', False), tp('player', 'dead_palantir_1'), setf('dead')], -20.7)
for k_ in ('keyhole_1', 'keyhole_2'): rule('examine', "There's nothing special about the keyhole.", k_, p=20)

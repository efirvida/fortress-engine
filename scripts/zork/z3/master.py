# ---- the old man and his runes, the Dungeon Master, the cells and the treasury
RUNEROOM = t('You are in a room with passages heading'); BEYOND = t('Beyond the secret door are dark')
room('mstairs', RUNEROOM); room('mstairs', RUNEROOM+'\nThe outline of a door is barely visible among the runes.', [on('secret_seen')], 1); room('mstairs', RUNEROOM+'\n'+BEYOND, [on('secret_open')], 2)
for v_ in ('examine', 'read'): rule(v_, t('The runes are in an ancient'), 'runes', p=20)
rule('@any', "You can't see any {said_target} here!", 'secret_door', [off('secret_seen')], p=90)
rule('open', 'The massive stone door opens noiselessly. '+BEYOND, 'secret_door', [off('secret_open')], [setf('secret_open')], p=20); rule('open', 'It is already open.', 'secret_door', when=[on('secret_open')], p=21)
rule('close', 'The secret door is now closed.', 'secret_door', [on('secret_open')], [setf('secret_open', False)], p=20); rule('close', 'It is already closed.', 'secret_door', when=[off('secret_open')], p=21)
OM = 'old_man'; awake = on('old_man_awake'); change(OM, None)
tick('', [isin('player', 'mstairs'), CAME, off('old_man_gone')], [roll('nap'), setf('arrives')], 82); tick('', [on('arrives'), upto('nap', 30)], [mv(OM, 'mstairs')], 81.9); tick('', [on('arrives')], [setf('arrives', False)], 81.8)
def drowsy(verbs, asleep, up, p=20):
    for v_ in verbs: rule(v_, asleep, OM, p=p); rule(v_, up, OM, [awake], p=p+1)
drowsy(('@scene',), t('An old and wizened man'), t('There is an old man huddled'), 70); drowsy(('examine',), t('The man is very, very old'), t('The old man is barely awake'))
drowsy(('listen',), 'He is snoring like a buzz saw.', "He isn't talking."); drowsy(('hello', 'talk', 'answer', 'say'), 'He is sleeping soundly and does not respond.', t('He nods at you without'))
for text_, c_, p_ in (('He is sleeping soundly and does not respond.', [], 20), (t('He nods at you without'), [awake], 21)): rule('@any', text_, None, c_, p=p_, who=OM)
rule('give', 'He is asleep!', '*', p=170, context=OM); rule('give', 'The old man refuses the {name} with a wave of his hand.', '*', [awake], p=171, context=OM); rule('give', t('He refuses your offer but motions'), '*', [awake, held('waybread')], p=172, context=OM)
rule('give', t('He looks up at you and takes'), 'waybread', [awake, held('waybread')], [mv('waybread', None), mv(OM, None), setf('old_man_gone'), setf('secret_seen')], p=173, context=OM)
for v_ in ('shake', 'wake'): rule(v_, t('The old man is roused'), OM, ops=[setf('old_man_awake'), setf('sleeps_in', 3)], p=20)
for v_ in ('attack', 'break'): bold(v_, t('The attack seems to have left'), OM, ops=[mv(OM, None), setf('old_man_gone')], p=30)
alarm('sleeps_in', ('You notice that the old man has fallen asleep.', [isin(OM, '@anchor')], [setf('old_man_awake', False)]), ('', [], [setf('old_man_awake', False)]))

# The door at the end of the hallway.
objs.append(marker('frotz', 'frotz ozmoo', 'self')); by['frotz'] = objs[-1]; by['frotz']['components']['aliases'] = ['"frotz ozmoo"', '"frotz', 'ozmoo"', 'frotz ozmoo']
been = on('door_seen'); tick('', [isin('player', 'front_door')], [setf('door_seen')], 30)
rule('say', 'Talking to yourself is a sign of impending mental collapse.', 'frotz', p=20); rule('say', 'Nothing happens.', 'frotz', [been], p=21); rule('say', '', 'frotz', [been], [tp('player', 'front_door')], p=22, location='mstairs')
rule('@any', "You can't see any frotz here!", 'frotz', p=1)
for v_ in ('open', 'close'): rule(v_, "The door won't budge.", 'dungeon_door', p=20)
rule('open', "You can't open the panel. It's set into the door.", 'dungeon_panel', p=20); rule('look in', "There's not much to be seen.", 'dungeon_panel', p=20)
KNOCK = t('The knock reverberates along'); BLINKS = ' '+t('He seems not to notice'); SEVEN = ('amulet', 'lore_book', 'hood', 'cloak', 'ring', 'key', 'staff')
REASONS = [t(x) for x in ('but I fear my waiting', 'but you have far to go', 'and you seem to have made', 'and your journey is half', 'and you are nearing the end', 'and it will not be long', 'and you are nearly ready')]
for i_ in SEVEN: tick('', [held(i_)], [add('tokens', 1)], 45.5)
tick('', [], [setf('tokens', 0)], 45.6)
for b_, c_, p_ in (('', [], 0), (BLINKS, [on('unseen')], 1)):
    for n_, why_ in enumerate(REASONS): rule('knock', KNOCK+b_+' '+t('He looks you over')+f' {why_} '+t('I will remain here. When you feel'), 'dungeon_door', [eq('tokens', n_), *c_], [tp('player', 'mr_ante'), tp('eye', 'mr_ante')], p=30+p_, location='front_door')
    rule('knock', KNOCK+b_+' '+t('He starts to smile broadly'), 'dungeon_door', [eq('tokens', 7), *c_], [tp('player', 'behind_door'), setf('in_dungeon')], p=40+p_, location='front_door')

# The corridors, the parapet and the cells.
CORRIDOR = t('You are in a narrow north-south corridor. At'); room('behind_door', CORRIDOR+' closed.'); room('behind_door', CORRIDOR+' open.', [on('dungeon_open')], 1)
WIDE_ = t('This is a wide east-west corridor'); room('north_corridor', WIDE_+' closed.'); room('north_corridor', WIDE_+' open.', [on('cell_open')], 1)
SOUTH_ = t('You are in an east-west corridor which'); BRONZE_ = '\nIn the center of the north wall is a bronze door which is '
fourth = eq('lcell', 4); room('south_corridor', SOUTH_); room('south_corridor', SOUTH_+BRONZE_+'closed.', [fourth], 1); room('south_corridor', SOUTH_+BRONZE_+'open.', [fourth, on('bronze_open')], 2)
START += [setf('lcell', 1), setf('pnumb', 1), setf('bronze_locked'), setf('following')]
SUN = t('You are standing behind a stone'); room('parapet', SUN+' {flag:pnumb}.\nTo the south, across a narrow corridor, is a prison cell.')
STARES = '\n'+t('The dungeon master is at the parapet'); BEHIND = '\nBehind you, to the south, is a bronze door which is '; DM = 'dungeon_master'; away = isin(DM, 'parapet')
for view_, c1_, p1_ in ((t('through the small window'), [off('cell_open')], 0), (t('an east-west corridor outside'), [on('cell_open')], 0)):
    for look_, c2_, p2_ in (('', [], 0), (STARES, [away], 1)):
        for door_, c3_, p3_ in (('', [], 0), (BEHIND+'closed.', [fourth], 2), (BEHIND+'open.', [fourth, on('bronze_open')], 4)): room('cell', t('You are in a featureless prison')+' '+view_+look_+door_, [*c1_, *c2_, *c3_], p2_+p3_)
BARE_ = next(x for x in TEXTS if x.startswith('You are in a bare prison cell.') and 'south wall' in x).strip(); room('good_cell', BARE_+' closed.'); room('good_cell', BARE_+' open.', [on('bronze_open')], 1)
door_ = 'cell_door'
rule('open', 'It is already open.', door_, when=[on('cell_open')], p=21); rule('open', 'The cell door opens.', door_, [off('cell_open')], [setf('cell_open')], p=20)
rule('close', 'It is already closed.', door_, when=[off('cell_open')], p=21); rule('close', 'The cell door is now closed.', door_, [on('cell_open')], [setf('cell_open', False)], p=20)
rule('put', 'You will have to enter the cell first.', '*', p=170, context=door_); rule('go through', 'Look around.', door_, p=20, location='cell'); rule('go through', '', door_, [on('cell_open')], [tp('player', 'cell')], p=21, location='north_corridor'); rule('go through', 'The cell door is closed.', door_, p=20, location='north_corridor')
for i_ in ('locked_door', 'good_locked_door'):
    for v_ in ('open', 'unlock'): bold(v_, 'The door is securely fastened.', i_, p=20)
bz = 'bronze_door'; rule('@any', "You can't see any bronze door here!", bz, [FL('lcell', 'ne', 4), notin('player', 'good_cell')], p=90)
for r_ in ('cell', 'south_corridor'): room_of(r_)['components']['has_bronze_door'] = False
tick('', [at('cell', 'south_corridor'), fourth, notin(bz, '@anchor')], [mv(bz, '@anchor')], 90); tick('', [at('cell', 'south_corridor'), FL('lcell', 'ne', 4), isin(bz, '@anchor')], [mv(bz, None)], 90)
TURNS_ = t('The key seems to mold itself')
rule('open', 'The bronze door is locked.', bz, [on('bronze_locked')], p=30); rule('open', t('On the other side of the bronze'), bz, [off('bronze_locked'), off('bronze_open')], [setf('bronze_open')], p=31, location='good_cell'); rule('open', 'It is already open.', bz, when=[on('bronze_open')], p=32)
rule('open', 'The bronze door opens.', bz, [off('bronze_locked'), off('bronze_open')], [setf('bronze_open')], p=29); rule('close', 'The bronze door is now closed.', bz, [on('bronze_open')], [setf('bronze_open', False)], p=20); rule('close', 'It is already closed.', bz, when=[off('bronze_open')], p=21)
for v_ in ('unlock', 'lock'): rule(v_, f'What do you want to {v_} the {{said_target}} with?', bz, p=19, free=True)
rule('unlock', 'The key molds itself to the lock but will not turn.', bz, [held('key')], p=70, instrument='key'); rule('unlock', TURNS_, bz, [held('key')], [setf('bronze_locked', False)], p=71, instrument='key', location='good_cell'); rule('unlock', 'It already is.', bz, [held('key'), off('bronze_locked')], p=72, instrument='key', location='good_cell')
rule('go through', '', bz, [on('bronze_open')], [tp('player', 'nirvana')], p=20, location='good_cell')
gate('south_corridor', 'north', (NOWAY, [FL('lcell', 'ne', 4)], 'south_corridor'), ('', [on('bronze_open')], 'cell'), ('The bronze door is closed.', [], 'south_corridor'))
rule('examine', t('The flaming pit is a seemingly'), 'flaming_pit', p=20)
rule('put', "You're not close enough.", '*', p=170, context='flaming_pit')
for r_ in ('parapet', 'north_corridor'): rule('put', t('You cast the')+' {name} '+t('into the pit, where'), '*', [held('@target')], [mv('*', None)], p=171, context='flaming_pit', location=r_); rule('put', t('It would be a pity to end'), 'me', p=172, context='flaming_pit', location=r_)
PO = 'You can see the parapet and sundial from here.'
for r_ in ('cell', 'north_corridor'): rule('examine', PO, 'parapet_obj', p=20, location=r_); rule('examine', PO+' '+t('The dungeon master is there'), 'parapet_obj', [away], p=21, location=r_)
rule('examine', '', 'parapet_obj', ops=[AGAIN], p=19)

# The dial and its button: which cell comes round.
rule('examine', 'The dial points to {flag:pnumb}.', 'sundial', p=20)
dial_ = [{**setf('pnumb', '@number'), 'min': 1, 'max': 8}]; NOSUCH = 'There is no such setting.'
rule('turn', 'The dial now points to {flag:pnumb}.', 'sundial', ops=dial_, p=140, context='@number', refusal=NOSUCH)
rule('turn', "Your bare hands don't appear to be enough.", 'sundial', p=20); rule('turn', 'The dial face only contains numbers.', 'sundial', p=20, context='*')
rule('spin', 'The dial spins and comes to a stop pointing at {flag:pnumb}.', 'sundial', ops=[roll('pnumb', 8)], p=20)
rule('push', 'The button depresses with a slight click, and pops back.', 'dial_button', ops=[setf('cells_turn')], p=20)
Y = Clock(76); turning_ = on('cells_turn')
Y('', [turning_, on('cell_open')], [setf('was_open')]); Y('', [turning_], [setf('cell_open', False), setf('bronze_open', False), setf('cell_new')])
Y('', [on('cell_new'), has('cell', 'seen', True)], [chg('cell', 'seen', True, False)]); Y('', [on('cell_new')], [setf('cell_new', False)])
for n_ in range(1, 9): Y('', [turning_, eq('lcell', n_), eq('pnumb', n_)], [setf('cells_turn', False), setf('door_told')])
from_cell = isin('player', 'cell')
for to_ in ('good_cell', 'prison_cell'): Y('', [turning_, from_cell, has(to_, 'seen', True)], [chg(to_, 'seen', True, False)])
for to_, c_ in (('good_cell', fourth), ('prison_cell', FL('lcell', 'ne', 4))):
    for i_ in LOOSE: Y('', [turning_, from_cell, c_, isin(i_, 'cell')], [mv(i_, to_)])
    Y('', [turning_, from_cell, c_], [tp('player', to_), setf('cells_turned')])
for n_ in range(1, 9):
    objs.append(marker(f'stored_{n_}', reach_inside=True)); by[f'stored_{n_}'] = objs[-1]
    for i_ in LOOSE: Y('', [turning_, off('cells_turned'), eq('lcell', n_), isin(i_, 'cell')], [mv(i_, f'stored_{n_}')])
for n_ in range(1, 9):
    for i_ in LOOSE: Y('', [turning_, off('cells_turned'), eq('pnumb', n_), isin(i_, f'stored_{n_}')], [mv(i_, 'cell')])
for n_ in range(1, 9): Y('', [turning_, eq('pnumb', n_)], [setf('lcell', n_), setf('cells_turn', False), setf('cells_turned', False), setf('door_told')])
tick('You notice that the cell door is now closed.', [on('door_told'), on('was_open')], [setf('was_open', False)], 45); tick('', [on('door_told')], [setf('door_told', False)], 44.9)

# He goes along, and does as he is told.
D('', [isin('player', 'behind_door'), off('master_met')], [setf('master_met'), setf('follows')])
tick('', [isin('player', 'front_door')], [setf('follows', False)], 81)
every('follow', [on('follows'), notin(DM, '@anchor')], ("You notice that the dungeon master doesn't follow you.", [at('prison_cell', 'cell'), on('following')], [setf('following', False)]), ('', [at('prison_cell', 'cell')], []), ('The dungeon master rejoins you.', [off('following')], [setf('following'), mv(DM, '@anchor')]), ('The dungeon master follows you.', [], [mv(DM, '@anchor')]))
rule('examine', t('He is dressed simply in a hood'), DM, p=20); rule('take', '"I\'m willing to accompany you, but not ride in your pocket!"', DM, p=60); rule('give', '"I have no need for those things."', '*', p=170, context=DM)
for v_ in ('attack', 'break'): bold(v_, t('The dungeon master is taken by surprise'), DM, ops=[setf('no_return'), die], p=30)
MS = 'master'
rule('@any', "The dungeon master isn't here.", MS, p=60); rule('examine', 'The dungeon master is standing on the parapet.', MS, [away], p=62, location='cell'); rule('examine', 'The dungeon master is standing on the parapet.', MS, [away], p=62, location='north_corridor')
for r_ in ('prison_cell', 'good_cell'): rule('@any', 'He is not here.', MS, p=61, location=r_); [rule(v_, "He can't hear you.", MS, p=62, location=r_) for v_ in ('hello', 'talk', 'tell', 'answer', 'say')]
objs += [marker('far_dial', 'sundial', None, 'indicator sun dial indicator arrow sundial'), marker('far_button', 'large button', None, 'large button')]; by['far_dial'], by['far_button'] = objs[-2:]
for i_ in ('far_dial', 'far_button'):
    tick('', [at('cell', 'north_corridor'), notin(i_, '@anchor')], [mv(i_, '@anchor')], 90); rule('@any', "You can't see any {said_target} here!", i_, p=95)
for who_ in (DM, MS):
    present = [on('in_dungeon')] if who_ == MS else []
    def order(verb, text, target=None, when=(), ops=(), p=20, **k): rule(verb, text, target, [*present, *when], ops, p=p, who=who_, **k)
    if who_ == MS: rule('@any', "The dungeon master isn't here.", None, [off('in_dungeon')], p=900, who=MS)
    order('@any', '"Do not be foolish! Consider the end of your quest!"', p=1)
    with_him = isin(DM, '@anchor')
    order('follow', "The dungeon master's voice replies, \"You must come here first!\"", p=30); order('follow', 'The dungeon master answers, "I will follow."', None, [with_him], [setf('follows')], p=31)
    for v_ in ('stay', 'wait'): order(v_, 'The dungeon master answers, "I will stay."', None, ops=[setf('follows', False)], p=30)
    NOPE = '"I prefer to stay where I am, thank you."'; order('go', NOPE, p=20); order('go', NOPE, '@passage', p=20); order('go', NOPE, '@absent', p=20)
    GOES_ = [mv(DM, 'parapet'), setf('follows', False)]
    order('go', '"Very well!"', 'parapet_obj', ops=GOES_, p=30); order('go', '"Very well!"', ops=GOES_, p=31, context='parapet_obj'); order('take', '"I will have no use for that, I am afraid."', p=30)
    WISH = '"If you wish," he replies.'
    for v_ in ('push', 'turn', 'spin', 'open', 'close', 'attack'): order(v_, WISH, p=20)
    order('open', WISH+"\nThe door won't budge.", 'dungeon_door', p=40); order('open', t('The dungeon master appears angered'), 'dungeon_door', [on('in_dungeon')], p=41)
    for v_ in sorted(VERBS):
        if v_ != 'go': order(v_, 'The dungeon master seems confused. "I don\'t see any {said_target} here!"', '@absent', p=35)
    for x_, y_ in (('sundial', 'dial_button'), ('far_dial', 'far_button')):
        order('turn', WISH, x_, [away], dial_, p=140, context='@number', refusal=WISH+'\n'+NOSUCH); order('turn', WISH+'\nYou should turn the sundial to something.', x_, [away], p=39); order('spin', WISH, x_, [away], [roll('pnumb', 8)], p=40)
        order('push', WISH, y_, [away], [setf('cells_turn')], p=40)
    order('open', WISH+'\nThe cell door opens.', door_, [off('cell_open')], [setf('cell_open')], p=40); order('close', WISH+'\nThe cell door is now closed.', door_, [on('cell_open')], [setf('cell_open', False)], p=40)
# The end.
tick(t('As you examine your new-found'), [isin('player', 'nirvana')], [setf('won')], 30)

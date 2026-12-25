# ---- the cliff, the chest on its ledge and the man with the rope
VIEW = t('This is a remarkable spot'); LEDGE = t('This is a rock-strewn ledge')
room('cliff', VIEW); room('cliff', VIEW+'\n'+t('A rope is tied to one of'), [on('rope_flag')], 1)
room('cliff_ledge', LEDGE); room('cliff_ledge', LEDGE+'\n'+t('A long piece of rope'), [on('rope_flag')], 1)
ledge = isin('player', 'cliff_ledge'); top = isin('player', 'cliff'); m_ = isin('chest', 'man')
opened = [chg('chest', 'opens', False, True)]
change('chest', reach_inside=False, opens=False); change('man', None, reach_inside=True, hidden=True); change('valuables', 'man')
# On the top.
D('', [top, off('been_ledge')], [roll('rustle')]); D('', [top], [roll('waves'), setf('listening')])
D('You catch, out of the corner of your eye, some movement among the trees.', [on('listening'), off('been_ledge'), upto('rustle', 15)], [setf('listening', False)])
D('You seem to hear, from the southwest, the sounds of the sea.', [on('listening'), upto('waves', 20)]); D('', [on('listening')], [setf('listening', False)])
rule('look in', t('There seems to be nobody'), 'tree', [off('man_seen')], p=20); rule('examine', t('There seems to be nobody'), 'tree', [off('man_seen')], p=20)
for v_ in ('climb up', 'climb'): rule(v_, 'The trunks are too large for you to climb them.', 'tree', p=20)
rule('burn', 'Smokey the Bear puts out both the fire and you.', 'tree', ops=[die], p=20, instrument='*')
rule('cut', t('The bread is crushed'), 'waybread', ops=[mv('waybread', None)], p=20, instrument='sword')
rule('burn', t('The staff is instantly'), 'staff', ops=[mv('staff', None), die], p=20, instrument='torch'); rule('burn', t('The staff is instantly'), 'broken_staff', ops=[mv('broken_staff', None), die], p=20, instrument='torch')
worth('man', ledge)
tick('', [ledge, off('been_ledge')], [setf('been_ledge')], 81)
tick('', [ledge, CAME, off('man_seen'), off('man_flag'), off('man_gone')], [setf('man_in', 6)], 81)
# The rope, seen from above and from below.
for v_ in ('take', 'move', 'pull'): rule(v_, 'The rope is tied to a tree.', 'rope', [on('rope_flag')], p=60)
rule('burn', "The rope won't catch fire.", 'rope', p=20, instrument='*'); rule('untie', 'The rope is very securely tied and cannot be undone.', 'rope', p=20); rule('cut', "The rope is made of pretty tough stuff and won't cut.", 'rope', p=20, instrument='sword')
for v_ in ('climb', 'climb down'): rule(v_, "The rope doesn't lead downward.", 'rope', p=20)
rule('climb up', "There's no tree here suitable for climbing.", 'rope', p=20)
rule('climb down', '', 'cliff_object', [on('rope_flag')], [tp('player', 'cliff_ledge')], p=21, location='cliff'); rule('climb down', 'The fall would kill you.', 'cliff_object', p=20, location='cliff')
rule('jump', 'You should have looked before you leaped.', 'cliff_object', ops=[die], p=20, location='cliff'); rule('jump over', 'You should have looked before you leaped.', 'cliff_object', ops=[die], p=20, location='cliff')
rule('@any', 'The cliff is above you!', 'cliff_object', p=9, location='cliff_ledge')
rule('climb up', "You haven't enough strength to climb the cliff.", 'cliff_object', p=20, location='cliff_ledge'); rule('climb', 'The cliff is above you!', 'cliff_object', p=20, location='cliff_ledge'); rule('climb', "The cliff doesn't lead upward.", 'cliff_object', p=20, location='cliff')
for v_ in ('examine', 'look in'): rule(v_, 'The chest is closed.', 'chest', [off('chest_opened')], p=20)
OVER = 'The {name} goes over the cliff and lands among the rocks below.'
for v_ in ('throw', 'put', 'drop'):
    rule(v_, "You aren't holding the {name}.", '*', p=170, context='cliff_object', location='cliff'); rule(v_, OVER, '*', [held('@target')], [mv('*', 'cliff_ledge')], p=171, context='cliff_object', location='cliff')
    rule(v_, 'The rope is dangling over the side of the cliff already.', 'rope', p=172, context='cliff_object', location='cliff')
    rule(v_, OVER, 'lamp', [held('lamp')], [mv('lamp', None), mv('broken_lamp', 'cliff_ledge')], p=172, context='cliff_object', location='cliff'); rule(v_, OVER, 'staff', [held('staff')], [mv('staff', None), mv('broken_staff', 'cliff_ledge')], p=172, context='cliff_object', location='cliff')
    rule(v_, "You're not holding that!", '*', p=170, context='ledge', location='cliff_ledge'); rule(v_, 'The {name} falls to the base of the cliff below.', '*', [held('@target')], [mv('*', 'cliff_base')], p=171, context='ledge', location='cliff_ledge')
GR = 'global_rope'; tied = on('chest_tied'); friend = on('man_flag'); roped = on('rope_flag')
rule('@any', "You can't see any rope here.", GR, [off('rope_flag')], p=90)
for v_ in ('take', 'move', 'pull', 'climb on'):
    rule(v_, t('A short tug on the rope'), GR, [off('man_flag')], p=60); rule(v_, t('The man scowls'), GR, [friend], p=60)
    rule(v_, 'You grab securely on to the rope.', GR, [friend, m_], [setf('holding_rope')], p=61)
rule('climb up', t('You try to climb the rope'), GR, p=20); rule('climb', "The rope doesn't lead downward.", GR, p=20); rule('climb down', "The rope doesn't lead downward.", GR, p=20)
PLEASED = 'The chest is now tied to the rope.\n'+t('The man above you looks pleased')
LIFTED = [mv('chest', 'man'), setf('chest_tied', False), setf('rope_flag', False), setf('returns_in', 11), setf('man_flag', False), setf('man_waiting', 0)]
reached_ = any_of(isin('chest', '@anchor'), held('chest'))
for a_, b_ in (('chest', GR), (GR, 'chest')):
    rule('tie', 'The chest is now tied to the rope.', a_, [reached_], [setf('chest_tied')], p=60, context=b_); rule('tie', PLEASED, a_, [reached_, friend, off('man_gone')], LIFTED, p=61, context=b_)
for a_, b_ in (('me', GR), (GR, 'me')):
    rule('tie', "You're unable to tie the rope around yourself.", a_, p=60, context=b_); rule('tie', t('The man looks cross'), a_, [friend], p=61, context=b_); rule('tie', '"Just grab onto it!", the man bellows.', a_, [friend, m_], p=62, context=b_)
rule('tie', "You're unable to tie the rope to that.", GR, p=30, context='*'); rule('tie', "You're unable to tie the rope to that.", '*', p=30, context=GR)
rule('untie', "The rope isn't tied to anything.", GR, p=20); rule('untie', 'The chest is now disconnected from the rope.', GR, [tied], [setf('chest_tied', False)], p=21)
rule('go', "You can't go anywhere holding that chest. The rope is tied around it!", '@passage', [held('chest'), tied], p=40, location='cliff_ledge')
tick('', [isin('player', 'cliff_base'), CAME, tied], [setf('chest_tied', False), setf('rope_flag', False), setf('man_in', 0)], 81)
# The chest.
LOCKED = 'The chest is locked and cannot be opened.'
shut_ = off('chest_opened')
for v_ in ('open', 'unlock'):
    bold(v_, LOCKED, 'chest', [shut_], p=60); bold(v_, t('The man calls down to you'), 'chest', [shut_, friend], p=61)
OPENED = [setf('chest_opened'), chg('chest', 'reach_inside', False, True), chg('chest', 'opens', False, True)]
for x_ in ('lamp', 'torch'): rule('put', "It doesn't fit.", x_, [on('chest_opened')], p=170, context='chest')
rule('put', "It doesn't fit. Awfully peculiar, though, since it's where the staff came from.", 'staff', [on('chest_opened')], p=170, context='chest')
for a_, b_ in (('chest', 'rope'), ('rope', 'chest')): rule('tie', "What's the point?", a_, [on('chest_opened')], p=170, context=b_)
# The man, up there.
alarm('man_in', (t('All at once, the chest'), [ledge, any_of(isin('chest', 'cliff_ledge'), held('chest')), tied], [setf('man_seen'), setf('chest_lifted'), *LIFTED]),
    (t('At the edge of the cliff'), [ledge, any_of(isin('chest', 'cliff_ledge'), held('chest'))], [setf('man_flag'), setf('man_seen'), setf('man_new')]))
D('', [friend, off('lifting'), any_of(notin('player', 'cliff_ledge'), m_), notin('man', 'cliff')], [setf('man_flag', False)])
D('', [friend, off('lifting'), off('man_new'), ledge], [add('man_waiting', 1), roll('say', 60), setf('waits')])
D(t('The man looks quite displeased'), [on('waits'), FL('man_waiting', 'gt', 10)], [setf('man_flag', False), setf('waits', False)])
WAITS = [t('The man appears to be getting'), t('Your friend at the cliff top'), t('"Yoo hoo!"'), t('The man on the cliff waves'), t('A few small stones'), t('The man on the cliff clears')]
for x_, w_, o_ in one_of(WAITS, [on('waits')]): D(x_, w_, [setf('waits', False)])
D('', [on('man_new')], [setf('man_new', False)])
alarm('returns_in', (t('A familiar voice calls'), [ledge], [setf('rope_flag'), setf('man_flag'), setf('lifting'), setf('lift_new')]), ('', [], [setf('rope_flag')]))
D('', [on('lifting'), off('lift_new'), notin('player', 'cliff_ledge')], [setf('lifting', False), setf('man_flag', False), mv('chest', 'cliff'), *OPENED, mv('man', None)])
UP = t('The man starts to heave')+'\nThe chest, open and empty, is at your feet.'
D(UP, [on('lifting'), on('holding_rope')], [setf('lifting', False), setf('holding_rope', False), setf('rope_flag'), mv('staff', 'player'), tp('player', 'cliff'), tp('eye', 'cliff'), mv('chest', 'cliff'), mv('man', 'cliff'), *OPENED, setf('leaving'), setf('leave_new')])
D('', [on('lifting'), off('lift_new')], [add('lift_wait', 1)])
D(t('"Well, I don\'t have all day'), [on('lifting'), FL('lift_wait', 'gt', 4)], [setf('lifting', False), setf('man_flag', False), mv('chest', 'cliff'), *OPENED])
D('The man appears impatient. "Are you coming up then, or not?"', [on('lifting'), off('lift_new')]); D('', [on('lift_new')], [setf('lift_new', False)])
tick('', [top, CAME, m_], [setf('returns_in', 0), mv('chest', 'cliff'), *OPENED, setf('rope_flag'), setf('chest_tied', False)], 81)
GOES = [mv('man', None), setf('man_gone'), setf('man_flag', False), setf('rope_flag'), setf('leaving', False)]
D('', [on('leaving'), notin('player', 'cliff')], GOES); D('', [on('leaving')], [roll('dodge')]); goes_ = [on('leaving'), off('leave_new')]
D(t('Your "friend", moving quickly'), [*goes_, upto('dodge', 40)], GOES); D('Your "friend" examines his valuables with great pride.', goes_); D('', [on('leave_new')], [setf('leave_new', False)])
# The man, up here.
spoken('man', t('The man is thoroughly engrossed')); rule('hello', t('He responds cheerfully'), 'man', p=22); rule('examine', t('The man is stocky'), 'man', p=20)
bold('attack', "You wouldn't hurt him with that!", 'man', p=30)
SLAIN = [mv('man', None), mv('valuables', '@anchor'), chg('valuables', 'hidden', True, False), setf('leaving', False), setf('man_gone')]
for how_, x_, c_ in ((dict(instrument='sword'), '', []), ({}, '(with the sword)\n', [held('sword')])):
    rule('attack', x_+t('The man is taken by surprise')+t(', but you finish'), 'man', c_, SLAIN, p=31, **how_)
    rule('attack', x_+t('The man is taken by surprise')+t(', breaking the staff')+t(', but you finish'), 'man', [*c_, near('staff')], [mv('staff', None), mv('broken_staff', '@anchor'), *SLAIN], p=32, **how_)
for v_ in ('take', 'put', 'move', 'pull'): rule(v_, t('The man recoils sharply'), 'valuables', [isin('man', 'cliff')], p=60)
GM = 'global_man'; far_ = [friend]
rule('@any', "You can't see any man here.", GM, [off('man_flag')], p=90); rule('@any', "You can't see any man here.", GM, p=91, location='cliff'); rule('@any', "You've lost him among the trees.", GM, [on('man_gone')], p=92, location='cliff')
rule('give', "You aren't even close to him!", '*', p=170, context=GM); rule('hello', 'The man waves back in a friendly way.', GM, p=22)
spoken(GM, t('He yells back')+' '+t('Just tie the rope')); spoken(GM, t('He yells back')+'"', [on('chest_lifted')], p=21)
for v_ in ('attack', 'break'): bold(v_, "It's unlikely you'll succeed at this distance.", GM, p=30)
rule('throw', 'The {name} '+t('flies upward, but not'), '*', [held('@target')], [mv('*', '@anchor')], p=170, context=GM)

# ---- the Bank of Zork: a curtain of light that leads where one was heading
WALLS = {'viewing_west': ('sewl', 'viewing_east'), 'viewing_east': ('swwl', 'viewing_west'), 'small_room': ('sswl', 'vault'), 'vault': ('snwl', 'small_room')}
BAGS = [o_['entity_id'] for o_ in objs if o_['components'].get('reach_inside') and o_['components'].get('takeable')]
carried = lambda t: any_of(held(t), *(both(isin(t, b), held(b)) for b in BAGS))
def teller(side): return f'You are in a small room, which was used by a bank officer who retrieved safety deposit boxes for the customer. On the north side of the room is a sign which reads "Viewing Room". On the {side} side of the room, above an open door, is a sign reading:\n\nBANK PERSONNEL ONLY\n'
room('teller_west', teller('west')); room('teller_east', teller('east'))
ways[:] = [w_ for w_ in ways if (w_['from_anchor'], w_['passage_name']) not in (('depository', 'east'), ('depository', 'west'))]
for d_, to_ in (('east', 'teller_east'), ('west', 'teller_west')):
    way('depository', d_, 'depository', 'An alarm rings briefly, and an invisible force bars your way.', shown='bank_alarm', key='_barred'); way('depository', d_, to_)
tick('', [on('bank_alarm')], [setf('bank_alarm', False)], -60)
for x_ in ('bills', 'portrait'): tick('', [isin('player', 'depository'), carried(x_)], [setf('bank_alarm')], -61)
# Which way the curtain leads: the way one came in by.
for from_, to_ in (('teller_west', 'viewing_west'), ('teller_east', 'viewing_east'), ('office', 'small_room')):
    tick('', [isin('player', from_)], [setf('curtain_next', to_)], -50)
for r_ in ('viewing_west', 'viewing_east', 'small_room', 'vault'):
    tick('', [isin('player', 'depository'), eq('curtain_next', r_)], [setf('curtain', r_), setf('curtain_next', False)], 94)
THROUGH = 'You feel somewhat disoriented as you pass through...\n'
HOLLOW = 'As you try, your hand seems to go through it.'
for t_ in ('curtain', 'snwl'):
    for r_ in WALLS:
        rule('go through', THROUGH, t_, [eq('curtain', r_)], [setf('wall_open', r_), setf('curtain_in', 12), tp('player', r_)], p=30, location='depository')
for v_ in ('push', 'move', 'take', 'rub'): rule(v_, HOLLOW, 'curtain', p=20)
rule('go through', "You can't go more than part way through the curtain.", 'curtain', p=20)
for v_ in ('attack', 'break'): rule(v_, 'The {said_instrument} goes through it.', 'curtain', p=20, instrument='*')
for v_ in ('throw', 'put'):
    for t_ in ('curtain', 'snwl'):
        for r_ in WALLS: rule(v_, 'The curtain dims slightly as the {name} passes through.', '*', [held('@target'), eq('curtain', r_)], [mv('*', r_), setf('wall_open', r_), setf('curtain', False), setf('curtain_in', 0)], p=160, context=t_, location='depository')
    rule(v_, 'You hit your head against the {name} as you attempt this feat.', '*', [held('@target')], p=159, context='curtain'); rule(v_, "You don't have that!", '*', p=158, context='curtain')
for r_, (wall_, next_) in WALLS.items():
    rule('go through', THROUGH, wall_, [eq('wall_open', r_)], [setf('curtain_next', next_), setf('curtain_in', 0), tp('player', 'depository')], p=30, location=r_)
    for v_ in ('throw', 'put'): rule(v_, 'The {name} passes through the wall and vanishes.', '*', [held('@target'), eq('wall_open', r_)], [mv('*', 'depository'), setf('curtain_in', 0)], p=160, context=wall_, location=r_)
SHUT = 'You hear a faint voice say "Curtain Door Closed."'
alarm('curtain_in', ('A metallic voice says "Hello, Intruder! Your unauthorized presence in the vault of the Bank of Zork has set off all sorts of nasty surprises, most of which are fatal. This message brought to you by the Frobozz Magic Vault Company."', [at('vault')], [setf('wall_open', False), die]),
    (SHUT, [at('small_room'), off('zurich_called')], [setf('wall_open', False), setf('zurich_called'), setf('zurich_in', 4)]), (SHUT, [at('viewing_east', 'viewing_west', 'small_room')], [setf('wall_open', False)]), ('', [], [setf('wall_open', False)]))
GNOME = 'An epicene gnome of Zurich wearing a three-piece suit and carrying a safety deposit box materializes in the room.'
alarm('zurich_in', (GNOME+' He notices the wand and dematerializes speedily.', [at('small_room'), held('wand')], [setf('zurich_leaves_in', 12)]),
    (GNOME+' "You seem to have forgotten to deposit your valuables," he says, tapping the lid of the box impatiently. "We don\'t usually allow customers to use the boxes here, but we can make this ONE exception, I suppose..." He looks askance at you over his wire-rimmed bifocals.', [at('small_room')], [mv('gnome_of_zurich', 'small_room'), setf('zurich_leaves_in', 13)]))
alarm('zurich_leaves_in', ('The gnome looks impatient: "I may have another customer waiting; you\'ll just have to fend for yourself, I\'m afraid." He disappears, leaving you alone.', [at('small_room')], [mv('gnome_of_zurich', None)]), ('', [], [mv('gnome_of_zurich', None)]))
Z_ = 'gnome_of_zurich'; IMPATIENT = 'The gnome appears increasingly impatient.'; gone_ = [mv(Z_, None), setf('zurich_leaves_in', 0)]
spoken(Z_, IMPATIENT); rule('@any', IMPATIENT, Z_, p=10); rule('@any', 'The gnome clutches it possessively.', 'deposit_box', p=20)
bold('attack', 'The gnome says "Well, I never..." and disappears with a snap of his fingers, leaving you alone.', Z_, (), gone_, p=30)
for v_ in ('give', 'throw'):
    rule(v_, '"I wouldn\'t put THAT in a safety deposit box," remarks the gnome with disdain, tossing it over his shoulder, where it disappears with an understated "pop".', '*', [held('@target')], [mv('*', None)], p=30, context=Z_)
    rule(v_, '"You are so very gracious. I really cannot accept." he says. He disappears, a wry smile on his lips.', 'brick', [held('brick'), *BOMB], [mv('brick', 'small_room'), setf('zurich_in', 0), *gone_], p=33, context=Z_)
    for t_ in VALUES: rule(v_, 'The gnome carefully places the {name} in the deposit box. "Let me show you the way out," he says, making it clear he will be pleased to see the last of you. Then, you are momentarily disoriented, and when you recover you are back at the Bank Entrance.\n', t_, [held(t_)], [mv(t_, None), *gone_, tp('player', 'bank_entrance')], p=32, context=Z_)
rule('eat', 'Talk about eating rich foods!', 'bills', p=20)
for f_ in FLAMES: rule('burn', 'Nothing like having money to burn!\nThe {name} catches fire. Unfortunately, you were holding it at the time.', 'bills', [lit(f_), held('bills')], [mv('bills', None), die], p=20, instrument=f_); rule('burn', 'Nothing like having money to burn!\nThe {name} catches fire and is consumed.', 'bills', [lit(f_)], [mv('bills', None)], p=19, instrument=f_)
for v_ in ('examine', 'read'): rule(v_, '              Bank of Zork\n                   VAULT\n                 *722 GUE*\n        Frobozz Magic Vault Company', 'cube', p=20)
by['cube']['components']['aliases'] = ['stone large vault cube letter letters lettering']

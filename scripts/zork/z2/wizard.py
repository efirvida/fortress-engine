# ---- the lizard on the door
L_ = 'door_keeper'; fed = on('guardian_fed'); awake = off('guardian_fed')
COBWEBS = 'This room is cobwebby and musty, but tracks in the dust show that it has seen visitors recently. At the south end of the room is a stained and battered (but very strong-looking) door. To the north, a corridor exits.'
for open_, oc_, op_ in (('', [], 0), ('\nThe door is open.', [on('wiz_open')], 4)):
    for t_, c_, p_ in (('Imbedded in the door is a nasty-looking lizard head, with sharp teeth and beady eyes. The eyes move to watch you approach.', [], 0), ('Imbedded in the door is a nasty-looking lizard head, with sharp teeth and beady eyes. The lizard is sniffing at you.', [held('candy')], 1), ('A sleepy-looking lizard head is mounted on the door.', [fed], 2)):
        room('guardian_room', COBWEBS+open_+'\n'+t_, [*oc_, *c_], op_+p_)
ENTRY = "You are standing in the entry hall of the Wizard's Workshop. Dark corridors lead west and south from here. The corridor to the west smells slightly of incense or candle smoke."
room('wizards_workshop', ENTRY); room('wizards_workshop', ENTRY+' The workshop door is open.', [on('wiz_open')], 1)
rule('wake', "Try as you may, you can't wake it.", L_, [fed], p=30)
rule('give', 'The lizard wolfs down the {name}, crunching greedily.', '*', [mine_ := held('@target')], [mv('*', None)], p=30, context=L_)
rule('give', 'The guardian greedily wolfs down the candy, including the package. (It seemed to enjoy the grasshoppers particularly.) It then becomes quiet and its eyes close. (Lizards are known to sleep a long time while digesting their meals.)', 'candy', [held('candy')], [mv('candy', None), setf('guardian_fed')], p=31, context=L_)
rule('give', 'The lizard sniffs it experimentally, then looks at you angrily, hissing and snapping.', 'flask', [held('flask')], p=31, context=L_)
rule('give', "The guardian greedily wolfs it down. After a while, you hear a very small pop and the guardian's eyes bulge out. It hisses nastily at you.", 'brick', [held('brick'), *BOMB], [mv('brick', None)], p=31, context=L_)
for s_ in SPHERES.values(): rule('give', 'The guardian greedily gobbles the sphere, but finds it unchewable. He then tries repeatedly to swallow it whole, with disappointing results. Finally, he spits it on the ground.', s_, [held(s_)], [mv(s_, '@anchor')], p=31, context=L_)
rule('give', 'He is asleep, at least for the moment.', '*', [mine_, fed], p=35, context=L_)
for v_ in ('attack', 'break'): bold(v_, "The guardian seems impervious to your attack. In fact, your blows don't even seem to be landing.", L_)
W_ = 'wiz_door'; BITES = 'The lizard door keeper comes awake and bites at your hand. You jerk away just in time.'
rule('open', 'The door is locked!', W_, p=20); door(W_, 'wiz_open', 'The door creaks open.', 'The door reluctantly closes.', [on('wiz_unlocked')], p=21); rule('open', 'The lizard comes to life and snaps at you as you reach for the handle.', W_, [awake], p=30)
rule('unlock', "That won't unlock it.", W_, p=20, instrument='*'); rule('unlock', 'The key turns and the bolt clicks. The door is unlocked.', W_, ops=[setf('wiz_unlocked')], p=21, instrument='gold_key'); rule('unlock', 'It is already!', W_, [on('wiz_unlocked')], p=22, instrument='*')
rule('unlock', BITES, W_, [awake], p=30, instrument='*'); rule('unlock', BITES+' You drop the key, though.', W_, [awake, held('gold_key'), upto('quip', 12)], [mv('gold_key', 'guardian_room')], p=31, instrument='*'); rule('unlock', BITES+' The guardian does get the key, though. It grins maniacally.', W_, [awake, FL('quip', 'gt', 57)], [mv('gold_key', None)], p=32, instrument='gold_key')
rule('unlock', 'What do you want to unlock the {said_target} with?', W_, p=19, free=True); rule('lock', 'What do you want to lock the {said_target} with?', W_, p=19, free=True)
rule('lock', "That won't lock it.", W_, p=20, instrument='*'); rule('lock', 'The door is now locked.', W_, ops=[setf('wiz_unlocked', False)], p=21, instrument='gold_key'); rule('lock', 'It is locked already.', W_, [off('wiz_unlocked')], p=22, instrument='*')
for a_, b_ in (('guardian_room', 'wizards_workshop'), ('wizards_workshop', 'guardian_room')): rule('go through', '', W_, [on('wiz_open')], [tp('player', b_)], p=20, location=a_); rule('go through', 'The door partly covered in cobwebs is closed.', W_, [off('wiz_open')], p=20, location=a_)

# ---- the workroom, the trophies, the tank
for t_ in ('arcana', 'mortar'): rule('take', 'The stuff on the bench appears to be so much junk, and you decide that it would only get in your way if you took it.', t_, p=200)
for t_ in ('owl', 'degree', 'wands', 'trophy_sword', 'trophy_bottles'):
    for v_ in ('take', 'rub'): rule(v_, 'As your fingers near it, you get a nasty shock (but fortunately not a fatal one).', t_, p=200)
CASES = ('wizard_case', 'global_wizard_case')
for t_ in CASES:
    for v_ in ('open', 'close', 'take', 'break'): bold(v_, 'The case is protected by a fearful spell. You cannot touch it in any way.', t_, p=200)
change('wizard_case', opens=False, reach_inside=False)
for v_, t_ in (('@scene', '{here}\nThe {name} contains:\n{inside:@listed|newest}'), ('examine', 'The {name} contains:\n{inside:@listed|newest}'), ('look in', 'The {name} contains:\n{inside:@listed|newest}')): rule(v_, t_, 'wizard_case', p=20)
rule('@scene', '{here}', 'wizard_case', [empty('wizard_case')], p=21); rule('examine', 'The {name} is empty.', 'wizard_case', [empty('wizard_case')], p=21); rule('look in', 'The {name} is empty.', 'wizard_case', [empty('wizard_case')], p=21)
STANDS_ = ('stand_1', 'stand_2', 'stand_3'); TRIO = tuple(SPHERES.values())
for s_ in (*STANDS_, 'stand_4'): rule('take', 'The {name} is firmly attached to the bench.', s_, p=200)
for i_, (s_, p_) in enumerate(zip(STANDS_, TRIO)):
    others = [isin(TRIO[j], STANDS_[j]) for j in range(3) if j != i_]
    rule('put', 'Done.\nAs you place the {name} in the {said_context}, a low humming noise begins, and you can feel the hairs on the back of your neck begin to stand up. The three spheres begin to vibrate, faster and faster, as the noise becomes higher and higher pitched. Three puffs of smoke, one red, one blue, one white, rise up from empty stands. The spheres are gone! But in the center of the triangle formed by the stands is now a black stand of obsidian in which rests a strange black sphere.',
        p_, [held(p_), *others], [*(mv(x_, None) for x_ in TRIO), mv('stand_4', 'workbench')], p=170, context=s_)
A_ = 'aquarium'; broken = on('tank_broken'); change(A_, opens=False)
rule('look in', 'In the aquarium is a baby sea-serpent who eyes you suspiciously. His scaly body writhes about in the huge tank.', A_, [isin('serpent', A_)], p=20)
for v_ in ('go through', 'board', 'climb in'): rule(v_, '', A_, ops=[tp('player', 'in_aquarium')], p=20)
rule('@stands', '', '*', p=-9)
for s_ in STANDS_: rule('@stands', ON_IT, s_, [any_of(*(isin(t_, s_) for t_ in LOOSE))], p=1)
bare_ = [notin(t_, 'workbench') for t_ in (*LOOSE, 'stand_4')]
rule('@scene', '{inside:@stands|newest}', 'workbench', bare_, p=30); rule('examine', 'The {name} is empty.', 'workbench', [*(notin(t_, 'workbench') for t_ in (*LOOSE, 'stand_4'))], p=30)
SPLASH = 'You drop into the aquarium with a splash (which attracts the serpent). He greedily eats you. He\'s just a baby, after all, and needs all the food he can get.'; CUT = "Oh dear, you have cut yourself severely on the broken glass. I'm afraid you've bled to death."
into_ = [isin('player', 'in_aquarium'), off('gaze')]
tick('', into_, [setf('drowning')], 98); tick(SPLASH, [on('drowning'), isin('serpent', A_)], [die], 53); tick(CUT, [on('drowning'), off('dying')], [die], 52.9); tick('', [on('drowning')], [setf('drowning', False), tp('player', 'aquarium_room')], 52.8)
SANDY = 'There is a sandy floor here, and your vision seems murky and blurred. The wall you are looking at is nicely dressed stone.'
room('in_aquarium', SANDY); room('in_aquarium', SANDY+'\nWhile you watch a shadow seems to pass overhead.', [isin('serpent', A_), upto('quip', 15)], 1); room('in_aquarium', SANDY+'\nThe head of some horrible serpent pokes into view, its beady green eyes almost seeming to see you.', [isin('serpent', A_), FL('quip', 'gt', 57)], 1)
SHATTER = 'The {it} shatters the glass wall of the aquarium, spilling out an impressive amount of salt water and wet sand. It also spills out an extremely annoyed sea serpent who bites angrily at the {it}, and then at you. He is having difficulty breathing, and he seems to hold you responsible for his current problem.'
LUCKY = ' He tries to slither across the stone floor towards you. Fortunately, he expires mere inches away from biting off your foot. A clear crystal sphere sits amid the sand and broken glass on the bottom of the aquarium.'
smash = [mv('serpent', None), mv('palantir_3', A_), setf('tank_broken'), mv('dead_serpent', 'aquarium_room')]
rule('throw', 'The {name} bounces harmlessly off the glass.', '*', [held('@target')], [mv('*', '@anchor')], p=50, context=A_)
for v_ in ('attack', 'break'): rule(v_, 'The {said_instrument} bounces harmlessly off the glass.', A_, p=50, instrument='*')
for t_ in LOOSE:
    weapon_ = t_ in WEAPONS
    if weapon_ or by[t_]['components'].get('weight', 5) > 10:
        it_ = SHATTER.replace('{it}', by[t_]['name'])
        rule('throw', it_+LUCKY, t_, [held(t_)], [mv(t_, '@anchor'), *smash], p=400 if t_ == 'lamp' else 52, context=A_)
        for v_ in ('attack', 'break'): rule(v_, it_+' He manages to rend you limb from limb before he drowns in the air.\nI guess you were too careless.', A_, [held(t_)], [mv(t_, '@anchor'), *smash, die], p=52, instrument=t_)
        if weapon_: rule('break', f"(with the {by[t_]['name']})\n"+it_+' He manages to rend you limb from limb before he drowns in the air.\nI guess you were too careless.', A_, [held(t_)], [mv(t_, '@anchor'), *smash, die], p=40+WEAPONS.index(t_))
rule('throw', 'The flask shatters, and poison gas fills the room!', 'flask', [held('flask')], [mv('flask', '@anchor'), die], p=301, context=A_)
rule('throw', 'The aquarium is already broken!', '*', [held('@target'), broken], [mv('*', '@anchor')], p=310, context=A_)
for v_ in ('attack', 'break'): rule(v_, 'The aquarium is already broken!', A_, [broken], p=60, instrument='*')
change('palantir_3', None, hidden=False); by['palantir_3']['spatial_anchor'] = 'in_aquarium'
SHATTERED = 'A shattered aquarium fills the northern half of the room.'
for t_, c_, p_ in (('{here}\nThe aquarium contains:\n  A baby sea serpent', [isin('serpent', A_)], 20), (SHATTERED, [broken], 21), (SHATTERED+'\nThe aquarium contains:\n{inside:@listed|newest}', [broken, any_of(*(isin(x_, A_) for x_ in LOOSE))], 22)): rule('@scene', t_, A_, c_, p=p_)
spoken('serpent', 'The serpent only stares hungrily at you.')
for v_ in ('attack', 'break'): bold(v_, "He swims towards you with a powerful stroke of his flippers, dagger-like teeth dripping. Fortunately, he doesn't want to crash into the aquarium wall, and contents himself with splashing you with water.", 'serpent')
rule('put', 'Impossible for many reasons.', 'serpent', p=180, context='*'); rule('take', 'He takes you instead. *Uurrp!*', 'serpent', ops=[die], p=200); rule('give', 'He takes you instead. *Uurrp!*', '*', ops=[die], p=200, context='serpent')
rule('take', "This may only be a baby sea serpent, but it's as big as a small whale.", 'dead_serpent', p=200)
QUARTERS = ('sparsely furnished and almost monkish in its austerity.', 'an opulently furnished seraglio out of an Arabian folktale.', 'decorated in the Louis XIV style.', 'overhung with palm-trees and lianas. The only furniture is a hammock.', 'constructed of delicate and wispy cloud-stuffs.', 'furnished in plastic and metal and looks like the control deck of a spaceship.', "a suburban bedroom out of the 1950's, complete with bunk beds.", 'a dank and dimly lighted cave, its floor piled with furs and old bones.')
objs.append(marker('quarters', at='wizards_quarters'))
for i_, t_ in enumerate(QUARTERS): room('wizards_quarters', 'This is where the Wizard of Frobozz lives. The room is '+t_, [eq('decor', i_+1)], 1); rule('@flash', '\nThis is where the Wizard of Frobozz lives. The room is '+t_, 'quarters', [eq('decor', i_+1)], p=20)
room('wizards_quarters', 'This is where the Wizard of Frobozz lives. The room is '+QUARTERS[0])
tick('', [], [roll('decor', 8)], -90)

# ---- the demon
G2 = 'genie'; called = on('genie_called'); paid = on('genie_ready'); leave = [mv(G2, None), setf('genie_gone')]
DEPARTS = '\nThe genie departs, his agreement fulfilled.'
rule('put', 'A cold wind blows outward from the sphere. The candles flicker, and a low moan, almost inaudible, is heard. It rises in volume and pitch until it becomes a high-pitched keening. A dim shape becomes visible in the air above the sphere. The shape resolves into a large and somewhat formidable looking demon. He looks around, tests the walls of the pentagram experimentally, then sees you! "Hmm, a new master..." he says under his breath. "Greetings, oh master! Wouldst desire a service, as our contract stateth? For some pittance of wealth, some trifle, I will gratify thy desires to the utmost limit of my powers, and they are not inconsiderable." He makes a pass with his massive arms and the walls begin to shake a little. Another pass and the shaking stops. "A nice effect... I find it makes for a better relationship to give such a demonstration early on." He grins vilely.',
    'palantir_4', [held('palantir_4')], [mv('palantir_4', None), mv(G2, 'pentagram_room'), setf('genie_called')], p=170, context='pentagram')
for v_ in ('go through', 'board', 'climb in', 'climb on'): rule(v_, 'You try to enter the pentagram, but are forced back by an invisible power.', 'pentagram', p=20)
rule('hello', 'The genie grins demonically, but says nothing.', G2, p=30)
for v_ in ('exorcise', 'attack', 'break'): bold(v_, 'The demon laughs uproariously.', G2, p=30)
rule('give', 'The demon gladly takes the {name} and smiles balefully, revealing enormous fangs.', '*', [held('@target')], [mv('*', None)], p=30, context=G2)
rule('give', '"I fear that this violates my contract, oh foolish one. Thus, I am free to depart."', 'brick', [held('brick'), *BOMB], [mv(G2, None), setf('genie_gone')], p=31, context=G2)
# What he answers goes by how many treasures there are, with those in the cabinet.
count_ = Clock(93); count_('', [off('genie_ready')], [setf('hoard', 0)])
for t_ in VALUES: count_('', [off('genie_ready'), isin(t_, 'wizard_case')], [add('hoard', 1)])
for n_ in range(10, 0, -1): count_('', [off('genie_ready'), FL('genie_hoard', 'gte', n_)], [add('hoard', 1)])
for t_ in VALUES:
    if t_ != 'sword': change(t_, treasure=True)
MADMAN = '\nThe Wizard looks at you as if you are a madman. He tears his beard and stares at you fearfully.'
ENOUGH = "This will do for my fee. 'Tis a paltry hoard, but as you have done me a small service by loosing me from this wizard, it will suffice."
for n_, t_ in enumerate(("Most fine, master! But 'tis not enough. I will do a great service, and are not great services bought at great price?", 'Very nice, but not enough!', 'Ah, truly magnificent! Keep them coming.', 'Almost halfway there, oh worthy one!', 'Oh, such beauty! Your generosity almost overwhelms me!', 'Truly I shall do thee a wonderful service when thou hast finished!', 'Truly you are most generous! But still, this is yet not enough.', 'A fine gift, mighty one, you have almost reached my fee.', 'Wondrous fine, master! But one treasure is yet to be given!', ENOUGH)):
    t_ = f'"{t_}"'+(MADMAN if n_ == 7 else ''); so_far = [eq('hoard', n_) if n_ < 9 else FL('hoard', 'gte', 9)]
    fee = [add('genie_hoard', 1), add('hoard', 1), add('score', 2), *([setf('genie_ready')] if n_ == 9 else [])]
    rule('give', t_, '*', [held('@target'), has('@target', 'treasure', True), *so_far], [mv('*', None), *fee], p=32, context=G2)
    for x_, c_, p_ in (('The genie frowns briefly, then opens the box. He smiles horribly.', [], 33), ('The genie frowns briefly, then looks inside the box. He smiles horribly.', [has('iron_box', 'reach_inside', True)], 34)):
        rule('give', x_+'\n'+t_, 'iron_box', [held('iron_box'), isin('violin', 'iron_box'), *c_, *so_far], [mv('iron_box', None), mv('violin', None), *fee], p=p_, context=G2)
def demon(verb, text, target=None, when=(), ops=(), p=20, **k): rule(verb, text, target, [paid, *when], ops, p=p, who=G2, **k)
UNPAID = '"My fee is not paid! I perform no tasks for free! We demons have a strong union these days."'
rule('@any', UNPAID, None, [off('genie_ready')], p=900, who=G2); rule('go', UNPAID, '@passage', [off('genie_ready')], p=900, who=G2)
SORRY = '"Apologies, oh master, but even for such a one as I this is not possible." He seems somewhat chagrined to have to admit this.'
demon('@any', SORRY, p=1); demon('go', SORRY, '@passage'); demon('hello', 'The genie grins demonically, but says nothing.', '@none', p=901); rule('hello', 'The genie grins demonically, but says nothing.', '@none', p=902, who=G2)
for v_ in sorted({*VERBS, 'give me'}): demon(v_, 'The demon seems confused. "I don\'t see any {said_target} here!"', '@absent', p=2)
MENHIRS = ('global_menhir', 'menhir')
for m_ in MENHIRS:
    demon('move', 'The demon is gone for a moment. "A trifle... My little finger alone was enough."'+DEPARTS, m_, ops=[setf('menhir_position', 1), *leave], p=30)
    demon('take', 'The demon flashes away for a second. "I have little use for such a thing, but perhaps as a doorstop..."'+DEPARTS, m_, ops=[mv('menhir', 'void'), setf('menhir_position', 2), *leave], p=30)
demon('take', '"I fear that I cannot take such a thing."', '*', p=20); demon('take', 'The demon snaps his fingers, the {name} spins wildly in the air in front of him, then he and it depart.', '*', [has('@target', 'takeable', True)], [mv('*', None), *leave], p=21)
demon('take', '"This I do gladly, oh fool!" cackles the demon gleefully. He stretches out an enormous hand towards the wand and taking it like a toothpick (this is a large demon), points it at himself. "Free!" he commands, and the demon and his wand vanish forever.', 'wand', ops=[mv('wand', None), *leave], p=31)
HEARS = '"I hear and obey!" says the demon. He stretches out an enormous hand towards the wand. The Wizard is unsure what to do, pointing it threateningly at the demon, then at you. "Fudge!" he cries, but aside from a strong odor of chocolate in the air, there is no effect. The demon plucks the wand out of his hand (it\'s about toothpick-size to him) and gingerly lays it before you. He fades into the smoke, which disperses. The wizard runs from the room in terror.'
lay = [mv('wand', 'pentagram_room'), chg('wand', 'hidden', True, False), mv('wizard', None)]
for v_, k_ in (('give', dict(context='me')), ('give me', {})):
    demon(v_, '"Were it possible, this would be my fondest wish, but alas..."', '*', p=170, **k_); demon(v_, 'The {name} appears before you and settles to the ground.'+DEPARTS, '*', [has('@target', 'takeable', True)], [mv('*', 'pentagram_room'), *leave], p=171, **k_)
    demon(v_, HEARS, 'wand', ops=[*lay, *leave], p=181, **k_)
    for m_ in MENHIRS: demon(v_, 'He waves his hands, and the menhir drops softly at your feet.'+DEPARTS, m_, ops=[mv('menhir', 'pentagram_room'), setf('menhir_position', 3), setf('menhir_moved'), *leave], p=181, **k_)
for v_ in ('attack',):
    for k_ in ({}, dict(instrument='*')):
        demon(v_, '"I know no way to kill a {name}."', '*', p=20, **k_)
        for c_ in ('global_cerberus', 'cerberus'): demon(v_, '"This may prove taxing, but we\'ll see. Perhaps I\'ll tame him for a pup instead." The demon disappears for an instant, then reappears. He looks rather gnawed and scratched. He winces. "Too much for me. Puppy dog, indeed. You\'re welcome to him. Never did like dogs anyway... Any other orders, oh beneficent one?"', c_, p=30, **k_)
        demon(v_, 'The demon grins hideously. "This has been my desire e\'er since this charlatan bent me to his service. I perform this deed with pleasure!" The demon forms himself back into a cloud of greasy smoke. The cloud envelops the Wizard, who waves his wand fruitlessly, mumbling various phrases which begin with "F". A horrible scream is heard, and the smoke begins to clear. Nothing remains of the Wizard but his wand.'+DEPARTS, 'wizard', ops=[*lay, *leave], p=30, **k_)
        demon(v_, '"Foolish mortal, if you insist..." The demon crushes you with one blow of his enormous hand.', 'me', ops=[*leave, die], p=30, **k_)
TERMS = '. The terms of my contract are explicit on this matter, learned one. Surely you would not wish to violate my contract?" He licks his lips with a forked tongue like a snake\'s. "The penalty clauses are ... hmm ... devilish."'
for v_, t_ in (('find', 'answer questions'), ('examine', 'perform such menial tasks')):
    for x_ in ('*', '@none', '@absent'): demon(v_, '"I am not permitted to '+t_+TERMS, x_, p=30)
for t_ in CASES:
    for v_ in ('break', 'open'): demon(v_, 'The demon smashes the case into smithereens. Everything in it smashes as well.', t_, ops=[mv('wizard_case', None), mv('broken_case', 'trophy_room'), setf('case_smashed')], p=30)
for t_ in VALUES: tick('', [on('case_smashed'), isin(t_, 'wizard_case')], [mv(t_, None)], 92)

# ---- the Wizard of Frobozz
Z2 = 'wizard'; here_z = isin(Z2, '@anchor')
change(Z2, opens=False, reach_inside=True); change('wand', hidden=True); rule('@scene', '{here}', Z2, p=12)
# Whoever takes orders hears «me» and the rest that is always at hand.
change('self', portable=True); LISTEN = ('robot', G2, Z2)
tick('', [any_of(*(isin(a_, '@anchor') for a_ in LISTEN)), notin('self', '@anchor')], [mv('self', '@anchor')], 89)
tick('', [*(notin(a_, '@anchor') for a_ in LISTEN), notin('self', 'player')], [mv('self', 'player')], 89)
CONSIDERS = 'The Wizard considers your statement carefully. His expression indicates he regards it as fanciful.'
rule('@any', CONSIDERS, None, p=20, who=Z2); rule('go', CONSIDERS, '@passage', p=20, who=Z2); rule('give', 'The Wizard replies "Foolishment!"', '*', p=30, who=Z2); rule('give', 'The Wizard replies "Foolishment!"', '*', p=180, who=Z2, context='*'); rule('give me', 'The Wizard replies "Foolishment!"', '*', p=30, who=Z2)
rule('hello', 'The Wizard seems surprised, much as you might be if a dog talked.', Z2, p=30); rule('hello', 'The Wizard seems surprised, much as you might be if a dog talked.', '@none', p=30, who=Z2)
rule('give', '"Thank you."', '*', [held('@target')], [mv('*', None)], p=30, context=Z2); rule('give', '"Thank you." As the Wizard places the {name} under his robe, the room becomes dark.', 'lamp', [held('lamp'), lit('lamp'), has('@anchor', 'dim', True)], [mv('lamp', None)], p=31, context=Z2)
rule('give', '"Hmm..." The Wizard mutters something, then waves his wand over the bomb. It transforms into a bouquet of flowers. Both Wizard and flowers disappear.', 'brick', [held('brick'), *BOMB], [mv('brick', None), mv(Z2, None)], p=31, context=Z2); rule('give', 'The wizard accepts this final folly resignedly.', 'brick', [held('brick'), *BOMB, called], [mv('brick', '@anchor')], p=32, context=Z2)
rule('@scene', 'A dejected and fearful Wizard watches from the corner.', Z2, [paid], p=20)
for v_ in ('attack', 'break'):
    FEARS = 'The Wizard retreats, waving his wand and chanting. He says "Fear!"\n'
    bold(v_, FEARS+'You are suddenly terrified. The Wizard seems huge and terrible, looming over you. You flee, terrified. He chuckles, snaps his fingers, and disappears.\n', Z2, (), [mv(Z2, None), setf('spell', 3), setf('wizard_in', 10), setf('stray')], p=30)
    bold(v_, FEARS+'Nothing happens! With a terrified glance at the demon, the wizard runs past you and out of the room.', Z2, [isin(G2, 'pentagram_room')], [mv(Z2, None)], p=31)
for v_ in ('take', 'put', 'give'):
    for c_ in ({}, dict(context='*')): rule(v_, 'The Wizard snatches it away.', 'wand', [isin('wand', Z2), here_z], p=320, **c_)
rule('@listed', '', 'wand', [isin('wand', Z2)], p=99)
rule('take', 'The Wizard snatches the wand away, muttering the word "Float" at the robot. Unfortunately he has no floating-point processor and dies in a vain attempt to divide 4.85 by 3.62.'+FRIES, 'wand', [isin('wand', Z2)], [mv('robot', None)], p=320, who='robot')
SPELLS = ('Feeble', 'Fumble', 'Fear', 'Filch', 'Freeze', 'Fall', 'Ferment', 'Fierce', 'Float', 'Fireproof', 'Fence', 'Fantasize')
FEEBLE, FUMBLE, FEAR, FILCH, FREEZE, FALL, FERMENT, FIERCE, FLOAT, PROOF, FENCE, FANTASIZE = range(1, 13)
under = lambda n: eq('spell', n)
DROPS = [low(r_) for r_ in ROOMS if 'NONLANDBIT' in T[r_]['FLAGS'] and r_ not in ('WELL-BOTTOM', 'VOLCANO-BOTTOM', 'WELL-TOP')]
D('', [eq('wizard_in', 1)], [setf('wizard_in', 4), setf('wizard_now'), *(roll(f'fate_{i}') for i in range(1, 9)), roll('fate_spell', 12), roll('fate_word', 12)]); D('', [FL('wizard_in', 'gt', 1), off('wizard_now')], [add('wizard_in', -1)])
D('', [off('wizard_set')], [setf('wizard_set'), setf('wizard_in', 3)])
now_ = on('wizard_now'); stop_ = setf('wizard_now', False)
D('', [now_, on('dead')], [stop_])
D('You plunge to the bottom of the shaft as the spell wears off.', [now_, under(FLOAT), at('well_top')], [stop_, setf('spell', 0), die])
D('As the spell wears off, you find yourself making a half-gainer towards the bottom of the volcano.', [now_, under(FLOAT), at(*DROPS)], [stop_, setf('spell', 0), die])
for n_, t_ in ((FEEBLE, 'You feel more energetic now.'), (FEAR, "You suddenly decide that the Wizard isn't that terrifying..."), (FREEZE, 'Your little finger begins to twitch, and then your whole body is free again.'), (FERMENT, 'Your head is clearer now.'), (FIERCE, 'You feel cooler and less angry now.'), (FLOAT, 'You sink quietly down again.')): D(t_, [now_, under(n_)], [stop_, setf('spell', 0), *([setf('strength', 1)] if n_ == FEEBLE else [])])
D('', [now_, FL('spell', 'gt', 0)], [stop_, setf('spell', 0)])
ARRIVES = 'Suddenly the Wizard materializes in the room. He is astonished by what he sees: his servant in deep conversation with a common adventurer! He draws forth his wand, waves it frantically, and incants "Frobizz! Frobozzle! Frobnoid!" The demon laughs heartily. "You no longer control the Black Crystal, hedge-wizard! Your wand is powerless! Your doom is sealed!" The demon turns to you, expectantly.'
D(ARRIVES, [now_, called, at('pentagram_room'), notin(Z2, 'pentagram_room')], [stop_, setf('wizard_in', 0), mv(Z2, 'pentagram_room')]); D('', [now_, called], [stop_, setf('wizard_in', 0), mv(Z2, 'pentagram_room')])
D('In the darkness you hear the voice of the Wizard. "Dear me, you seem to have gotten into quite a pickle." He chuckles. "Fluoresce!" he incants. It is no longer dark.', [now_, DARK, FL('oil', 'gte', 650), FL('score', 'gt', 200)], [stop_, chg('self', 'light', False, True)])
change('self', light=False)
D('The Wizard vanishes.', [now_, here_z, has('@anchor', 'dim', False), upto('fate_1', 80)], [stop_, mv(Z2, None)]); D('The Wizard vanishes.', [now_, here_z, near('lamp'), lit('lamp'), upto('fate_1', 80)], [stop_, mv(Z2, None)])
D('', [now_, on('wizard_out'), upto('fate_1', 80)], [stop_, mv(Z2, None)])
D('', [now_, FL('fate_2', 'gt', 10)], [stop_])
D('', [now_], [setf('blind', False)]); D('', [now_, DARK], [setf('blind')]); sees_ = off('blind'); blind_ = on('blind')
for t_, c_ in (('You feel a slight outrush of air as something moves nearby.', [blind_]), ('A huge and terrible wizard appears before you, as large as the largest tree! He looks down on you as you would look upon a gnat!', [at('posts_room', 'pool_room')]), ('The Wizard appears, floating nonchalantly in the air beside you. He grins sideways at you.', [at(*DROPS, 'well_top', 'well_bottom', 'volcano_bottom')]),
    ('A strange little man in a long cloak appears suddenly in the room. He is wearing a high pointed hat embroidered with astrological signs. He has a long, stringy, and unkempt beard.', [])): D(t_, [now_, off('wizard_seen'), *c_], [setf('wizard_seen')])
D('', [now_], [setf('wizard_seen', False)])
D('The Wizard notices that you carry the Black Crystal, and with an unseemly haste, he disappears.', [now_, held('palantir_4'), sees_], [stop_]); D('You feel a sudden inrush of air as though something disappeared.', [now_, held('palantir_4')], [stop_])
D('He mutters something (muffled by his beard) and disappears as suddenly as he came.', [now_, upto('fate_3', 20), sees_], [stop_]); D('You hear low, confused muttering.', [now_, upto('fate_3', 20)], [stop_])
D('', [now_], [setf('ward', 0)])
for s_ in TRIO: D('', [now_, held(s_)], [add('ward', 1), add('fate_4', 20)])
D('The Wizard draws forth his wand and waves it in your direction. It begins to glow with a faint blue glow.', [now_, sees_]); D('Suddenly, illuminated by the faint blue glow of a magic wand pointed in your direction, you see the Wizard!', [now_, blind_])
D('', [now_, upto('fate_4', 80)], [setf('casting')]); casting = on('casting')
D('There is a loud crackling noise. Blue smoke rises from out of the Wizard\'s sleeve. He sighs and disappears.', [now_, off('casting'), upto('fate_5', 50)], [stop_])
for n_, s_ in enumerate(SPELLS): D(f'The Wizard incants "{s_}!" but nothing happens. He shakes the wand. Nothing happens. With a slightly embarrassed glance in your direction, he vanishes.', [now_, off('casting'), upto('fate_6', 50), eq('fate_word', n_+1)], [stop_])
D('The Wizard seems about to say something, but thinks better of it, and peers at you from under his bushy eyebrows.', [now_, off('casting')], [stop_, mv(Z2, '@anchor')])
for w_ in range(4):  # the more spheres one has, the sooner it wears off
    D('', [casting, eq('ward', w_)], [roll('fate_7', 30-5*w_)])
D('', [casting], [setf('wizard_in', 5)])
for n_ in range(1, 31): D('', [casting, FL('fate_7', 'gte', n_)], [add('wizard_in', 1)])
for n_, s_ in enumerate(SPELLS): D(f'The Wizard, in a deep and resonant voice, speaks the word "{s_}!" He then vanishes, cackling gleefully.', [casting, upto('fate_8', 75), eq('fate_spell', n_+1)])
D('The Wizard, almost inaudibly, whispers a word beginning with "F," and then disappears, chuckling nastily.', [casting, FL('fate_8', 'gt', 75)])
for n_, t_ in ((FEEBLE, 'All at once you feel very tired.'), (FEAR, 'You look at the Wizard in terror. You scramble away, trying to get as far as possible from him.'), (FREEZE, "Your limbs suddenly feel like they have turned to stone. You can't move a muscle."), (FERMENT, 'You begin to feel lightheaded.'), (FIERCE, 'You rush at the Wizard, intending to tear him limb from limb.')): D(t_, [casting, eq('fate_spell', n_)])
cast = lambda n: [casting, eq('fate_spell', n)]
for v_, (n_, in_) in VEHICLES.items():
    TUMBLE = f'You suddenly fall headlong out of the {n_} as though someone had flipped it over.'
    D(TUMBLE+'\nYou plummet to the bottom of the shaft.', [*cast(FALL), in_, at('well_top')], [setf('seat', False), die]); D(TUMBLE+'\nYou make a rather messy swan dive to the bottom of the volcano.', [*cast(FALL), in_, at(*DROPS)], [setf('seat', False), die]); D(TUMBLE, [*cast(FALL), in_], [setf('seat', False)])
    D(f'You rise majestically out of the {n_}, coming to a stop about five feet above it and to one side.', [*cast(FLOAT), in_], [setf('seat', False), setf('rose')]); D(f"You cower in the corner of the {n_}, hoping the wizard won't see you.", [*cast(FEAR), in_])
D('Slowly, you and all your belongings rise into the air, stopping after about five feet.', [*cast(FLOAT), off('rose')]); D('', [on('rose')], [setf('rose', False)])
D('', [*cast(FEAR), off('seat')], [setf('stray')])
D('', cast(FEEBLE), [setf('strength', 2), setf('slip', 'weak')]); D('', cast(FUMBLE), [setf('slip', 'clumsy')])
for t_ in LOOSE:
    for k_, say_ in (('weak', 'In fact, you feel so weak that you drop the {}.'), ('clumsy', 'Ooops! You dropped the {}.')): D(say_.format(by[t_]['name']), [eq('slip', k_), held(t_)], [setf('slip', False), mv(t_, '@anchor')])
D('', [on('slip')], [setf('slip', False)])
LOOT = [t_ for t_ in VALUES if t_ not in (*TRIO, 'gold_key', 'candy')]
D('', cast(FILCH), [setf('robbed', False)])
for t_ in LOOT: D('', [*cast(FILCH), held(t_)], [mv(t_, 'wizard_case'), setf('robbed')])
D('Something you are carrying has disappeared!', [*cast(FILCH), on('robbed')]); D('The Wizard mumbles something under his breath, and just before you reach him, he vanishes.', cast(FIERCE))
for n_ in range(1, 13): D('', cast(n_), [setf('spell', n_), setf('casting', False), stop_])
tick('', [on('wizard_out')], [setf('wizard_out', False)], -51)
for r_ in ROOMS: tick('', [isin(Z2, low(r_))], [setf('wizard_out')], -52)
# How much one can carry: a little more than in the first episode.
tick('', [has('adventurer', 'max_weight', 95)], [chg('adventurer', 'max_weight', 95, 100)], -6)
for a_, b_ in ((100, 50), (50, 100)): tick('', [eq('strength', 2 if b_ == 50 else 1), has('adventurer', 'max_weight', a_)], [chg('adventurer', 'max_weight', a_, b_), setf('strength', 0)], -7)
tick('', [on('strength')], [setf('strength', 0)], -7.1)
for n_, (m_, extra_) in enumerate((([has('@target', 'fresh', True)], [chg('*', 'fresh', True, False)]), ([], []))): rule('take', 'Taken.', '*', [under(FEEBLE), has('@target', 'takeable', True), *m_], [mv('*', 'player'), *extra_], p=3-n_, refusal='Your load is too heavy, especially in light of your condition.')
tick('', [], [setf('burden', 0), roll('fumble')], -53)
for t_ in LOOSE: tick('', [held(t_)], [add('burden', 1)], -54)
FULLHANDS = "You're holding too many things already!"; can_ = [notin('@target', 'player'), has('@target', 'takeable', True)]
for n_ in range(8, 13): rule('take', FULLHANDS, '*', [FL('burden', 'gte', n_), FL('fumble', 'lt', 8*n_), *can_], p=n_-4)
rule('take', FULLHANDS, '*', [under(FUMBLE), FL('burden', 'gte', 4), *can_], p=13)

# ---- under a spell
RISKS = {low(r_) for r_ in ROOMS if 'DOWN' in T[r_]['exits']}; BRIDGES = [low(r_) for r_ in ROOMS if 'BRIDGE' in T[r_].get('GLOBAL', [])]
TRIPS = [('For some odd reason you have tripped on your own feet, or perhaps an invisible cord stretched across the path. The resulting fall seems to have done you in.', [], [die], 0), ('You just tripped on an invisible cord, or perhaps your own feet. But this must be your lucky day, as you managed to regain your balance before what could have been a fatal fall.', [FL('quip', 'gt', 15)], [], 1)]
OOPS = 'You find yourself drawn toward the edge of the bridge. You peer over the side. Oops, that was clumsy of you! You tripped on something and fell in. Too bad.'
for t_, c_, o_, p_ in TRIPS:
    for r_ in sorted(RISKS-set(BRIDGES)): rule('go', t_, '@passage', [under(FALL), *c_], o_, p=500+p_, location=r_)
    for v_ in ('climb up', 'climb down', 'cross'):
        for x_ in ('*', '@none'): rule(v_, t_, x_, [under(FALL), *c_], o_, p=500+p_)
for r_ in BRIDGES:
    if r_ in RISKS: rule('go', OOPS, '@passage', [under(FALL)], [die], p=505, location=r_)
    for x_ in ('*', '@none'): rule('cross', OOPS, x_, [under(FALL)], [die], p=505, location=r_)
for v_ in VEHICLES: rule('board', 'You get in the {name} but you fall out again, almost as though an invisible hand had tipped it over.', v_, [under(FALL)], p=500)
for x_ in ('@passage', '@absent'): rule('go', 'I suppose you plan to do that by flapping your arms?', x_, [under(FLOAT)], p=500)
rule('drop', 'The {name} drops to the ground.', '*', [under(FLOAT), held('@target')], [mv('*', '@anchor')], p=500); rule('take', "You can't reach that! It's on the ground.", '*', [under(FLOAT), isin('@target', '@anchor')], p=500)
SOLID = "You are frozen solid. You might as well wait it out, because you can't do anything else in this state."
rule('@any', SOLID, None, [under(FREEZE)], p=950); rule('go', SOLID, '@passage', [under(FREEZE)], p=950); rule('wait', 'Time passes...', '@none', [under(FREEZE)], p=951, free=3)
for x_ in ('@passage', '@absent'): rule('go', 'An invisible fence of magical force bars your way.', x_, [under(FENCE)], p=500)
rule('go', "Oops, you seem a little unsteady... I'm not sure you got where you intended going.\n", '@passage', [under(FERMENT), off('seat')], [setf('stray')], p=500)
RUNS = 'All at once, you are overcome by fear! There\'s is a {} in here! Maybe it\'s after you! '
for i_, a_ in enumerate(ACTORS):
    for v_, x_ in (('@any', None), ('go', '@passage')):
        rule(v_, RUNS.format(by[a_]['name'])+'You run from the room screaming in terror!\n', x_, [under(FEAR), isin(a_, '@anchor')], [setf('stray')], p=600+2*i_); rule(v_, RUNS.format(by[a_]['name'])+'You huddle in the corner, terrified.', x_, [under(FEAR), isin(a_, '@anchor'), on('seat')], p=601+2*i_)
for t_ in LOOT: rule('take', 'When you touch the {name} it immediately disappears!', t_, [under(FILCH)], [mv(t_, 'wizard_case')], p=490)
VISIONS = ('pile of jewels', 'gold ingot', 'basilisk', 'bulging chest', 'yellow sphere', 'grue', 'convention of wizards', 'copy of ZORK I')
objs.append(marker('phantom', at='void'))
tick('', [under(FANTASIZE), notin('phantom', '@anchor')], [mv('phantom', '@anchor')], 87); tick('', [FL('spell', 'ne', FANTASIZE), notin('phantom', 'void')], [mv('phantom', 'void')], 87)
for i_, t_ in enumerate(VISIONS): rule('@scene', f'There is a {t_} here.', 'phantom', [under(FANTASIZE), upto('fate_4', 20), eq('decor', i_+1)], p=20)
health = [('You are drunk.', FERMENT), ('You seem unusually weak right now.', FEEBLE), ('You seem somewhat light.', FLOAT), ('You are frozen stiff.', FREEZE)]
for n_, k_ in enumerate(('', '\nYou have been killed once.', '\nYou have been killed twice.', '\nYou have been killed an awful lot.')):
    c_ = [FL('deaths', 'gte', n_)] if n_ else []
    for i_, (t_, s_) in enumerate([('You are in perfect health.', None), *health]): rule('diagnose', t_+k_, '@none', [*c_, *([under(s_)] if s_ else [])], p=960+n_+10*bool(s_))
    rule('diagnose', 'You are dead.'+k_, '@none', [*c_, on('dead')], p=980+n_)

def maddened():
    """Under Fierce, whatever one tries is an attack: what the attack would do, done."""
    out = []
    for i_, a_ in enumerate(ACTORS):
        for r_ in list(rules):
            q = r_['clique']
            if q['verb'] != 'attack' or q.get('target') != a_ or q['subject'] != 'player' or r_['output'].startswith('What do you'): continue
            for tool, cond in (('sword', [held('sword')]), ('hands', [notin('sword', 'player')])):
                if q.get('instrument') not in ('*', tool): continue
                spec = {'*': 0, tool: 1}[q['instrument']]
                when = [c for c in r_.get('when', []) if '@instrument' not in str(c)]
                out.append(('You are maddened by an overwhelming ferocity, and attack the '+by[a_]['name']+' instead.\n'+r_['output'].replace('{name}', by[a_]['name']).replace('{said_instrument}', by[tool]['name']), [under(FIERCE), isin(a_, '@anchor'), *cond, *when], r_.get('operators', []), 700+i_+min(r_['priority'], 99)/100+spec/1000))
    for n_, (t_, w_, o_, _) in enumerate(sorted(out, key=lambda x: x[3])):
        for v_, x_ in (('@any', None), ('go', '@passage')): rule(v_, t_, x_, w_, o_, p=700+n_)

# ---- going anywhere: each way out may be the one, the last seen likelier
stray = on('stray'); trips = {}
for w_ in ways:
    f_, t_ = w_['from_anchor'], w_['to_anchor']
    if f_ == t_ or w_['macro_edge_id'].endswith(tuple('_'+k for k in BLOCKED)) or f_ == 'carousel_room' and not w_['macro_edge_id'].endswith('_fixed') or t_ == 'adrift' or f_ == 'magnet_room' and '_lost' in w_['macro_edge_id'] or t_ == 'in_aquarium': continue
    if t_ not in [x[0] for x in trips.setdefault(f_, [])]: trips[f_].append((t_, None if f_.startswith(('diamond', 'carousel')) else w_.get('revealed_by')))
STEP = Clock(-5)
for n_ in range(max(map(len, trips.values()))):
    STEP('', [stray], [roll('stray_r')])
    for f_, outs in trips.items():
        if n_ < len(outs): STEP('', [stray, isin('player', f_), *([upto('stray_r', 50)] if n_ else []), *([on(outs[n_][1])] if outs[n_][1] else [])], [setf('stray_to', outs[n_][0])])
STEP('', [stray], [setf('stray', False), setf('seat', False)])
for t_ in sorted({x[0] for v_ in trips.values() for x in v_}): STEP('', [eq('stray_to', t_)], [setf('stray_to', False), tp('player', t_)])

# ---- the wand
SAYABLE = ('feeble', 'fumble', 'fear', 'filch', 'freeze', 'fall', 'ferment', 'fierce', 'fence', 'fantasize', 'fudge', 'fluoresce', 'float', 'fry')
objs += [marker(f'word_{w_}', w_, 'self', f'{w_} "{w_}"') for w_ in SAYABLE]
for w_ in SAYABLE: objs[[o_['entity_id'] for o_ in objs].index(f'word_{w_}')]['components']['aliases'] = [w_, f'"{w_}"']
for o_ in objs:
    if o_['entity_id'] not in ('self', 'void', 'adrift', 'eye') and not o_['entity_id'].startswith('word_'): o_['components'].setdefault('glowing', False); o_['components'].setdefault('actor', o_['entity_id'] in ACTORS); o_['components'].setdefault('light', False)
charged = on('wand_on'); recharging = any_of(on('wand_on'), on('spell_used')); mine_w = held('wand')
WARM = 'The wand grows warm, the {} seems to glow dimly with magical essences, and you feel suffused with power.'
SHORT = 'A lot you know about magic! A magic wand takes a while to recharge after use! You might cause it to short-circuit!'
TOAD = 'The wand was still recharging from its last use. It discharges magic all over everything. You turn into a toad, the room fills with a fetid smell, and all sorts of other grubby things happen. Then the wand explodes!'
def wield(v_, target, ask, said, ops=(), **k):
    rule(v_, said, target, [mine_w], ops, p=330, **k)
    rule(v_, SHORT, target, [mine_w, recharging], p=335, **k); rule(v_, TOAD, target, [mine_w, recharging, FL('quip', 'gt', 57)], [die], p=336, **k)
    rule(v_, "You don't have the wand!", target, [notin('wand', 'player')], p=340, **k)
turn_on = lambda who: [chg(who, 'glowing', False, True), setf('wand_on'), setf('wand_in', 2)]
wield('wave', 'wand', '', 'At what?'); wield('raise', 'wand', '', 'The wand grows warm and seems to vibrate.'); wield('rub', 'wand', '', 'Touch what?')
wield('wave', 'wand', '', WARM.format('{said_context}'), turn_on('@context'), context='*')
rule('@warms', '', '*', p=-9); rule('@warms', WARM.format('{name}'), '*', [has('@target', 'glowing', True)], p=1)
rule('wave', '{contents:@warms}\n{carried:@warms}', 'wand', [mine_w, any_of(isin('@context', '@anchor'), held('@context'))], turn_on('@context'), p=331, context='*'); wield('rub', '*', '', WARM.format('{name}'), turn_on('*'), instrument='wand')
SAFE = 'Fortunately a safety interlock prevents the fatal feedback loop that this would cause.'
for x_ in ('me', 'wand', 'hands'):
    rule('wave', SAFE, 'wand', [mine_w], p=332, context=x_); rule('rub', SAFE, x_, [mine_w], p=331, instrument='wand')
rule('wave', 'There is no grue in sight, but a hissing sound issues forth from the darkness.', 'wand', p=350, context='grue')
rule('wave', 'The dog looks puzzled.\n'+WARM.format('three-headed dog'), 'wand', [mine_w], turn_on(C_), p=332, context=C_)
BRIGHT = 'The wand glows very brightly for a moment.\n'; NOEFFECT = 'The wand stops glowing, but there is no other apparent effect.'
rule('say', 'Talking to yourself is a sign of impending mental collapse.', '*', p=-5); rule('say', 'Talking to yourself is a sign of impending mental collapse.', '@absent', p=-4)
rule('incant', 'The incantation echoes back faintly, but nothing else happens.', '*', p=-4); rule('incant', 'The incantation echoes back faintly, but nothing else happens.', '@absent', p=-4)
for i_, a_ in enumerate(ACTORS):
    for x_ in ('*', '@absent', '@none'): rule('say', f"You must address the {by[a_]['name']} directly.", x_, [isin(a_, '@anchor')], p=40+i_)
for v_ in ('incant', 'say'):
    for x_, w_ in (*((f'word_{w_}', w_) for w_ in SAYABLE), ('@absent', 'other'), ('*', 'other')):
        q_ = 71 if x_ != '*' else 70
        rule(v_, BRIGHT+'{contents:@cast_'+w_+'}\n{carried:@cast_'+w_+'}', x_, [charged], [setf('wand_on', False), setf('wand_in', 0), setf('spell_used', w_), setf('cast', w_)], p=q_)
        rule(v_, 'Nothing happens.', x_, [on('spell_used')], p=q_+2)
magic = has('@target', 'glowing', True); movable_ = has('@target', 'takeable', True)
for w_ in (*SAYABLE, 'other'):
    verb_ = '@cast_'+w_; rule(verb_, '', '*', p=-9); rule(verb_, NOEFFECT, '*', [magic], p=1)
    if w_ in SAYABLE[:10] and w_ != 'filch': rule(verb_, "That might have done something, but it's hard to tell with a {name}.", '*', [magic], p=2); rule(verb_, 'The wand stops glowing, but there is no other obvious effect.', '*', [magic, has('@target', 'actor', True)], p=3)
rule('@cast_fudge', 'A strong odor of chocolate permeates the room.', '*', [magic], p=2); rule('@cast_fluoresce', 'The {name} begins to glow.', '*', [magic], p=2)
rule('@cast_filch', "You can't filch the {name}!", '*', [magic], p=2); rule('@cast_filch', 'Filched!', '*', [magic, movable_], p=3); rule('@cast_filch', 'The contents of the case are arrayed at your feet.', 'wizard_case', [magic], p=4)
rule('@cast_float', 'The {name} floats serenely in midair.', '*', [magic, movable_], p=2); rule('@cast_fry', 'The {name} goes up in a puff of smoke.', '*', [magic, movable_], p=2)
HOPS = 'The huge dog rises about an inch off the ground, for a moment.'
rule('@cast_float', HOPS, C_, [magic], p=4); rule('@cast_float', HOPS, 'collar', [magic, leashed], p=4); rule('@cast_fierce', 'Cerberus tears you limb from limb! What ferocity!', C_, [magic], p=4); rule('@cast_feeble', 'What an effect! He now has the strength of just one elephant, rather than ten!', C_, [magic], p=4)
rule('@cast_float', 'The menhir floats majestically into the air, rising about ten feet. The passage beneath it beckons invitingly.', 'menhir', [magic], p=4)
for w_ in (*SAYABLE, 'other'): rule('@cast_'+w_, "It's not here.", 'global_menhir', [magic], p=9)
spellcast = Clock(93.5); did = lambda w, *t: [eq('cast', w), *(has(x, 'glowing', True) for x in t)]
spellcast('', [on('cast')], [roll('spell_len', 10), setf('spell_in', 11)])
for n_ in range(1, 11): spellcast('', [on('cast'), FL('spell_len', 'gte', n_)], [add('spell_in', 1)])
spellcast('', did('float', 'menhir'), [setf('menhir_position', 3)]); spellcast('', did('fierce', C_), [die])
spellcast('', did('filch', 'wizard_case'), [setf('case_open'), setf('dim_all')])
for t_ in LOOT: spellcast('', [on('case_open'), isin(t_, 'wizard_case')], [mv(t_, 'trophy_room')])
spellcast('', [on('case_open')], [setf('case_open', False)])
for t_ in LOOSE:
    spellcast('', did('filch', t_), [mv(t_, 'player'), setf('dim_all')]); spellcast('', did('fry', t_), [mv(t_, None), setf('dim_all')])
for t_ in (*LOOSE, *ACTORS): spellcast('', [*did('fluoresce', t_), has(t_, 'light', False)], [chg(t_, 'light', False, True)])
spellcast('', [on('cast')], [setf('cast', False)])
rule('take', "You can't reach that. It's floating above your head.", '*', [magic, eq('spell_used', 'float')], p=400); rule('take', 'It seems rooted to the spot.', '*', [magic, eq('spell_used', 'freeze')], p=400)
rule('@dims', '', '*', p=-9); rule('@dims', 'The {name} stops glowing and the power within you weakens.', '*', [magic], p=1)
rule('@uncast', '', '*', p=-9); actor_ = has('@target', 'actor', True)
for w_, t_ in (('feeble', 'seems stronger now'), ('fumble', 'no longer appears clumsy'), ('fear', 'no longer appears afraid'), ('freeze', 'moves again'), ('ferment', 'stops swaying'), ('fierce', 'appears more peaceful')): rule('@uncast', 'The {name} '+t_+'.', '*', [magic, actor_, eq('spell_used', w_)], p=1)
rule('@uncast', 'The {name} sinks to the ground.', '*', [magic, movable_, eq('spell_used', 'float')], p=1); rule('@uncast', 'The sweet smell has dispersed.', '*', [magic, eq('spell_used', 'fudge')], p=1); rule('@uncast', 'The menhir sinks to the ground.', 'menhir', [magic, eq('spell_used', 'float')], p=2)
alarm('wand_in', ('{contents:@dims}\n{carried:@dims}', [], [setf('wand_on', False), setf('dim_all')]))
alarm('spell_in', ('{contents:@uncast}', [eq('spell_used', 'float'), has('menhir', 'glowing', True)], [setf('menhir_position', False), setf('spell_used', False), setf('dim_all')]), ('{contents:@uncast}', [], [setf('spell_used', False), setf('dim_all')]))
for o_ in objs:
    if 'glowing' in o_['components']: tick('', [on('dim_all'), has(o_['entity_id'], 'glowing', True)], [chg(o_['entity_id'], 'glowing', True, False)], -8)
tick('', [on('dim_all')], [setf('dim_all', False)], -8.1)
for v_ in ('examine', 'look in', 'look on'): rule(v_, 'The {name} is empty.', 'workbench', p=30)

"""What Zork II and III answer when nothing special happens: gverbs.zil.

Read with ``exec`` after the things of the episode are known.  TITLE, HERE_SAYS,
WEAPONS, TOOLS and FLAMES come from the build file.
"""
burnable = [low(n) for n in OBJ if 'BURNBIT' in T[n].get('FLAGS', [])]
clear = [low(n) for n in OBJ if 'TRANSBIT' in T[n].get('FLAGS', [])]
# Said alone.
for v_, t_ in (('xyzzy', 'A hollow voice says "Fool."'), ('answer', 'Nobody seems to be awaiting your answer.'), ('back', 'Sorry, my memory is poor. Please give a direction.'),
    ('blast', "You can't blast anything by using words."), ('bug', 'Bug? Not in a flawless program like this! (Cough, cough).'), ('chomp', 'Preposterous!'), ('curse', 'Such language in a high-class establishment like this!'),
    ('follow', "You're nuts!"), ('frobozz', 'The FROBOZZ Corporation created, owns, and operates this dungeon.'), ('incant', 'The incantation echoes back faintly, but nothing else happens.'),
    ('mumble', "You'll have to speak up if you expect me to hear you!"), ('odysseus', "Wasn't he a sailor?"), ('pray', 'If you pray enough, your prayers may be answered.'), ('repent', 'It could very well be too late!'),
    ('say', 'Talking to yourself is a sign of impending mental collapse.'), ('stand', 'You are already standing, I think.'), ('stay', 'You will be lost without me!'), ('swim', 'Go jump in a lake!'), ('treasure', 'Nothing happens.'),
    ('win', 'Naturally!'), ('wish', 'With luck, your wish will come true.'), ('yell', 'Aaaarrrrgggghhhh!'), ('zork', 'At your service!'), ('walk around', 'Use compass directions for movement.'), ('board', NOWAY), ('climb', NOWAY),
    ('climb up', NOWAY), ('climb down', NOWAY), ('go through', NOWAY)): rule(v_, t_, '@none', p=-5)
for v_, t_ in (('verbose', 'Maximum verbosity.'), ('brief', 'Brief descriptions.'), ('superbrief', 'Superbrief descriptions.')): rule(v_, t_, '@none', ops=[setf('wordy', v_)], free=True)
rule('version', TITLE+'\nAn adaptation of the interactive fiction whose source code was published under the MIT licence. Not an official product.', '@none', free=True)
rule('wait', 'Time passes...', '@none', free=3)
pick('hello', ['Hello.', 'Good day.', "Nice weather we've been having lately.", 'Goodbye.'], '@none'); pick('jump', WHEE, '@none')
# To anything.
rule('inflate', 'What do you want to inflate the {said_target} with?', '*', p=-5, free=True); rule('inflate', 'How can you inflate that?', '*', p=-5, instrument='*')
def default(verb, text, p=-5, **k):
    rule(verb, text, '*', p=p, **k); rule(verb, text, '*', p=p, instrument='*', **k)
    if verb not in ('put', 'throw', 'tie', 'give', 'swing', 'hide', 'put on top', 'put under'): rule(verb, text, '*', p=p, context='*', **k)
for v_, t_ in (('answer', 'It is hardly likely that the {name} is interested.'), ('board', 'You have a theory on how to board a {name}, perhaps?'), ('brush', 'If you wish, but heaven only knows why.'), ('climb', "You can't do that!"), ('climb up', "You can't do that!"),
    ('climb down', "You can't do that!"), ('climb on', "You can't climb onto the {name}."), ('count', 'You have lost your mind.'), ('cross', "You can't cross that!"), ('curse', 'What a loony!'), ('deflate', 'Come on, now!'), ('dig', 'Digging with the pair of hands is slow and tedious.'),
    ('disembark', "You're not in that!"), ('drink', "I don't think that the {name} would agree with you."), ('eat', "I don't think that the {name} would agree with you."), ('drink from', 'How peculiar!'), ('exorcise', 'What a bizarre concept!'), ('fill', 'There is nothing to fill it with.'),
    ('follow', "You're nuts!"), ('hatch', 'Bizarre!'), ('hello', 'It\'s a well known fact that only schizophrenics say "Hello" to a {name}.'), ('blow up', 'How can you inflate that?'), ('kiss', "I'd sooner kiss a pig."), ('knock', 'Why knock on a {name}?'),
    ('launch', "That's pretty weird."), ('lean on', 'Getting tired?'), ('listen', 'The {name} makes no sound.'), ('lock', "It doesn't seem to work."), ('unlock', "It doesn't seem to work."), ('look behind', 'There is nothing behind the {name}.'), ('look on', 'Look on a {name}???'),
    ('make', "You can't do that."), ('melt', "It's not clear that a {name} can be melted."), ('move', "You can't move the {name}."), ('oil', 'You probably put spinach in your gas tank, too.'), ('pick', "You can't pick that."), ('play', "That's silly!"), ('plug', 'This has no effect.'),
    ('pull', "You can't move the {name}."), ('pump', "It's really not clear how."), ('ring', 'How, exactly, can you ring that?'), ('search', 'You find nothing unusual.'), ('send for', "That doesn't make sends."), ('shake', "You can't take it; thus, you can't shake it!"),
    ('slide', "You can't push things to that."), ('smell', 'It smells like a {name}.'), ('spin', "You can't spin that!"), ('spray', 'How singularly useless.'), ('squeeze', 'How singularly useless.'), ('swim', 'Go jump in a lake!'), ('talk', "You can't talk to the {name}!"), ('tell', "You can't talk to the {name}!"),
    ('turn', "You can't turn that!"), ('turn on', "You can't turn that on."), ('turn off', "You can't turn that off."), ('untie', 'This cannot be tied, so it cannot be untied!'), ('wake', "The {name} isn't sleeping."), ('walk around', 'Use compass directions for movement.'), ('wear', "You can't wear the {name}."),
    ('wind', 'You cannot wind up a {name}.'), ('go through', 'You hit your head against the {name} as you attempt this feat.'), ('jump over', 'That would be a good trick.'), ('climb in', 'You have a theory on how to board a {name}, perhaps?'), ('disenchant', 'Nothing happens.'), ('enchant', 'Nothing happens.'), ('go', "It's here!")): default(v_, t_)
for v_, t_ in (('kick', 'Kicking the '), ('push', 'Pushing the '), ('rub', 'Fiddling with the '), ('wave', 'Waving the '), ('raise', 'Playing in this way with the '), ('lower', 'Playing in this way with the ')):
    pick(v_, [t_+'{name}'+h_ for h_ in HUM], '*', p=-5); rule(v_, t_+'{name}'+HUM[0], '*', p=-5, context='*'); rule(v_, t_+'{name}'+HUM[0], '*', p=-5, instrument='*')
pick('jump', WHEE, '*', p=-5)
movable = has('@target', 'takeable', True); mine = held('@target'); JUGGLER = "You aren't an accomplished enough juggler."
for v_ in ('move', 'pull'): rule(v_, 'Moving the {name} reveals nothing.', '*', [movable], p=-4); rule(v_, JUGGLER, '*', [mine], p=300)
rule('shake', 'Shaken.', '*', [movable], p=-4); rule('turn', "Your bare hands don't appear to be enough.", '*', p=-4); rule('turn', "You can't turn that!", '*', p=-4, instrument='*')
rule('turn on', 'If you wish to burn the {name}, you should say so.', '*', [has('@target', 'burns', True)], p=-4)
rule('go through', 'That would involve quite a contortion!', '*', [mine], p=-3)
rule('climb down', NOWAY, '@absent', p=-9); rule('go through', NOWAY, '@absent', p=-9)
# To people.
for v_, t_ in (('attack', 'Trying to attack a {name} with your bare hands is suicidal.'), ('hello', 'The {name} bows his head to you in greeting.'), ('curse', "Insults of this nature won't help you."), ('squeeze', 'The {name} does not understand this.'), ('wake', "He's wide awake, or haven't you noticed..."),
    ('talk', 'The {name} pauses for a moment, perhaps thinking that you should reread the manual.'), ('tell', 'The {name} pauses for a moment, perhaps thinking that you should reread the manual.'), ('send for', 'Why would you send for the {name}?'), ('jump over', 'The {name} is too big to jump over.')):
    for a_ in ACTORS: rule(v_, t_, a_, p=1)
for a_ in ACTORS:
    rule('play', 'You become so engrossed in the role of the {name} that you kill yourself, just as he might have done!', a_, ops=[die], p=1)
    rule('give', 'The {said_context} refuses it politely.', '*', [mine], p=2, context=a_)
# Fighting and breaking.
rule('attack', "I've known strange people, but fighting a {name}?", '*', p=-5); rule('attack', "I've known strange people, but fighting a {name}?", '*', p=-5, instrument='*')
rule('break', 'What do you want to break the {said_target} with?', '*', p=-5, free=True); rule('break', 'Trying to destroy the {name} with a {said_instrument} is futile.', '*', p=-5, instrument='*')
for i_, w_ in enumerate(WEAPONS):
    rule('break', 'Nice try.', '*', p=-4, instrument=w_); rule('break', f"(with the {by[w_]['name']})\nNice try.", '*', [held(w_)], p=-4+i_)
for a_ in ACTORS:
    for v_ in ('attack', 'break'):
        for w_ in WEAPONS:
            rule(v_, "You can't.", a_, p=4, instrument=w_, instrument_any=True); rule(v_, f"You aren't even holding the {by[w_]['name']}.", a_, p=3, instrument=w_)
            rule(v_, f"(with the {by[w_]['name']})\nYou can't.", a_, [held(w_)], p=3+WEAPONS.index(w_))
        rule(v_, "You aren't even holding the {said_instrument}.", a_, p=2, instrument='*') if v_ == 'attack' else rule(v_, 'Trying to destroy the {name} with a {said_instrument} is futile.', a_, p=2, instrument='*')
        if v_ == 'attack': rule(v_, 'Trying to attack the {name} with a {said_instrument} is suicidal.', a_, [held('@instrument')], p=2, instrument='*')
        rule(v_, 'What do you want to '+v_+' the {said_target} with?', a_, p=1 if v_ == 'break' else 2, free=True)
        rule(v_, 'Trying to attack a {name} with your bare hands is suicidal.' if v_ == 'attack' else 'Trying to destroy the {name} with a pair of hands is futile.', a_, p=5, instrument='hands')
# Burning.
rule('burn', 'What do you want to burn the {said_target} with?', '*', p=-5, free=True); rule('burn', 'With a {said_instrument}??!?', '*', p=-5, instrument='*')
for f_ in FLAMES:
    rule('burn', "You can't burn a {name}.", '*', [lit(f_)], p=3, instrument=f_)
    for t_ in burnable:
        rule('burn', 'The {name} catches fire. Unfortunately, you were holding it at the time.', t_, [lit(f_), held(t_)], [mv(t_, None), die], p=5, instrument=f_); rule('burn', 'The {name} catches fire and is consumed.', t_, [lit(f_)], [mv(t_, None)], p=4, instrument=f_)
for t_ in burnable: by[t_]['components']['burns'] = True
# Tools.
for w_ in TOOLS: rule('dig', f"Digging with the {by[w_]['name']} is slow and tedious.", '*', p=-4, instrument=w_)
rule('dig', 'Digging with a {said_instrument} is silly.', '*', p=-4, instrument='*')
rule('cut', 'What do you want to cut the {said_target} with?', '*', p=-5, free=True); rule('cut', 'The "cutting edge" of a {said_instrument} is hardly adequate.', '*', p=-5, instrument='*')
for w_ in WEAPONS:
    rule('cut', 'Strange concept, cutting the {name}....', '*', p=-4, instrument=w_)
    for t_ in burnable: rule('cut', f"Your skillful {by[w_]['name']}smanship slices the {{name}} into innumerable slivers which blow away.", t_, ops=[mv(t_, None)], p=1, instrument=w_)
rule('swing', 'Whoosh!', '*', p=-5); rule('swing', "I've known strange people, but fighting a {said_context}?", '*', p=-5, context='*')
# Giving, putting, throwing.
rule('give', "You can't give a {name} to a {said_context}!", '*', [mine], p=1, context='*')
rule('give', EASY, '*', p=-1, context='*')
for v_ in ('put on top',): rule(v_, "There's no good surface on the {said_context}.", '*', context='*')
rule('hide', 'That hiding place is too obvious.', '*', p=-5, context='*'); rule('hide', 'What do you want to hide?', '@none', free=True)
rule('put', 'Dropped.', '*', [mine], [mv('*', '@anchor')], p=150, context='ground'); rule('give', 'You already have that!', '*', [mine], p=150, context='me')
HURL = "A terrific throw! The {name} hits you squarely in the head. Normally, this wouldn't do much damage, but by incredible mischance, you fall over backwards trying to duck, and break your neck, justice being swift and merciful in the Great Underground Empire."
rule('throw', 'Thrown.', '*', [mine], [mv('*', '@anchor')], p=1, context='*'); rule('throw', "You don't have that!", '*', p=0, context='*', free=True)
for a_ in ACTORS: rule('throw', "The {said_context} ducks as the {name} flies by and crashes to the ground.", '*', [mine], [mv('*', '@anchor')], p=2, context=a_)
for i_, a_ in enumerate(ACTORS): rule('throw', f"(at the {by[a_]['name']})\nThe {by[a_]['name']} ducks as the {{name}} flies by and crashes to the ground.", '*', [mine, isin(a_, '@anchor')], [mv('*', '@anchor')], p=10+i_, context='@none')
for at_, pre_ in ((dict(context='@none'), '(at the you)\n'), (dict(context='me'), '')):
    rule('throw', pre_+"You don't have that!", '*', p=6, free=True, **at_); rule('throw', pre_+HURL, '*', [mine], [mv('*', '@anchor'), die], p=7, **at_)
rule('tie', "You can't tie the {name} to that.", '*', p=-5, context='*'); rule('tie', 'You could certainly never tie it with that!', '*', p=-5, instrument='*'); rule('tie', "You can't tie anything to yourself.", '*', p=1, context='me')
# Reading takes the thing first.
READS = [has('@target', 'readable', True)]
for new_, more_, p_ in (([has('@target', 'fresh', True)], [chg('*', 'fresh', True, False)], 1), ([], [], 0)):
    rule('read', '(Taken)\n{text}', '*', [*READS, movable, notin('@target', 'player'), *new_], [mv('*', 'player'), *more_], p=11+p_, refusal='{text}')
    rule('read', '(Taken)\nHow does one read a {name}?', '*', [movable, notin('@target', 'player'), *new_], [mv('*', 'player'), *more_], p=1+p_, refusal='How does one read a {name}?')
rule('read', '{text}', '*', READS, p=10); rule('examine', '{text}', '*', READS, p=4)
rule('read', 'How does one look through a {said_instrument}?', '*', p=20, instrument='*')
# Finding.
rule('find', 'You find it.', '*', p=-5); rule('find', 'You have it.', '*', [mine], p=101); rule('find', "It's right here.", '*', [isin('@target', '@anchor')], p=100)
for n_, h_ in enumerate(o_['entity_id'] for o_ in objs if 'reach_inside' in o_['components'] and o_['entity_id'] != 'self'):
    rule('find', (f"The {by[h_]['name']} has it." if h_ in ACTORS else f"It's {'on' if h_ in SURFACES else 'in'} the {by[h_]['name']}."), '*', [isin('@target', h_)], p=40+n_)
# What is always there.
GRUE = 'The grue is a sinister, lurking presence in the dark places of the earth. Its favorite diet is adventurers, but its insatiable appetite is tempered by its fear of light. No grue has ever been seen by the light of day, and few have survived its fearsome jaws to tell the tale.'
for v_, x_, t_ in (('examine', 'grue', GRUE), ('listen', 'grue', 'It makes no sound but is always lurking in the darkness nearby.'), ('find', 'grue', "There is no grue here, but I'm sure there is at least one lurking in the darkness nearby. I wouldn't let my light go out if I were you!"),
    ('tell', 'sailor', "You can't talk to the sailor that way."), ('examine', 'sailor', 'There is no sailor to be seen.'), ('hello', 'sailor', 'Nothing happens here.'), ('tell', 'me', 'Talking to yourself is said to be a sign of impending mental collapse.'), ('make', 'me', 'Only you can do that.'), ('eat', 'me', 'Auto-cannibalism is not the answer.'),
    ('throw', 'me', "Why don't you just walk like normal people?"), ('take', 'me', 'How romantic!'), ('examine', 'me', "That's difficult unless your eyes are prehensile."), ('find', 'me', "You're around here somewhere..."), ('disembark', 'me', "You'll have to do that on your own."), ('count', 'blessings', 'Well, for one, you are playing Zork...'),
    ('examine', 'zorkmid', 'The zorkmid is the unit of currency of the Great Underground Empire.'), ('find', 'zorkmid', 'The best way to find zorkmids is to go out and look for them.'),
    *(('find', x_, "Within six feet of your head, assuming you haven't left that somewhere.") for x_ in ('hands', 'lungs'))): rule(v_, t_, x_, p=200)
for v_ in ('attack', 'break'):
    rule(v_, 'Suicide is not the answer.', 'me', p=200); rule(v_, 'Suicide is not the answer.', 'me', p=200, instrument='*')
    for w_ in WEAPONS: rule(v_, "If you insist.... Poof, you're dead!", 'me', ops=[die], p=202, instrument=w_); rule(v_, f"(with the {by[w_]['name']})\nIf you insist.... Poof, you're dead!", 'me', [held(w_)], [die], p=202+WEAPONS.index(w_))
for x_ in ('teeth', 'hands', 'lungs', 'ground', 'grue', 'sailor', 'blessings', 'zorkmid'): pick('take', YUKS, x_, p=199)
rule('eat', "You're not holding that.", '*', [has('@target', 'food', True)], p=1); rule('eat', 'Thank you very much. It really hit the spot.', '*', [has('@target', 'food', True), mine], [mv('*', None)], p=2)
# Going through and up, as going there.
def walk(verb, dir_, at_, target='@none', p=0):
    there = [e_ for e_ in ways if e_['from_anchor'] == at_ and e_['passage_name'] == dir_]
    for n_, e_ in enumerate(there): rule(verb, e_.get('crossing_text', ''), target, [on(e_['revealed_by'])] if e_.get('revealed_by') else [], [tp('player', e_['to_anchor'])] if e_['to_anchor'] != at_ else [], p=p+len(there)-n_, location=at_)
for r_ in ROOMS:
    here_ = low(r_); shared_ = T[r_].get('GLOBAL', [])
    for v_, d_ in (('climb up', 'up'), ('climb', 'up'), ('climb down', 'down'), ('go through', 'in'), ('cross', 'cross')): walk(v_, d_, here_)
    if 'STAIRS' in shared_:
        for v_, d_ in (('climb up', 'up'), ('climb', 'up'), ('climb down', 'down')): walk(v_, d_, here_, 'stairs', p=5)
    walk('go through', 'in', here_, 'tunnel', p=5)
# What is asked for lack of an object.
for v_, w_ in (('put', 'in'), ('give', 'to'), ('tie', 'to')): rule(v_, f'What do you want to {v_} the {{said_target}} {w_}?', '*', p=-20, free=True, context='@none')
silent = {r_['clique']['verb'] for r_ in rules if r_['clique'].get('target', '@none') == '@none'}
for v_ in VERBS:
    if v_ not in silent and v_ != 'go': rule(v_, 'What do you want to {said}'+(' to' if v_ == 'listen' else '')+'?', '@none', p=-20, free=True)

# Pulling a thing is moving it, unless something else was said of it.
told_ = {(r_['clique']['verb'], r_['clique'].get('target')) for r_ in rules}
for r_ in list(rules):
    t_ = r_['clique'].get('target')
    if r_['clique']['verb'] == 'move' and t_ not in (None, '*') and not t_.startswith('@') and ('pull', t_) not in told_ and r_['clique']['subject'] == 'player':
        rules.append({**r_, 'clique': {**r_['clique'], 'verb': 'pull'}, 'hyper_edge_id': r_['hyper_edge_id'].replace('move', 'pull', 1)+'_too'})

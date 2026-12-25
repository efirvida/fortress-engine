# ---- the garden and its unicorn, the princess, the dragon and the glacier
def flash(at_, text, when=(), p=0):
    """What is read of a place even when one already knows it."""
    room(at_, text, when, p); rule('@flash', '\n'+text, 'eye', list(when), p=p, location=at_)

def still(who): rule('@scene', '{here}', who, p=10)
for a_ in ('unicorn', 'wizard', 'gnome_of_zurich', 'cerberus'): still(a_)

GARDEN = ('garden_north', 'gazebo_room', 'topiary_room', 'formal_garden')
UNICORN = ['There is a large, white animal partly hidden behind some trees.', 'You catch a glimpse of something white between two hedges.',
    'A unicorn is cropping grass on the other side of the room. A gold key hangs from a ribbon around its neck.', 'There is a beautiful unicorn eating roses here. Around his neck is a red satin ribbon on which is strung a tiny key.']
grazing = isin('unicorn', 'garden_north'); topiary = isin('player', 'topiary_room')
comes = [notin('unicorn', 'garden_north'), isin('princess', 'dragon_lair'), upto('hoof', 25), notin('player', 'topiary_room')]
arrives = [mv('unicorn', 'garden_north')]
for r_ in ('garden_north', 'formal_garden', 'topiary_room'): tick('', [isin('player', r_)], [setf('garden')], 85)
D('', [on('garden'), *(notin('player', r_) for r_ in GARDEN)], [setf('garden', False), mv('unicorn', None)])
every('graze', [on('garden')],
    ('', [grazing, upto('hoof', 33), topiary], [mv('unicorn', None)]),
    ('The unicorn bounds lightly away.', [grazing, upto('hoof', 33)], [mv('unicorn', None)]),
    ('', [*comes, on('unicorn_frightened')], [setf('unicorn_frightened', False)]),
    *((t_, [*comes, isin('player', 'garden_north'), *between('glimpse', 25*i_+1, 25*i_+25)], arrives) for i_, t_ in enumerate(UNICORN)),
    ('A unicorn is peacefully cropping grass at the north end of the garden. There is something hanging around its neck.', comes, arrives),
    ('You look around, and strangely, the topiary animals seem to have changed position slightly.', [topiary, off('topiary_moved'), upto('hoof', 12)], [setf('topiary_moved')]),
    ('The topiary animals seem to close in on you. You turn and they are very close. They seem to be leering at you.', [topiary, on('topiary_moved'), off('topiary_near'), upto('hoof', 8)], [setf('topiary_near')]),
    ('The topiary animals attack! You are crushed by their branches and clawed by their thorns.', [topiary, on('topiary_near'), upto('hoof', 4)], [setf('topiary_moved', False), setf('topiary_near', False), die]),
    rolls=('hoof', 'glimpse'))
# It is seen from anywhere in the garden, unless it is right here.
tick('', [has('@anchor', 'has_global_unicorn', True), notin('unicorn', '@anchor'), notin('global_unicorn', '@anchor')], [mv('global_unicorn', '@anchor')], 90)
tick('', [isin('unicorn', '@anchor'), isin('global_unicorn', '@anchor')], [mv('global_unicorn', None)], 32)
tick('', [has('@anchor', 'has_global_unicorn', True), notin('unicorn', '@anchor'), notin('global_unicorn', '@anchor')], [mv('global_unicorn', '@anchor')], 31.9)
rule('@any', 'Unicorn? What unicorn?', 'global_unicorn', p=20)
for v_ in ('find', 'follow'): rule(v_, 'The unicorn is a mythical beast.', 'global_unicorn', p=21); rule(v_, "I don't know where it is now.", 'global_unicorn', [on('unicorn_touched')], p=22)
rule('@any', 'The unicorn is way up at the north end of the garden.', 'global_unicorn', [grazing], p=30)
spoken('unicorn', 'The unicorn listens distractedly, then goes back to cropping grass.')
for t_ in ('unicorn', 'gold_key', 'ribbon'):
    own_ = [isin('gold_key', 'unicorn')]
    rule('follow', 'The unicorn shies away as you approach.', t_, own_, p=20)
    rule('examine', 'The unicorn shies away as you approach'+(" for a closer look, but you do notice a tiny gold key hanging from a red satin ribbon looped around the animal's neck." if t_ == 'unicorn' else '.'), t_, own_, p=20)
    for v_ in ('take', 'rub', 'break', 'attack'):
        bold(v_, 'The unicorn, unsurprised by this evidence that you are indeed the uncouth sort of vagabond it suspected you were, melts into the hedges and is gone.', t_, own_, [mv('unicorn', None), setf('unicorn_frightened')], p=20)
rule('take', 'You prick your finger trying to take a rose, and jump back annoyed. The rose almost seemed to move its thorns into your path.', 'rose_bush', p=9)
for v_ in ('take', 'rub'): rule(v_, 'Some of the moss rubs off on you, but it stops glowing very quickly once plucked from its environment.', 'moss', p=9)
for v_ in ('take', 'break'): bold(v_, 'The only ones you can reach are too large to successfully break off.', 'stala', p=9)

# The chest and the princess.
NEW_LADY = 'The princess (for she is obviously one) shakes herself awake, then notices you for the first time. She smiles. "Thank you for rescuing me from that horrid worm," she says. "I must depart. My parents will be worried about me." With that, she arises, looking purposefully out of the lair.'
wakes = [setf('princess_awake'), setf('princess_in', 2)]; lady = isin('princess', '@anchor')
closed = [has('rotten_wooden_chest', 'reach_inside', False)] if 'rotten_wooden_chest' in by else [has('chest', 'reach_inside', False)]
RUSTY = 'The hinges are very rusty, but they seem to be starting to give. You can probably open it if you try again. There is something bumping around inside.'
opened = [chg('chest', 'reach_inside', False, True), setf('chest_tried')]
NESTLED = 'The rotten wooden chest opens.\nNestled in the chest is a wrought gold statuette of a dragon.'
def opens_chest(text, when, ops, p): rule('open', text, 'chest', [*closed, off('chest_tried'), *when], ops, p=p)
sleeping = [lady, off('princess_awake')]
for n_, full_ in ((0, NESTLED), (1, 'Opened.')):
    e_ = [empty('chest')] if n_ else []; f_ = [chg('chest', 'fresh', True, False)]
    for g_, more_ in (([], []), ([has('chest', 'fresh', True)], f_)):
        q_ = 20+n_+4*len(g_)
        opens_chest(full_, [upto('quip', 15), *e_, *g_], [*opened, *more_], q_)
        opens_chest(full_+'\nThe opening of the squeaky lid startles the young woman.\n'+NEW_LADY, [upto('quip', 15), *sleeping, *e_, *g_], [*opened, *more_, *wakes], q_+2)
for g_, more_ in (([], []), ([has('chest', 'fresh', True)], [chg('chest', 'fresh', True, False)])): rule('open', NESTLED, 'chest', [*closed, on('chest_tried'), isin('statuette', 'chest'), *(notin(t_, 'chest') for t_ in VALUES if t_ != 'statuette'), *g_], [chg('chest', 'reach_inside', False, True), *more_], p=30+len(g_))
opens_chest(RUSTY, [], [setf('chest_tried')], 10)
opens_chest(RUSTY+' All this rummaging around has startled the young woman.\n'+NEW_LADY, sleeping, [setf('chest_tried'), *wakes], 11)

ROUTE = [('south', 'dragon_room', 'north', 'south'), ('east', 'ledge_tunnel', 'west', 'east'), ('east', 'ravine_ledge', 'west', 'east'), ('down', 'deep_ford', 'up', 'down'), ('south', 'marble_hall', 'north', 'south'),
    ('east', 'stream_path', 'west', 'east'), ('east', 'formal_garden', 'west', 'east'), ('north', 'garden_north', 'south', 'north'), ('in', 'gazebo_room', 'out', 'in')]
rule('@scene', 'There is a dishevelled and slightly unkempt princess here.', 'princess', [on('princess_awake')], p=10)
rule('@any', 'There is no princess here.', 'global_princess', p=20)
for t_ in ('princess', 'global_princess'):
    rule('follow', 'I seem to have lost track of her.', t_, p=30); rule('follow', "You can't follow her until she leaves...", t_, [lady], p=32)
    for i_, (_, to_, _, _) in enumerate(ROUTE): rule('follow', '', t_, [eq('princess_went', i_+1)], [tp('player', to_)], p=31)
FATE = 'The princess screams as you approach. "Won\'t someone deliver me from this awful fate?" she cries. '
FRY = ' "Fry!" he intones, and a massive bolt of lightning reduces you to a pile of smoking ashes. (Serves you right, too, if you ask me.)'
for v_ in ('attack', 'break'):
    bold(v_, FATE+'Just in time, the Wizard of Frobozz appears, seeming to unroll himself out of nothing like a window shade.'+FRY, 'princess', (), [mv('princess', None), die], p=30)
    bold(v_, FATE+'Shocked, the Wizard of Frobozz turns toward you.'+FRY, 'princess', [isin('wizard', '@anchor')], [mv('princess', None), die], p=31)
IGNORES = 'The princess ignores you. She looks about the room, but her eyes fix on the '
GAZES = [([eq('princess_step', i_)], (to_ if i_ else 'south'), 22) for i_, (to_, *_) in enumerate(ROUTE)]+[([isin('princess', r_)], t_, p_) for p_, r_, t_ in ((23, 'gazebo_room', 'garden outside'), (24, 'garden_north', 'gazebo'), (25, 'ravine_ledge', 'ledge'))]
rule('@any', "She's in a trance!", 'princess', [off('princess_awake')], p=15)
for when_, what_, p_ in GAZES:
    spoken('princess', IGNORES+what_+'.', when_, p=p_)
    for v_ in ('wake', 'kiss', 'examine', 'rub'): rule(v_, IGNORES+what_+'.', 'princess', when_, p=p_)
fast_asleep = [isin('princess', 'dragon_lair'), eq('princess_in', 0)]
spoken('princess', NEW_LADY, fast_asleep, wakes, p=27)
for v_ in ('wake', 'kiss', 'examine', 'rub'): rule(v_, NEW_LADY, 'princess', fast_asleep, wakes, p=27)
strolls = []
for i_, (dir_, to_, from_, _) in enumerate(ROUTE):
    old_ = ROUTE[i_-1][1] if i_ else 'dragon_lair'; now_ = eq('princess_step', i_)
    then_ = [mv('princess', to_), add('princess_step', 1), setf('princess_in', 1), setf('princess_went', 0)] if i_ < 8 else [mv('princess', to_), setf('unicorn_in', 6), setf('princess_went', 0)]
    seen_ = [*then_, setf('princess_went', i_+1)]
    if to_ == 'stream_path':
        strolls += [('The princess presses a loose piece of marble in the wall and a large section of the wall slides away, revealing a passage to the east. She enters it.', [now_, isin('player', old_)], [*seen_, setf('secret_door')]),
            ('The princess appears from behind some rocks, as though she had walked through a wall.', [now_, isin('player', to_)], [*then_, setf('secret_door')])]
    if i_ == 8: strolls.append(('The princess enters the gazebo, although you would never get past the debris. She must be magically protected.', [now_, isin('player', old_), any_of(on('vapors_gazebo_room'), on('debris_gazebo_room'))], seen_))
    strolls += [({'garden_north': 'The princess enters the gazebo.', 'ravine_ledge': 'The princess climbs daintily down the rock face.'}.get(old_, f'The princess walks {dir_}. She glances back at you as she goes.'), [now_, isin('player', old_)], seen_),
        ({'gazebo_room': 'The princess joins you in the gazebo.', 'deep_ford': 'The princess climbs down the rock wall onto the beach.'}.get(to_, f'The princess enters from the {from_}. She seems surprised to see you.'), [now_, isin('player', to_)], then_), ('', [now_], then_)]
D('', [FL('princess_went', 'gte', 1), notin('player', '@anchor')], [setf('princess_went', 0)])
alarm('princess_in', *strolls)
D('', [], [roll('dawdle')]); D('', [on('princess_awake'), eq('princess_in', 1), FL('dawdle', 'gt', 75)], [setf('princess_in', 2)])
GIFT = 'Shyly, a unicorn peeks out of the hedges. It notices the princess and seems captivated. It approaches her and bows its head as though curtseying to her. Around its neck is a red satin ribbon on which is strung a delicate gold key. The princess takes the ribbon and uses it to tie up her hair. She looks at you and then, smiling, hands you the key and a fresh rose which she plucks from the arbor. "You may have use of such a thing," she says. "It is the least I can do for one who rescued me from a fate I dare not contemplate." With that, she mounts the unicorn (side-saddle, of course) and rides off into the gloom.'
change('gold_key', portable=True)
gives = lambda to: [chg('gold_key', 'hidden', True, False), mv('rose', to), mv('gold_key', to), mv('princess', None), mv('unicorn', None)]
alarm('unicorn_in', (GIFT, [at('gazebo_room', 'garden_north')], gives('player')), (GIFT, [at('gazebo_room', 'garden_north')], gives('@anchor')), ('', [], [mv('princess', None), mv('rose', 'gazebo_room')]))

# The dragon.
rouse = lambda n: [add('anger', n), setf('dragon_on')]
spoken('dragon', 'The dragon looks amused. He speaks in a voice so deep you feel it rather than hear it, but the tongue is unknown to you. You find yourself almost hypnotized.', (), rouse(2))
rule('examine', "He turns and looks back at you, his cat's eyes yellow in the gloom. You start to feel weak, and quickly turn away.", 'dragon', (), rouse(1), p=20)
TEASED = ['Dragon hide is tough as steel, but you have succeeded in annoying him a bit. He looks at you as if deciding whether or not to eat you.', 'That captured his interest. He stares at you balefully.', 'The dragon is surprised and interested (for the moment).', "You've made him rather angry. You had better be very careful now.", 'That did no damage, but he turns his smoky yellow eyes in your direction and sighs.']
for v_ in ('attack', 'break'):
    pick(v_, TEASED, 'dragon', ops=rouse(4), p=20, instrument='*')
    pick(v_, ['(with the elvish sword)\n'+t_ for t_ in TEASED], 'dragon', when=[held('sword')], ops=rouse(4), p=19)
pick('kick', TEASED, 'dragon', ops=rouse(4), p=20)
bold('turn on', 'With your bare hands? I doubt the dragon even noticed.', 'dragon', (), rouse(4)); rule('attack', 'With your bare hands? I doubt the dragon even noticed.', 'dragon', (), rouse(4), p=21, instrument='hands')
BOMB = [on('fuse_lit'), isin('fuse', 'brick')]
rule('give', 'The dragon refuses your gift.', '*', (), rouse(1), p=20, context='dragon')
for t_ in VALUES: rule('give', 'The dragon is pleased by your gift, excuses himself for a moment, and returns without it.', t_, [held(t_)], [*rouse(1), mv(t_, 'chest')], p=21, context='dragon', refusal='The dragon refuses your gift.')
rule('give', 'The dragon snakes his long red tongue around the bomb and politely swallows it. A few moments later he belches and smoke curls out of his nostrils.', 'brick', [held('brick'), *BOMB], [*rouse(3), mv('brick', None)], p=22, context='dragon')
beast = isin('dragon', '@anchor'); quiet = [setf('anger', 0), setf('dragon_on', False)]
BORED = 'The dragon tires of this game. With an almost bored yawn, he opens his mouth and '
BACK = 'The dragon doubles back and charges into the room, maddened by your attempt to sneak past him. His eyes glow with a white heat of anger.\n'
FLAME = 'As the dragon enters, he sees his reflection on the icy surface of the glacier at its western end. He becomes enraged: There is another dragon here, behind that glass, he thinks! Dragons are smart, but sometimes naive, and this one has never seen ice before. He rears up to his full height to challenge this intruder into his territory. He roars a challenge! The intruder responds! The dragon takes a deep breath, and out of his mouth pours a massive gout of flame. It washes over the ice, which melts rapidly, sending out torrents of water and a huge cloud of steam! You manage to clamber up to a small shelf, but the dragon is terrified! A huge splash goes down his throat! There is a muffled explosion and the dragon, a puzzled expression on his face, dies. He is carried away by the water.\n\nWhen the flood recedes you climb gingerly down. While no trace of the dragon can be found, the melting of the ice has revealed a passage leading west.'
proof = eq('spell', 10); burning = FL('anger', 'gt', 6); cold = upto('anger', 0); limits = at('carousel_room', 'tiny_room', 'ravine_ledge', 'fresco_room')
home = [mv('dragon', 'dragon_room'), *quiet]
tired = [setf('tired'), *home]
every('dragon', [on('dragon_on')],
    (BORED+'blasts you with a great gout of fire, but it washes over you harmlessly.', [burning, proof], []),
    (BORED+'incinerates you in a blast of white-hot dragon fire.', [burning], [*home, die]),
    (BACK+"A huge ball of flame envelops you, but you don't even feel the heat. The dragon is puzzled, but not too puzzled to crush you in his jaws.", [isin('player', 'dragon_room'), notin('dragon', 'dragon_room'), proof], [mv('dragon', 'dragon_room'), die]),
    (BACK+'Worse for you, his mouth opens and a great gout of flame puffs out and consumes you on the spot.', [isin('player', 'dragon_room'), notin('dragon', 'dragon_room')], [mv('dragon', 'dragon_room'), die]),
    ('The dragon looks bored.', [cold, upto('scales', 50), beast], []),
    ('The dragon is no longer around. He must have become bored with you.', [cold, isin('player', 'glacier_room')], home),
    ('The dragon seems to have lost interest in you.', [cold, beast, isin('player', 'dragon_room')], home),
    ('The dragon seems to have lost interest in you. He wanders off.', [cold, beast], home), ('', [cold], home),
    ('The dragon will follow no further.', [limits, upto('scales', 25)], home), ('The dragon will follow no further.', [limits], []),
    (FLAME, [isin('player', 'glacier_room')], [mv('dragon', None), mv('ice', None), mv('dead_dragon', 'deep_ford'), setf('dragon_on', False), add('score', 5), setf('ice_melted')]),
    ('The dragon follows you, out of mingled curiosity and anger.', [notin('dragon', '@anchor')], [mv('dragon', '@anchor')]),
    ('The dragon continues to watch you carefully.', [], []), rolls=('scales',))
D('', [on('dragon_on')], [add('anger', -2)]); D('', [FL('anger', 'lt', 0)], [setf('anger', 0)])
change('dead_dragon', portable=True); by['dead_dragon']['components']['takeable'] = False
rule('melt', 'What do you want to melt the {said_target} with?', 'ice', p=9, free=True); rule('melt', "This is a big glacier; you'll need a lot of heat.", 'ice', p=9, instrument='*')
HALL = 'This is a large hall of ancient lava, since worn smooth by the movement of a glacier. A large passage exits to the east and an upward lava tube is at the top of a jumble of fallen rocks.'
room('glacier_room', HALL); room('glacier_room', HALL+'\nA damp and scorched passage leads west. It is still partly full of steam.', [on('ice_melted')], 1)

# The sword glows near whoever may be an enemy.
FOES = ('unicorn', 'dragon', 'princess', 'cerberus', 'gnome', 'genie', 'wizard', 'gnome_of_zurich')
glowing = [held('sword'), on('sword_on')]
tick('', [held('sword'), off('sword_on')], [setf('sword_on')], 85); 
def glow():
    D('', glowing, [setf('near_foe', 0)])
    for r_ in ROOMS:
        beyond = sorted({low(x['to']) for x in T[r_]['exits'].values() if 'to' in x})
        homes = [isin(f_, n_) for n_ in beyond for f_ in FOES]
        if homes: D('', [*glowing, isin('player', low(r_)), any_of(*homes)], [setf('near_foe', 1)])
    D('', [*glowing, any_of(*(isin(f_, '@anchor') for f_ in FOES))], [setf('near_foe', 2)])
    for n_, t_ in enumerate(('Your sword is no longer glowing.', 'Your sword is glowing with a faint blue glow.', 'Your sword has begun to glow very brightly.')):
        D(t_, [*glowing, eq('near_foe', n_), FL('glow', 'ne', n_)], [setf('glow', n_)])
    D('', [on('sword_on'), notin('sword', 'player')], [setf('sword_on', False)])
rule('examine', 'The hedges are shaped like various animals: dogs, serpents, dragons, and the like, and they are vaguely troubling to look at.', 'hedges', p=20)
rule('go through', '', 'gazebo', ops=[tp('player', 'gazebo_room')], p=20, location='garden_north'); rule('go through', "You're already in it.", 'gazebo', p=20, location='gazebo_room')

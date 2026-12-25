# ---- the round room and beyond: dam, mirrors, dome, temple, Hades
def tp(who,to): return {'type':'TELEPORT','entity':who,'to_anchor':to}
gt=lambda f,v:FL(f,'gt',v)
within=lambda t_:{'or':[isin(t_,'player'),isin(t_,'@anchor')]}
def reveal(at,text,when=(),p=0): rule('@room',text,'eye',list(when),p=p,location=at)
FRESH_AT=lambda r_,b:{'type':'entity_has_component','entity':r_,'component':'seen','value':b}
def forget(r_): return setf(f'forget_{r_}')
for r_ in ('dam_room','loud_room','deep_canyon','reservoir_south','west_of_house'):  # described in full the next time
    for k_ in ('seen','visited'): rule('@tick','',when=[on(f'forget_{r_}'),has(r_,k_,True)],ops=[chg(r_,k_,True,False)],p=29.98)
    rule('@tick','',when=[on(f'forget_{r_}')],ops=[setf(f'forget_{r_}',False)],p=29.975)
ALIVE=[off('dying')]
C_=Seq(29969)
def fire(timer,out,when=(),ops=(),**k): C_(out,[*ALIVE,eq(timer,1),*when],ops,**k)
def run_down(timer):
    C_('',[*ALIVE,eq(timer,1)],[setf(timer,0)]); C_('',[*ALIVE,gt(timer,1)],[add(timer,-1)])
# At the end of the turn, where one is.
C_('You notice that the water level here is rising rapidly. The currents are also becoming stronger. Staying here seems quite perilous!',[*ALIVE,isin('player','reservoir'),on('low_tide'),off('gates_open'),off('dead'),off('aboard')])
C_('',[*ALIVE,isin('player','tiny_cave'),isin('candles','player'),has('candles','light',True)],[roll('gust',100)])
for luck,most in ((off('unlucky'),49),(on('unlucky'),79)):
    C_('A gust of wind blows out your candles!',[*ALIVE,isin('player','tiny_cave'),isin('candles','player'),has('candles','light',True),luck,FL('gust','lte',most),FL('gust','gte',1)],[chg('candles','light',True,False),setf('candle_int',False),setf('blown'),setf('gust',0)])
C_('It is now completely dark.',[on('blown'),DARK]); C_('',[on('blown')],[setf('blown',False)])
HOWL='It is unbearably loud here, with an ear-splitting roar seeming to come from all around you. There is a pounding in your head which won\'t stop. With a tremendous effort, you scramble out of the room.\n'
C_(HOWL,[*ALIVE,isin('player','loud_room'),on('gates_open'),off('low_tide')],[setf('scramble'),roll('way',3)])
C_('The flames flicker wildly and appear to dance. The earth beneath your feet trembles, and your legs nearly buckle beneath you. The spirits cower at your unearthly power.',[*ALIVE,isin('player','entrance_to_hades'),on('xb'),off('xc'),isin('candles','player'),has('candles','light',True)],[setf('xc'),setf('xb_left',0),setf('xc_left',3)])
AFIRE=lambda t_:{'and':[isin(t_,'player'),has(t_,'light',True)]}
for f_ in ('match','candles','torch'): C_(f"How sad for an aspiring adventurer to light a {by[f_]['name']} in a room which reeks of gas. Fortunately, there is justice in the world.\n\n** BOOOOOOOOOOOM **",[*ALIVE,isin('player','gas_room'),eq('kindling',f_),{'or':[*map(AFIRE,('match','candles','torch'))]}],[setf('dying')])
C_('Oh dear. It appears that the smell coming from this room was coal gas. I would have thought twice about carrying flaming objects in here.\n\n** BOOOOOOOOOOOM **',[*ALIVE,isin('player','gas_room'),{'or':[*map(AFIRE,('match','candles','torch'))]}],[setf('dying')])
C_('',[],[setf('kindling',False)])
# What was set going, the latest first.
IN_WOODS={'or':[isin('player',r_) for r_ in ('forest_1','forest_2','forest_3','path','up_a_tree')]}
C_('',[*ALIVE,IN_WOODS],[roll('song',100)]); C_('You hear in the distance the chirping of a song bird.',[*ALIVE,IN_WOODS,FL('song','lte',15)])
RIVER=['river_1','river_2','river_3','river_4','river_5']; SPEED=dict(zip(RIVER,(4,4,3,2,1)))
C_('',[{'or':[gt('flow',0)]},*[notin('player',r_) for r_ in RIVER]],[setf('flow',0)])
for a_,b_ in zip(RIVER,RIVER[1:]): C_('The flow of the river carries you downstream.\n',[*ALIVE,eq('flow',1),isin('player',a_)],[tp('player',b_),mv('inflated_boat',b_),setf('flow',0),setf('swept'),setf('whisked')])
C_("Unfortunately, the magic boat doesn't provide protection from the rocks and boulders one meets at the bottom of waterfalls. Including this one.",[*ALIVE,eq('flow',1),isin('player','river_5')],[setf('dying'),setf('flow',0)])
C_('',[*ALIVE,gt('flow',1)],[add('flow',-1)])
for a_ in RIVER: C_('',[on('swept'),isin('player',a_)],[setf('swept',False),setf('flow',SPEED[a_])])
JEER='The tension of this ceremony is broken, and the wraiths, amused but shaken at your clumsy attempt, resume their hideous jeering.'
fire('xc_left',JEER,[isin('player','entrance_to_hades')],[setf('xc',False),setf('xb',False)])
fire('xc_left','',(),[setf('xc',False),setf('xb',False)]); run_down('xc_left')
fire('hot_left','',(),[mv('hot_bell',None),mv('bell','entrance_to_hades')])
fire('hot_left','The bell appears to have cooled down.',[isin('player','entrance_to_hades')]); run_down('hot_left')
fire('xb_left',JEER,[isin('player','entrance_to_hades')]); fire('xb_left','',(),[setf('xb',False)]); run_down('xb_left')
fire('match_left','The match has gone out.',(),[chg('match','light',True,False)]); run_down('match_left')
for i,t_ in enumerate(('up to your ankles.','up to your shin.','up to your knees.','up to your hips.','up to your waist.','up to your chest.','up to your neck.')):
    C_('The water level here is now '+t_,[*ALIVE,isin('player','maintenance_room'),on('leaking'),{'or':[eq('water',2*i),eq('water',2*i+1)]}])
C_('',[*ALIVE,on('leaking')],[add('water',1)])
C_('',[*ALIVE,on('leaking'),FL('water','gte',14)],[setf('leaking',False),setf('flooded'),setf('soaked')])
C_("I'm afraid you have done drowned yourself.",[on('soaked'),isin('player','maintenance_room')],[setf('dying')]); C_('',[on('soaked')],[setf('soaked',False)])
rise=[off('gates_open')]; fall=[on('gates_open')]; new=lambda *l:[forget(r_) for r_ in l]
C_('',[*ALIVE,eq('tide',1),*rise,isin('trunk','reservoir')],[mv('trunk','deep')])
fire('tide','The boat lifts gently out of the mud and is now floating on the reservoir.',[*rise,isin('player','reservoir'),on('aboard')],[setf('low_tide',False),setf('tide',0),*new('deep_canyon','loud_room')])
fire('tide','You are lifted up by the rising river! You try to swim, but the currents are too strong. You come closer, closer to the awesome structure of Flood Control Dam #3. The dam beckons to you. The roar of the water nearly deafens you, but you remain conscious as you tumble over the dam toward your certain doom among the rocks at its base.',[*rise,isin('player','reservoir')],[setf('dying'),setf('low_tide',False),setf('tide',0),*new('deep_canyon','loud_room')])
SHORE={'or':[isin('player','reservoir_north'),isin('player','reservoir_south')]}
fire('tide','A sound, like that of flowing water, starts to come from below.',[*rise,isin('player','deep_canyon')])
fire('tide','All of a sudden, an alarmingly loud roaring sound fills the room. Filled with fear, you scramble away.',[*rise,isin('player','loud_room')],[setf('scramble'),roll('way',3)])
fire('tide','You notice that the water level has risen to the point that it is impossible to cross.',[*rise,SHORE])
fire('tide','The water level has dropped to the point at which the boat can no longer stay afloat. It sinks into the mud.',[*fall,isin('player','reservoir'),on('aboard')])
fire('tide','The roar of rushing water is quieter now.',[*fall,isin('player','deep_canyon')])
fire('tide','The water level is now quite low here and you could easily cross over to the other side.',[*fall,SHORE])
fire('tide','',rise,[setf('low_tide',False),*new('deep_canyon','loud_room')])
fire('tide','',fall,[setf('low_tide'),*new('deep_canyon','loud_room')])
C_('',[*ALIVE,eq('tide',1),*fall,isin('trunk','deep')],[mv('trunk','reservoir')]); run_down('tide')
def burn_down(thing,count,alight,steps,end):
    C_('',[*ALIVE,*alight],[add(count,1)])
    for n_,t_ in steps: C_(t_,[*ALIVE,*alight,eq(count,n_),within(thing)])
    C_(f"You'd better have more light than from the {by[thing]['name']}.",[*ALIVE,*alight,FL(count,'gte',end),within(thing)])
    C_('',[*ALIVE,*alight,FL(count,'gte',end),has(thing,'light',True)],[chg(thing,'light',True,False)])
burn_down('lamp','oil',[has('lamp','light',True)],((200,'The lamp appears a bit dimmer.'),(300,'The lamp is definitely dimmer now.'),(370,'The lamp is nearly out.')),385)
C_('',[has('candles','fresh',False),off('candle_once')],[setf('candle_int'),setf('candle_once')])
burn_down('candles','wax',[on('candle_int')],((40,'The candles grow shorter.'),(60,'The candles are becoming quite short.'),(70,"The candles won't last long now.")),75)
C_('',[on('candle_int'),FL('wax','gte',75)],[setf('candle_int',False)])
for i,to_ in enumerate(('damp_cave','round_room','deep_canyon')):
    C_('',[on('scramble'),eq('way',i+1)],[tp('player',to_),setf('scramble',False),setf('whisked')])
w_=[on('whisked')]; there=[mv('eye','@anchor'),setf('whisked',False)]
C_('',[*w_,has('@anchor','visited',False)],[chg('@anchor','visited',False,True)])
C_(BLACK,[*w_,DARK],there)
C_(FULL,[*w_,has('@anchor','seen',False)],[*there,chg('@anchor','seen',False,True)]); C_(NAME+THINGS,w_,there)
assert C_.n>29800,C_.n
rule('@tick','You are left in the dark...',when=[on('gone_out'),DARK],ops=[setf('gone_out',False)],p=39.6)
rule('@tick','',when=[on('gone_out')],ops=[setf('gone_out',False)],p=39.5)
# ---- places
CANYON='You are on the south edge of a deep canyon. Passages lead off to the east, northwest and southwest. A stairway leads down.'
reveal('deep_canyon',CANYON+' You can hear a loud roaring sound, like that of rushing water, from below.',[on('gates_open'),off('low_tide')],2)
reveal('deep_canyon',CANYON,[off('gates_open'),on('low_tide')],1); reveal('deep_canyon',CANYON+' You can hear the sound of flowing water from below.')
LOUD='This is a large room with a ceiling which cannot be detected from the ground. There is a narrow passage from east to west and a stone stairway leading upward.'
reveal('loud_room',LOUD+' The room is eerie in its quietness.',[on('loud_flag')],2); reveal('loud_room',LOUD+' The room is eerie in its quietness.',[off('gates_open'),on('low_tide')],1)
reveal('loud_room',LOUD+' The room is deafeningly loud with an undetermined rushing sound. The sound seems to reverberate from all of the walls, making it difficult even to think.')
MIRROR='You are in a large square room with tall ceilings. On the south wall is an enormous mirror which fills the entire wall. There are exits on the other three sides of the room.'
for r_ in ('mirror_room_1','mirror_room_2'):
    reveal(r_,MIRROR+'\nUnfortunately, the mirror has been destroyed by your recklessness.',[on('mirror_mung')],1); reveal(r_,MIRROR)
GATES='You are outside a large gateway, on which is inscribed\n\n  Abandon every hope all ye who enter here!\n\nThe gate is open; through it you can see a desolation, with a pile of mangled bodies in one corner. Thousands of voices, lamenting some hideous fate, can be heard.'
reveal('entrance_to_hades',GATES,[on('lld_flag')],2); reveal('entrance_to_hades',GATES,[on('dead')],1)
reveal('entrance_to_hades',GATES+'\nThe way through the gate is barred by evil spirits, who jeer at your attempts to pass.')
DOME='You are at the periphery of a large dome, which forms the ceiling of another room below. Protecting you from a precipitous drop is a wooden railing which circles the dome.'
reveal('dome_room',DOME+'\nHanging down from the railing is a rope which ends about ten feet from the floor below.',[on('dome_flag')],1); reveal('dome_room',DOME)
TORCH='This is a large room with a prominent doorway leading to a down staircase. Above you is a large dome. Up around the edge of the dome (20 feet up) is a wooden railing. In the center of the room sits a white marble pedestal.'
reveal('torch_room',TORCH+'\nA piece of rope descends from the railing above, ending some five feet above your head.',[on('dome_flag')],1); reveal('torch_room',TORCH)
DAM='You are standing on the top of the Flood Control Dam #3, which was quite a tourist attraction in times far distant. There are paths to the north, south, and west, and a scramble down.\n'
PANEL='\nThere is a control panel here, on which a large metal bolt is mounted. Directly above the bolt is a small green plastic bubble'
TIDES=[(3,[on('low_tide'),on('gates_open')]),(2,[on('gates_open')]),(1,[on('low_tide')]),(0,[])]
for (p_,c_),t_ in zip(TIDES,('The water level behind the dam is low: The sluice gates have been opened. Water rushes through the dam and downstream.','The sluice gates are open, and water rushes through the dam. The water level behind the dam is still high.','The sluice gates are closed. The water level in the reservoir is quite low, but the level is rising quickly.','The sluice gates on the dam are closed. Behind the dam, there can be seen a wide reservoir. Water is pouring over the top of the now abandoned dam.')):
    reveal('dam_room',DAM+t_+PANEL+' which is glowing serenely.',[*c_,on('gate_flag')],2*p_+1); reveal('dam_room',DAM+t_+PANEL+'.',c_,2*p_)
SOUTH='\nThere is a path along the stream to the east or west, a steep pathway climbing southwest along the edge of a chasm, and a path leading into a canyon to the southeast.'
for (p_,c_),s_,n_ in zip(TIDES,('You are in a long room, to the north of which was formerly a lake. However, with the water level lowered, there is merely a wide stream running through the center of the room.','You are in a long room. To the north is a large lake, too deep to cross. You notice, however, that the water level appears to be dropping at a rapid rate. Before long, it might be possible to cross to the other side from here.','You are in a long room, to the north of which is a wide area which was formerly a reservoir, but now is merely a stream. You notice, however, that the level of the stream is rising quickly and that before long it will be impossible to cross here.','You are in a long room on the south shore of a large lake, far too deep and wide for crossing.'),
  ('You are in a large cavernous room, the south of which was formerly a lake. However, with the water level lowered, there is merely a wide stream running through there.','You are in a large cavernous area. To the south is a wide lake, whose water level appears to be falling rapidly.','You are in a cavernous area, to the south of which is a very wide stream. The level of the stream is rising rapidly, and it appears that before long it will be impossible to cross to the other side.','You are in a large cavernous room, north of a large lake.')):
    reveal('reservoir_south',s_+SOUTH,c_,p_); reveal('reservoir_north',n_+'\nThere is a slimy stairway leaving the room to the north.',c_,p_)
reveal('reservoir','You are on what used to be a large lake, but which is now a large mud pile. There are "shores" to the north and south.',[on('low_tide')],1)
reveal('reservoir','You are on the lake. Beaches can be seen north and south. Upstream a small stream enters the lake through a narrow cleft in the rocks. The dam can be seen downstream.')
# ---- the loud room answers with its own words
noisy=[off('loud_flag'),{'or':[{'and':[on('gates_open'),on('low_tide')]},{'and':[off('gates_open'),off('low_tide')]}]}]
rule('@any','{last_word} {last_word} ...',when=noisy,p=120,free=True,location='loud_room')
rule('echo','The acoustics of the room change subtly.\n\n'+NAME+THINGS,when=noisy,ops=[setf('loud_flag')],p=121,location='loud_room')
rule('echo','{last_word} {last_word} ...')
# ---- those already dead
D=on('dead'); d_=dict(when=[D],p=100)
rule('look','The room looks strange and unearthly and objects appear indistinct.\n\n'+FULL,'@none',**d_)
rule('look','The room looks strange and unearthly and objects appear indistinct.\nAlthough there is no light, the room seems dimly illuminated.\n\n'+FULL,'@none',[D,has('@anchor','dim',True)],p=101)
for vs_,t_ in (('break','All such attacks are vain in your condition.'),('open close eat drink turn burn tie untie rub inflate deflate','Even such an action is beyond your capabilities.'),('take','Your hand passes through its object.'),('drop throw','You have no possessions.')):
    for v_ in vs_.split(): rule(v_,t_,'*',**d_)
rule('attack','What do you want to attack the {said_target} with?','*',[D],p=100,free=True); rule('attack','All such attacks are vain in your condition.','*',[D],p=101,instrument='*')
for v_,t_ in (('wait',"Might as well. You've got an eternity."),('turn on','You need no light to guide you.'),('score',"You're dead! How can you think of your score?"),('inventory','You have no possessions.'),('diagnose','You are dead.'),('pray','Your prayers are not heard.')): rule(v_,t_,'*' if v_=='turn on' else '@none',**d_)
BACK='From the distance the sound of a lone trumpet is heard. The room becomes very bright and you feel disembodied. In a moment, the brightness fades and you find yourself rising as if from a long sleep, deep in the woods. In the distance you can faintly hear a songbird and the sounds of the forest.\n'
rule('pray',BACK,'@none',[D],[setf('dead',False),mv('halo',None),setf('revived'),tp('player','forest_1')],p=101,location='south_temple')
rule('@tick','',when=[on('revived'),isin('troll','troll_room')],ops=[setf('troll_flag',False)],p=89); rule('@tick','',when=[on('revived')],ops=[setf('revived',False)],p=88)
for t_ in ('@none','*'): rule('@any',"You can't even do that.",t_,[D],p=99,free=True)
rule('pray','If you pray enough, your prayers may be answered.','@none'); rule('pray','','@none',ops=[tp('player','forest_1')],p=1,location='south_temple')
# ---- mirrors
for a_,b_ in ((1,2),(2,1)):
    m_=f'mirror_{a_}'
    for from_,to_ in (('mirror_room_1','mirror_room_2'),('mirror_room_2','mirror_room_1')):  # the mirrors change rooms too
        rule('rub','There is a rumble from deep within the earth and the room shakes.',m_,[off('mirror_mung')],[tp('player',to_),mv('eye',to_),setf('quake')],p=5,location=from_)
    rule('look in','The mirror is broken into many pieces.',m_,[on('mirror_mung')],p=9); rule('look in','There is an ugly person staring back at you.',m_,p=8)
    rule('rub','You feel a faint tingling transmitted through the {said_instrument}.',m_,[off('mirror_mung')],p=6,instrument='*')
    rule('examine','The mirror is broken into many pieces.',m_,[on('mirror_mung')],p=9); rule('examine','There is an ugly person staring back at you.',m_,p=8)
    rule('take','The mirror is many times your size. Give up.',m_,p=5)
    for v_,k_ in (*(('break',dict(instrument=w_,instrument_any=True)) for w_ in ARMS),('attack',dict(instrument='*',instrument_any=True)),('throw',dict(target='*',context=m_))):
        k_=dict(k_); t_=k_.pop('target',m_)
        rule(v_,"Haven't you done enough damage already?",t_,[on('mirror_mung')],p=9,**k_)
        rule(v_,"You have broken the mirror. I hope you have a seven years' supply of good luck handy.",t_,ops=[setf('mirror_mung'),setf('unlucky')],p=8,**k_)
swap=lambda a,b:{'type':'TRANSFER','entity':'@all','from_container':a,'to_container':b}
for i,(a_,b_) in enumerate((('mirror_room_1','between'),('mirror_room_2','mirror_room_1'),('between','mirror_room_2'))): rule('@tick','',when=[on('quake')],ops=[swap(a_,b_)],p=77-i/10)
rule('@tick','',when=[on('quake')],ops=[mv('eye','@anchor'),setf('quake',False)],p=76.5)
# ---- the dam
more=lambda n:{'type':'TRANSFORM','entity':'player','component':'max_weight','add':n}
INTEGRAL='It is an integral part of the control panel.'
for t_ in ('bolt','bubble'): rule('take',INTEGRAL,t_,p=5)
TW=dict(instrument='wrench',instrument_any=True)
rule('turn',"The bolt won't turn with your best effort.",'bolt',p=5,**TW)
rule('turn','The sluice gates close and water starts to collect behind the dam.','bolt',[on('gate_flag'),on('gates_open')],[setf('gates_open',False),setf('tide',8),*new('reservoir_south','loud_room')],p=7,**TW)
rule('turn','The sluice gates open and water pours through the dam.','bolt',[on('gate_flag')],[setf('gates_open'),setf('tide',8),*new('reservoir_south')],p=6,**TW)
rule('turn',"The bolt won't turn using the {said_instrument}.",'bolt',p=4,instrument='*',instrument_any=True)
rule('turn',"Your bare hands don't appear to be enough.",'*'); rule('turn',"You can't turn that!",'*',p=1,instrument='*',instrument_any=True)
rule('oil',"Hmm. It appears the tube contained glue, not oil. Turning the bolt won't get any easier....",'bolt',p=5,instrument='*',instrument_any=True)
rule('oil','You probably put spinach in your gas tank, too.','*',instrument='*',instrument_any=True); rule('oil','What do you want to oil the {said_target} with?','*',p=-5,free=True); rule('oil','The all-purpose gunk isn\'t a lubricant.','*',p=4,instrument='putty',instrument_any=True)
for v_ in ('open','close'): rule(v_,"Sounds reasonable, but this isn't how.",'dam',p=5)
rule('plug','With a {said_instrument}? Do you know how big this dam is? You could only stop a tiny leak with that.','dam',p=5,instrument='*',instrument_any=True)
rule('plug','This has no effect.','*',instrument='*',instrument_any=True)
CLICK=[forget('dam_room')]
rule('push','Click.','yellow_button',ops=[*CLICK,setf('gate_flag')],p=5); rule('push','Click.','brown_button',ops=[*CLICK,setf('gate_flag',False)],p=5)
rule('push','The blue button appears to be jammed.','blue_button',p=5)
rule('push','There is a rumbling sound and a stream of water appears to burst from the east wall of the room (apparently, a leak has occurred in a pipe).','blue_button',[off('leaked')],[setf('leaked'),setf('leaking'),setf('water',1),mv('leak','maintenance_room')],p=6)
MR='maintenance_room'
rule('push','The lights within the room come on.','red_button',[has(MR,'dark',True)],[chg(MR,'dark',True,False),chg(MR,'dim',True,False)],p=6)
rule('push','The lights within the room shut off.','red_button',ops=[chg(MR,'dark',False,True),chg(MR,'dim',False,True)],p=5)
for c_ in ('blue','red','brown','yellow'): rule('read',"They're greek to you.",f'{c_}_button',p=5)
FIXED='By some miracle of Zorkian technology, you have managed to stop the leak in the dam.'
rule('plug',FIXED,'leak',[on('leaking')],[setf('leaking',False)],p=6,instrument='putty',instrument_any=True); rule('put',FIXED,'putty',[on('leaking')],[setf('leaking',False)],p=15,context='leak')
rule('plug','With a {said_instrument}?','leak',[on('leaking')],p=5,instrument='*',instrument_any=True)
rule('put',"The all-purpose gunk isn't a lubricant.",'putty',p=14,context='*')
rule('examine','The chests are all empty.','tool_chest',p=9)
CRUMBLE='The chests are so rusty and corroded that they crumble when you touch them.'
for v_ in ('take','open'): rule(v_,CRUMBLE,'tool_chest',ops=[mv('tool_chest',None)],p=5)
rule('put',CRUMBLE,'*',ops=[mv('tool_chest',None)],p=14,context='tool_chest')
rule('put','The tube refuses to accept anything.','*',p=15,context='tube')
rule('squeeze','The viscous material oozes into your hand.','tube',[has('tube','reach_inside',True),isin('putty','tube')],[more(100),mv('putty','player'),more(-100)],p=7)
rule('squeeze','The tube is apparently empty.','tube',[has('tube','reach_inside',True)],p=6); rule('squeeze','The tube is closed.','tube',p=5)
rule('squeeze','How singularly useless.','*'); 
for a_ in (*ACTORS,'ghosts'): rule('squeeze','The {name} does not understand this.',a_)
JEW=('trunk','jewels')
for v_ in ('open','close'): rule(v_,"The jewels are safely inside; there's no need to do that.",'trunk',p=6)
rule('examine','There are lots of jewels in there.','trunk',p=6); rule('put',"Don't be silly. It wouldn't be a trunk of jewels anymore.",'*',p=14,context='trunk')
# ---- rope and dome
tied=on('dome_flag')
rule('tie','The rope is already tied to it.','rope',[tied],p=7,context='railing')
rule('tie','The rope drops over the side and comes within ten feet of the floor.','rope',ops=[setf('dome_flag'),mv('rope','dome_room'),chg('rope','hidden',False,True)],p=6,context='railing')
by['rope']['components']['hidden']=False
rule('tie',"You can't tie the {name} to that.",'*',context='*'); 
rule('untie','The rope is now untied.','rope',[tied],[setf('dome_flag',False),chg('rope','hidden',True,False)],p=6); rule('untie','It is not tied to anything.','rope',p=5)
rule('untie','This cannot be tied, so it cannot be untied!','*')
rule('take','The rope is tied to the railing.','rope',[tied],p=9)
rule('drop','The rope drops gently to the floor below.','rope',[isin('rope','player')],[mv('rope','torch_room')],p=6,location='dome_room')
rule('climb','','rope',[tied],[tp('player','torch_room')],p=5,location='dome_room')
for t_ in ('pedestal',):
    for v_ in ('open','close'): rule(v_,"You can't do that.",t_,p=5)
rule('examine','It looks pretty much like a pedestal.','pedestal',p=20)
# ---- fire
IN_HAND=lambda t_:isin(t_,'player')
rule('examine','The torch is burning.','torch',p=9); rule('turn off','You nearly burn your hand trying to extinguish the flame.','torch',p=5)
LIT=lambda t_,b=True:has(t_,'light',b); FLAMES=('match','candles','torch')
rule('turn off','The match is out.','match',[LIT('match')],[chg('match','light',True,False),setf('match_left',0),setf('snuffed')],p=5)
rule('@tick',"It's pitch black in here!",when=[on('snuffed'),DARK],ops=[setf('snuffed',False)],p=41); rule('@tick','',when=[on('snuffed')],ops=[setf('snuffed',False)],p=40)
by['match']['components']['light']=False
out_=FL('struck','gte',5)
for v_ in ('turn on','burn'):
    rule(v_,"I'm afraid that you have run out of matches.",'match',[out_],[setf('struck',6)],p=9)
    strike=[add('struck',1),setf('match_left',2)]
    rule(v_,'One of the matches starts to burn.','match',[IN_HAND('match'),LIT('match')],strike,p=7)
    rule(v_,'One of the matches starts to burn.','match',[IN_HAND('match'),DARK],[*strike,chg('match','light',False,True),setf('look_again')],p=6)
    rule(v_,'One of the matches starts to burn.','match',[IN_HAND('match')],[*strike,chg('match','light',False,True)],p=5)
for v_ in ('count','open'):
    rule(v_,'You have no matches.','match',[out_],p=20)
    for n_ in range(5): rule(v_,f"You have {5-n_} match{'es' if n_<4 else ''}.",'match',[eq('struck',n_)],p=19)
rule('examine','The match is burning.','match',[LIT('match')],p=9); rule('examine',"The matchbook isn't very interesting, except for what's written on it.",'match',p=8)
melted=FL('wax','gte',75); kindle=[chg('candles','light',False,True),setf('candle_int'),setf('candle_once')]
for v_ in ('turn on','burn'):
    for held,pre,extra in ((True,'',[]),(False,'(Taken)\n',[mv('candles','player')])):
        h_=[IN_HAND('candles') if held else notin('candles','player')]; p_=20 if held else 40
        I_=lambda i_:dict(instrument=i_,instrument_any=True)
        rule(v_,pre+"Alas, there's not much left of the candles. Certainly not enough to burn.",'candles',[*h_,melted],extra,p=p_+9)
        rule(v_,pre+'(with the match)\nThe candles are already lit.','candles',[*h_,LIT('match'),LIT('candles')],extra,p=p_+2); rule(v_,pre+'(with the match)\nThe candles are lit.','candles',[*h_,LIT('match')],[*extra,*kindle],p=p_+1)
        rule(v_,pre+'You should say what to light them with.','candles',h_,extra,p=p_)
        rule(v_,pre+'The candles are already lit.','candles',[*h_,LIT('match'),LIT('candles')],extra,p=p_+8,**I_('match')); rule(v_,pre+'The candles are lit.','candles',[*h_,LIT('match')],[*extra,*kindle],p=p_+7,**I_('match'))
        rule(v_,pre+'You realize, just in time, that the candles are already lighted.','candles',[*h_,LIT('candles')],extra,p=p_+6,**I_('torch')); rule(v_,pre+'The heat from the torch is so intense that the candles are vaporized.','candles',h_,[mv('candles',None),setf('candle_int',False)],p=p_+5,**I_('torch'))
        [rule(v_,pre+f"With a {o_['name']}??!?",'candles',h_,extra,p=p_+4,**I_(o_['entity_id'])) for o_ in objs if o_['components']['takeable']]
rule('count',"Let's see, how many objects in a pair? Don't tell me, I'll get it.",'candles',p=5); rule('count','You have lost your mind.','*',p=-1)
rule('turn off','The flame is extinguished.','candles',[LIT('candles')],[chg('candles','light',True,False),setf('candle_int',False),setf('candle_once'),setf('pinched')],p=6); rule('turn off','The candles are not lighted.','candles',ops=[setf('candle_int',False)],p=5)
rule('@tick',"It's really dark in here....",when=[on('pinched'),DARK],ops=[setf('pinched',False)],p=41); rule('@tick','',when=[on('pinched')],ops=[setf('pinched',False)],p=40)
rule('examine','The candles are burning.','candles',[LIT('candles')],p=9); rule('examine','The candles are out.','candles',p=8)
BURNS=[low(n) for n in OBJ if 'BURNBIT' in T[n].get('FLAGS',[]) and low(n)!='book']
rule('burn','What do you want to burn the {said_target} with?','*',p=-5,free=True)
for o_ in objs:
    if o_['components']['takeable']: rule('burn',f"With a {o_['name']}??!?",'*',p=11,instrument=o_['entity_id'])
for f_ in FLAMES:
    F_=dict(instrument=f_)
    rule('burn',"You can't burn a {name}.",'*',[LIT(f_)],p=12,**F_)
    rule('burn','A booming voice says "Wrong, cretin!" and you notice that you have turned into a pile of dust. How, I can\'t imagine.','book',[LIT(f_)],[mv('book',None),setf('dying')],p=14,**F_)
    rule('burn','The voice of the guardian of the dungeon booms out from the darkness, "Your disrespect costs you your life!" and places your head on a sharp pole.','bodies',[LIT(f_)],[setf('dying')],p=14,**F_)
    for t_ in BURNS:
        rule('burn','The {name} catches fire. Unfortunately, you were holding it at the time.',t_,[LIT(f_),IN_HAND(t_)],[mv(t_,None),setf('dying')],p=14,**F_); rule('burn','The {name} catches fire and is consumed.',t_,[LIT(f_)],[mv(t_,None)],p=13,**F_)
rule('turn on','If you wish to burn the {name}, you should say so.','*',[{'or':[has('@target','entity_burns',True)]}],p=-1)
for t_ in (*BURNS,'book'): rule('turn on','If you wish to burn the {name}, you should say so.',t_,p=-2)
spent=FL('oil','gte',385)
rule('turn on',"A burned-out lamp won't light.",'lamp',[spent],p=9); rule('turn off','The lamp has already burned out.','lamp',[spent],p=9); rule('examine','The lamp has burned out.','lamp',[spent],p=12)
rule('throw','The lamp has smashed into the floor, and the light has gone out.','lamp',[IN_HAND('lamp')],[mv('lamp',None),mv('broken_lamp','@anchor'),setf('gone_out')],p=15)
rule('throw','(at the you)\nThe lamp has smashed into the floor, and the light has gone out.','lamp',[IN_HAND('lamp')],[mv('lamp',None),mv('broken_lamp','@anchor'),setf('gone_out')],p=16,context='@none')
# ---- temple and Hades
for v_,t_ in (('open','The book is already open to page 569.'),('close','As hard as you try, the book cannot be closed.'),('turn','Beside page 569, there is only one other page with any legible printing on it. Most of it is unreadable, but the subject seems to be the banishment of evil. Apparently, certain noises, lights, and prayers are efficacious in this regard.')): rule(v_,t_,'book',p=25)
rule('open','The gold coffin opens.\n'+T['SCEPTRE']['FDESC'],'coffin',[has('coffin','reach_inside',False),isin('sceptre','coffin'),has('sceptre','fresh',True)],[chg('coffin','reach_inside',False,True)],p=7)
rule('wave','A dazzling display of color briefly emanates from the sceptre.','sceptre',p=5); rule('raise','A dazzling display of color briefly emanates from the sceptre.','sceptre',p=5)
H='entrance_to_hades'; spirits=[off('lld_flag')]
rule('ring','Ding, dong.','bell',[IN_HAND('bell')],p=5); rule('ring','(Taken)\nDing, dong.','bell',ops=[mv('bell','player')],p=4)
rule('ring','How, exactly, can you ring that?','*',[IN_HAND('@target')],p=1); rule('ring','(Taken)\nHow, exactly, can you ring that?','*',[has('@target','takeable',True)],[mv('*','player')]); rule('ring','How, exactly, can you ring that?','*',p=-1)
RED='The bell suddenly becomes red hot and falls to the ground. The wraiths, as if paralyzed, stop their jeering and slowly turn to face you. On their ashen faces, the expression of a long-forgotten terror takes shape.'
hot=[mv('bell',None),mv('hot_bell',H),setf('xb'),setf('xb_left',6),setf('hot_left',20)]
rule('ring',RED,'bell',spirits,hot,p=7,location=H)
CONFUSED=RED+'\nIn your confusion, the candles drop to the ground (and they are out).'; let_go=[mv('candles',H),setf('candle_int',False)]
rule('ring',CONFUSED,'bell',[*spirits,IN_HAND('candles')],[*hot,*let_go],p=8,location=H); rule('ring',CONFUSED,'bell',[*spirits,IN_HAND('candles'),LIT('candles')],[*hot,*let_go,chg('candles','light',True,False)],p=9,location=H)
rule('take','The bell is very hot and cannot be taken.','hot_bell',p=5); rule('ring','The bell is too hot to reach.','hot_bell',p=5); rule('rub','The heat from the bell is too intense.','hot_bell',p=5)
for v_ in ('rub','ring'):
    rule(v_,'The heat from the bell is too intense.','hot_bell',p=6,instrument='*')
    for t_ in BURNS: rule(v_,f"The {by[t_]['name']} burns and is consumed.",'hot_bell',ops=[mv(t_,None)],p=7,instrument=t_)
rule('read','Each word of the prayer reverberates through the hall in a deafening confusion. As the last word fades, a voice, loud and commanding, speaks: "Begone, fiends!" A heart-stopping scream fills the cavern, and the spirits, sensing a greater power, flee through the walls.','book',[*spirits,on('xc'),IN_HAND('book')],[mv('ghosts',None),setf('lld_flag'),setf('xc_left',0)],p=30,location=H)
for t_ in ('ghosts','@none','*'):
    rule('exorcise',"You aren't equipped for an exorcism.",t_,spirits,p=40,location=H); rule('exorcise','You must perform the ceremony.',t_,[*spirits,*map(IN_HAND,('bell','book','candles'))],p=41,location=H)
rule('exorcise','What a bizarre concept!','*')
rule('talk','The spirits jeer loudly and ignore you.\nThe number of ghosts pauses for a moment, perhaps thinking that you should reread the manual.','ghosts',p=30)
rule('attack','How can you attack a spirit with material objects?','ghosts',p=40,instrument='*',instrument_any=True); rule('attack','What do you want to attack the {said_target} with?','ghosts',p=28,free=True); rule('break','How can you attack a spirit with material objects?','ghosts',p=40,instrument='*',instrument_any=True)
for w_ in WEAPONS: rule('attack',f'(with the {WNAME[w_]})\nHow can you attack a spirit with material objects?','ghosts',[IN_HAND(w_)],p=31+WEAPONS.index(w_))
rule('@any','You seem unable to interact with these spirits.','ghosts',p=27)
rule('@any','The gate is protected by an invisible force. It makes your teeth ache to touch it.','gate',p=27)
rule('take','A force keeps you from taking the bodies.','bodies',p=5)
rule('break','The voice of the guardian of the dungeon booms out from the darkness, "Your disrespect costs you your life!" and places your head on a sharp pole.','bodies',ops=[setf('dying')],p=9,instrument='*',instrument_any=True)
rule('@tick','',when=[isin('player','south_temple'),isin('coffin','player')],ops=[setf('coffin_cure',False)],p=69); rule('@tick','',when=[isin('player','south_temple'),notin('coffin','player')],ops=[setf('coffin_cure')],p=69)
# ---- reading and breaking
rule('read','(Taken)\n{text}','*',[has('@target','readable',True),has('@target','takeable',True),has('@target','fresh',True),notin('@target','player')],[mv('*','player'),chg('*','fresh',True,False)],p=12,refusal='{text}')
rule('read','(Taken)\n{text}','*',[has('@target','readable',True),has('@target','takeable',True),notin('@target','player')],[mv('*','player')],p=11,refusal='{text}')
rule('read','{text}','*',[has('@target','readable',True)],p=10)
rule('read','(Taken)\nHow does one read a {name}?','*',[has('@target','takeable',True),has('@target','fresh',True),notin('@target','player')],[mv('*','player'),chg('*','fresh',True,False)],p=2,refusal='How does one read a {name}?'); rule('read','(Taken)\nHow does one read a {name}?','*',[has('@target','takeable',True),notin('@target','player')],[mv('*','player')],p=1,refusal='How does one read a {name}?')
rule('examine','{text}','*',[has('@target','readable',True)],p=4)
rule('break','What do you want to break the {said_target} with?','*',p=-5,free=True); rule('break','Trying to destroy the {name} with a {said_instrument} is futile.','*',p=1,instrument='*',instrument_any=True)
for w_ in ARMS:
    rule('break','Nice try.','*',p=2,instrument=w_,instrument_any=True)
    rule('break',"Congratulations! Unlike the other vandals, who merely stole the artist's masterpieces, you have destroyed one.",'painting',ops=[setf('vandal')],p=5,instrument=w_,instrument_any=True)
rule('@scene','There is a worthless piece of canvas here.','painting',[on('vandal')],p=10)
# ---- water
here_=has('@anchor','has_global_water',True); full=isin('water','bottle'); bottle_=IN_HAND('bottle')
THANKS='Thank you very much. I was rather thirsty (from all this talking, probably).'
rule('drink',THANKS,'global_water',p=5); rule('drink',THANKS,'water',[here_],p=6)
corked=has('bottle','uncorked',False); in_it=isin('water','bottle')
rule('open','Opened.','bottle',[corked],[chg('bottle','uncorked',False,True)],p=6); rule('open','It is already open.','bottle',p=5)
rule('close','Closed.','bottle',[has('bottle','uncorked',True)],[chg('bottle','uncorked',True,False)],p=6); rule('close','It is already closed.','bottle',p=5)
rule('drink',"You'll have to open the glass bottle first.",'water',[corked,bottle_],p=7)
for v_ in ('drop','pour','give'): rule(v_,'The bottle is closed.','water',[corked,in_it],p=13); rule(v_,'The bottle is closed.','water',[corked,in_it],p=13,context='*')
rule('take',"You can't reach something that's inside a closed container.",'water',[corked,in_it,notin('bottle','player')],p=13); rule('take','The bottle is closed.','water',[corked,in_it,bottle_],p=14)
rule('fill','The bottle is closed.','bottle',[corked,bottle_,here_],p=20)
for i_ in ('global_water','water'): rule('fill','The bottle is closed.','bottle',[corked,bottle_],p=20,instrument=i_)
rule('take','The bottle is closed.','global_water',[corked,bottle_],p=6)
rule('drink',THANKS,'water',[bottle_],[mv('water',None)],p=5); rule('drink','You have to be holding the glass bottle first.','water',p=4)
rule('drink',"I don't think that the {name} would agree with you.",'*',p=-1)
FILLED='The bottle is now full of water.'; SLIPS='The water slips through your fingers.'
rule('fill','There is nothing to fill it with.','*'); rule('fill',FILLED,'bottle',[here_,bottle_],[mv('water','bottle')],p=5)
for i_ in ('global_water','water'):
    rule('fill','The water leaks out of the {name} and evaporates immediately.','*',ops=[mv('water',None)],p=6,instrument=i_)
    rule('fill',FILLED,'bottle',[bottle_,here_],[mv('water','bottle')],p=8,instrument=i_); rule('fill',SLIPS,'bottle',[bottle_,full],p=9,instrument=i_)
rule('take',FILLED,'global_water',[bottle_],[mv('water','bottle')],p=5); rule('take',SLIPS,'global_water',p=4)
SPILL='The water spills to the floor and evaporates immediately.'
for v_ in ('drop','pour'):
    rule(v_,SPILL,'water',ops=[mv('water',None)],p=8); rule(v_,SPILL,'global_water',p=8)
rule('throw','The water splashes on the walls and evaporates immediately.','water',ops=[mv('water',None)],p=16)
rule('pour',"You can't pour that.",'*',p=2,context='*'); rule('pour','Dropped.','*',[IN_HAND('@target')],[mv('*','@anchor')])
for o_ in objs:
    for w_ in ('water','global_water'): rule('pour',f"The water spills over the {o_['name']}, to the floor, and evaporates.",w_,ops=[mv('water',None)] if w_=='water' else [],p=9,context=o_['entity_id'])
rule('pour','The water evaporates before it gets close.','water',p=10,context='torch')
for t_ in ('match','candles'): rule('pour',f"The {by[t_]['name']} is extinguished.",'water',[LIT(t_)],[mv('water',None),chg(t_,'light',True,False)],p=10,context=t_)
rule('pour','The water cools the bell and is evaporated.\nThe bell appears to have cooled down.','water',ops=[mv('water',None),mv('hot_bell',None),mv('bell',H),setf('hot_left',0)],p=11,context='hot_bell')
rule('put','The water leaks out of the {said_context} and evaporates immediately.','water',ops=[mv('water',None)],p=15,context='*')
rule('swim','Go jump in a lake!'); rule('swim',"Swimming isn't usually allowed in the .",when=[here_],p=1)
rule('cross',"You can't cross that!",'*'); rule('cross',"It's too wide to cross.",'lake',p=5); rule('cross',"There's not much lake left....",'lake',[on('low_tide')],p=6); rule('cross','The other side is a sheer rock cliff.','stream',p=5); rule('cross',"It's too far to jump, and there's no bridge.",'chasm',p=5)
rule('jump','You look before leaping, and realize that you would never survive.','chasm',p=9)
rule('put','The {name} drops out of sight into the chasm.','*',[IN_HAND('@target')],[mv('*',None),setf('gone_out')],p=16,context='chasm')
rule('examine','The chimney leads upward, and looks climbable.','chimney',p=5,location='studio'); rule('examine','The chimney leads downward, and looks climbable.','chimney',p=5,location='kitchen')
rule('plug',"This has no effect.",'*',p=-1)
# Jumping where the way down is not one.
FELL=['You should have looked before you leaped.','In the movies, your life would be passing before your eyes.','Geronimo...']
for r_ in ROOMS:
    x_=T[r_]['exits'].get('DOWN',{})
    if 'else' not in x_: continue
    pick('jump',['This was not a very safe place to try jumping.\n'+t_ for t_ in FELL],'@none',when=[off(low(x_['if']))] if 'if' in x_ and x_['if']!='FALSE-FLAG' else [],ops=[setf('dying')],p=4,location=low(r_))
# How much one carries: hands may be too full, and the chimney takes the lamp and one thing more.
rule('@tick','',ops=[setf('empty_handed'),setf('burden',0),roll('fumble',100),setf('slim',False),setf('laden',False)],p=-80)
for o_ in objs:
    if o_['components']['takeable']: rule('@tick','',when=[isin(o_['entity_id'],'player')],ops=[add('burden',1),*([setf('empty_handed',False)] if o_['components']['weight']>4 else [])],p=-81)
for n_ in range(8,13): rule('take',"You're holding too many things already!",'*',[FL('burden','gte',n_),FL('fumble','lt',8*n_),notin('@target','player'),has('@target','takeable',True)],p=n_-6)
rule('@tick','',when=[isin('player','studio'),FL('burden','gte',1)],ops=[setf('laden')],p=-82); rule('@tick','',when=[isin('player','studio'),FL('burden','gte',1),FL('burden','lte',2),isin('lamp','player')],ops=[setf('slim')],p=-83)
# ---- what is not here
for v_ in 'turn plug oil rub ring fill break'.split(): rule(v_,"You can't see any {said_instrument} here!",'*',p=130,instrument='@absent',free=True)
for v_ in ('turn on','burn'): rule(v_,"You don't have that!",'*',p=130,instrument='@absent',free=True)
for v_ in 'put tie throw pour'.split(): rule(v_,"You can't see any {said_context} here!",'*',p=130,context='@absent',free=True)
for v_ in 'put throw pour'.split(): rule(v_,"You don't have that!",'@absent',p=131,context='@absent',free=True)
rule('tie',"Those things aren't here!",'@absent',p=131,context='@absent',free=True)
for v_ in 'turn plug oil rub ring fill break burn'.split(): rule(v_,"Those things aren't here!",'@absent',p=131,instrument='@absent',free=True)
rule('turn on',"Those things aren't here!",'@absent',p=131,instrument='@absent',free=True)
# ---- plain answers
for v_,t_ in (('stand','You are already standing, I think.'),('yell','Aaaarrrrgggghhhh!'),('curse','Such language in a high-class establishment like this!')): rule(v_,t_,'@none')
rule('shake','Shaken.','*',[has('@target','takeable',True)]); rule('shake',"You can't take it; thus, you can't shake it!",'*',p=-1); rule('pull',"You aren't an accomplished enough juggler.",'*')
rules[:]=[r_ for r_ in rules if 'entity_burns' not in str(r_)]
for r_ in rules:  # what sets fire to something is remembered until the end of the turn
    q_=r_['clique']
    if q_.get('verb') in ('turn on','burn') and q_.get('target') in ('match','candles','torch') and 'time_passes' not in r_: r_.setdefault('operators',[]).append(setf('kindling',q_['target']))
save('dam')

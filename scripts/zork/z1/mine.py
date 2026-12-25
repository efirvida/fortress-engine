# ---- the coal mine
MACH='This is a large, cold room whose sole exit is to the north. In one corner there is a machine which is reminiscent of a clothes dryer. On its face is a switch which is labelled "START". The switch does not appear to be manipulable by any human hand (unless the fingers are about 1/16 by 1/4 inch). On the front of the machine is a large lid, which is '
reveal('machine_room',MACH+'open.',[has('machine','reach_inside',True)],1); reveal('machine_room',MACH+'closed.')
FWEEP='    Fweep!\n'
GARLIC={'or':[isin('garlic','player'),isin('garlic','@anchor')]}; NOGARLIC=[notin('garlic','player'),notin('garlic','@anchor')]
GRAB=FWEEP*3+'\nThe bat grabs you by the scruff of your neck and lifts you away....\n'
snatch=[setf('snatched'),roll('drop',8)]
rule('@scene','In the corner of the room on the ceiling is a large vampire bat who is obviously deranged and holding his nose.','bat',[GARLIC],p=20)
rule('@scene','A large vampire bat, hanging from the ceiling, swoops down at you!','bat',p=19)
in_=[came,isin('player','bat_room'),off('dead'),*NOGARLIC]
rule('@tick',BLACK+'\n'+GRAB,when=[*in_,DARK],ops=snatch,p=54); rule('@tick',FULL+'\n'+GRAB,when=[*in_,off('snatched')],ops=[chg('bat_room','seen',False,True),*snatch],p=53.5)
rule('@tick',FULL+'\n'+GRAB,when=[*in_,off('snatched')],ops=snatch,p=53)
for i,to_ in enumerate('mine_1 mine_2 mine_3 mine_4 ladder_top ladder_bottom squeeky_room mine_entrance'.split()):
    rule('@tick','',when=[on('snatched'),eq('drop',i+1)],ops=[tp('player',to_),mv('eye','bat_room'),setf('snatched',False)],p=52.9)
for v_,k_ in (('take',{}),('attack',dict(instrument='*',instrument_any=True)),('break',dict(instrument='*',instrument_any=True))):
    rule(v_,"You can't reach him; he's on the ceiling.",'bat',p=40,**k_); rule(v_,GRAB,'bat',NOGARLIC,snatch,p=41,**k_)
rule('talk',FWEEP*5+'\nThe bat pauses for a moment, perhaps thinking that you should reread the manual.','bat',p=40)
# Wherever one is taken, what is part of the place is there.
for r_ in [r_ for r_ in rules if r_['priority']==90000 and 'has_' in str(r_.get('when'))]:
    n_=f'tick_{len(rules)+1}'; rules.append({**r_,'hyper_edge_id':n_,'name':n_,'priority':-90000})
# The basket and its chain.
rule('raise','The basket is raised to the top of the shaft.','raised_basket',[isin('raised_basket','lower_shaft')],[mv('raised_basket','shaft_room'),mv('lowered_basket','lower_shaft')],p=95)
rule('lower','The basket is lowered to the bottom of the shaft.','raised_basket',[isin('raised_basket','shaft_room')],[mv('raised_basket','lower_shaft'),mv('lowered_basket','shaft_room'),setf('light_out')],p=95)
rule('raise','The basket is raised to the top of the shaft.','lowered_basket',[isin('raised_basket','lower_shaft')],[mv('raised_basket','shaft_room'),mv('lowered_basket','lower_shaft'),setf('light_out')],p=95)
rule('lower','The basket is lowered to the bottom of the shaft.','lowered_basket',[isin('raised_basket','shaft_room')],[mv('raised_basket','lower_shaft'),mv('lowered_basket','shaft_room')],p=95)
for b_ in ('raised_basket','lowered_basket'):
    for v_ in ('raise','lower'): pick(v_,DUMMY,b_,p=94)
rule('take','The cage is securely fastened to the iron chain.','raised_basket',p=20)
rule('open','Opened.','raised_basket',[has('raised_basket','shut',True)],[chg('raised_basket','shut',True,False)],p=21); rule('open','It is already open.','raised_basket',p=20)
rule('close','Closed.','raised_basket',[has('raised_basket','shut',False)],[chg('raised_basket','shut',False,True)],p=21); rule('close','It is already closed.','raised_basket',p=20)
rule('put',"The basket isn't open.",'*',[has('raised_basket','shut',True)],p=16,context='raised_basket')
for v_ in ('read','find'): rule(v_,'It only SAYS "Granite Wall".','granite_wall',p=20,location='slide_room')
for v_ in ('take','raise','lower'): rule(v_,"The wall isn't granite.",'granite_wall',p=20,location='slide_room'); rule(v_,"It's solid granite.",'granite_wall',p=19)
FAR='The basket is at the other end of the chain.'
rule('@any',FAR,'lowered_basket',p=90); rule('put',FAR,'*',p=90,context='lowered_basket')
for v_ in ('take','move'): rule(v_,'The chain is secure.','chain',p=20)
for v_ in ('raise','lower'): rule(v_,'Perhaps you should do that to the basket.','chain',p=20)
rule('examine','The chain secures a basket within the shaft.','chain',p=20)
rule('smell','It smells like coal gas in here.','gas',p=20)
# Stairs and ladder: they lead where there is more of them.
for t_ in ('STAIRS','LADDER'):
    for r_ in ROOMS:
        if t_ not in T[r_].get('GLOBAL',[]): continue
        to_=T[r_]['exits'].get('UP',{}).get('to'); k_=dict(target=low(t_),location=low(r_))
        if 'UP' not in T[r_]['exits']: rule('climb',"You can't do that!",**k_)
        elif to_ in ROOMS and t_ in T[to_].get('GLOBAL',[]): rule('climb','',ops=[tp('player',low(to_))],**k_)
        else: rule('climb',f"The {T[t_]['DESC']} do{'' if t_=='STAIRS' else 'es'}n't lead upward.",**k_)
rule('go','You should say whether you want to go up or down.','stairs',p=5)
# The slide.
for v_ in ('climb','go'):
    rule(v_,'You tumble down the slide....','slide',ops=[tp('player','cellar')],p=5,location='slide_room')
    rule(v_,'You try to ascend the ramp, but it is impossible, and you slide back down.','slide',p=5,location='cellar')
rule('put','The {name} falls into the slide and is gone.','*',[IN_HAND('@target')],[mv('*','cellar')],p=16,context='slide')
pick('put',YUKS,'*',when=[has('@target','takeable',False)],p=15,context='slide')
# The machine.
rule('take','It is far too large to carry.','machine',p=20)
opened=has('machine','reach_inside',True); lid=chg('machine','reach_inside',False,True); bare={'type':'container_empty','room':'machine'}
pick('open',DUMMY,'machine',when=[opened],p=22); rule('open','The lid opens.','machine',[bare],[lid],p=21); rule('open','The lid opens, revealing {inside:@a}.','machine',ops=[lid],p=20)
rule('@scene','The machine contains:\n{inside:@listed|newest}','machine',[opened],p=14); rule('@scene','','machine',[opened,bare],p=15)
rule('close','The lid closes.','machine',[opened],[chg('machine','reach_inside',True,False)],p=21); pick('close',DUMMY,'machine',p=20)
rule('turn on',"It's not clear how to turn it on with your bare hands.",'machine',p=20)
for v_,t_ in (('turn','machine_switch'),('turn on','machine')):
    for o_ in objs:
        if o_['components']['takeable']: rule(v_,f"It seems that a {o_['name']} won't do.",t_,p=21,instrument=o_['entity_id'],instrument_any=True)
    S_=dict(instrument='screwdriver',instrument_any=True)
    rule(v_,"The machine doesn't seem to want to do anything.",t_,[opened],p=24,**S_)
    rule(v_,'The machine comes to life (figuratively) with a dazzling display of colored lights and bizarre noises. After a few moments, the excitement abates.',t_,ops=[setf('pressing')],p=23,**S_)
P_=on('pressing')
rule('@tick','',when=[P_,isin('coal','machine')],ops=[mv('coal',None),mv('diamond','machine'),setf('pressing',False)],p=88)
rule('@tick','',when=[P_],ops=[{'type':'TRANSFER','entity':'@all','from_container':'machine','to_container':'void'}],p=87)
rule('@tick','',when=[P_],ops=[mv('gunk','machine'),setf('pressing',False)],p=86)
rule('@any','The slag was rather insubstantial, and crumbles into dust at your touch.','gunk',ops=[mv('gunk',None)],p=95)
rule('@tick','',ops=[setf('lit')],p=-70); rule('@tick','',when=[DARK],ops=[setf('lit',False)],p=-71)
rule('@tick','',when=[isin('player','lower_shaft'),on('lit'),off('light_shaft')],ops=[setf('light_shaft'),add('score',13)],p=-72)
# Everything, one by one.
ON_TOP=[o_['entity_id'] for o_ in objs if 'SURFACEBIT' in T.get(o_['entity_id'].upper().replace('_','-'),{}).get('FLAGS',[])]
rule('@each take','','*',[has('@target','wanted',True),isin('@target','@context')],context='*')
rule('@each take','','*',[has('@target','wanted',True),{'or':[isin('@target','@anchor'),*(isin('@target',t_) for t_ in ON_TOP)]}],context='@none')
for v_ in ('drop','put','give'): rule('@each '+v_,'','*',[isin('@target','player'),notin('@target','void'),has('@target','takeable',True)])
rule('take',"There's nothing here you can take.",'@all')
rule('drop',"You don't have that!",'@all'); rule('throw','(at the you)\nYou can\'t use multiple direct objects with "throw".','@all')
save('mine')

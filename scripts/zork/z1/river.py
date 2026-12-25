# ---- the boat, the river and the rainbow
B='inflated_boat'; IN_BOAT=on('aboard'); ON_FOOT=off('aboard')
rule('@aboard',', in the magic boat','eye',[IN_BOAT]); 
rule('@vessel','The magic boat contains:\n{inside:@listed|newest}',B,[IN_BOAT]); rule('@vessel','',B,[IN_BOAT,{'type':'container_empty','room':B}],p=1)
rule('@scene','',B,[IN_BOAT],p=20)
rule('@scene','There is a pair of candles here (providing light).','candles',[LIT('candles'),has('candles','fresh',False)],p=12)
rule('@tick','',when=[IN_BOAT,notin(B,'@anchor')],ops=[mv(B,'@anchor')],p=98)
rule('@tick','',when=[on('dying'),IN_BOAT],ops=[setf('aboard',False)],p=-18)
WET=[tp_ for tp_ in WATER]
rule('@tick','',ops=[setf('deflate'),setf('afloat',False)],p=-60); rule('@tick','',when=[isin(B,'player')],ops=[setf('deflate',False)],p=-61); rule('@tick','',when=[IN_BOAT,off('low_tide')],ops=[setf('afloat')],p=-61)
# Getting in and out.
SHARP={'or':[isin(w_,'player') for w_ in ARMS]}
burst=[mv(B,None),mv('punctured_boat','@anchor')]
for v_ in ('board','go'):
    rule(v_,'You are now in the magic boat.',B,[isin(B,'@anchor')],[setf('aboard')],p=20)
    rule(v_,'Oops! Something sharp seems to have slipped and punctured the boat. The boat deflates to the sounds of hissing, sputtering, and cursing.',B,[isin(B,'@anchor'),SHARP],burst,p=21)
    rule(v_,'You are already in the magic boat!',B,[IN_BOAT],p=22); rule(v_,'The magic boat must be on the ground to be boarded.',B,p=19)
rule('board','You have a theory on how to board a {name}, perhaps?','*')
for t_ in ('@none',B):
    rule('disembark','You are on your own feet again.',t_,[IN_BOAT],[setf('aboard',False)],p=20)
    for r_ in WATER: rule('disembark','You realize that getting out here would be fatal.',t_,[IN_BOAT,*([off('low_tide')] if r_=='reservoir' else [])],p=21,location=r_)
rule('disembark',"You're not in that!",'*'); rule('disembark',"You're not in that!",'@none')
rule('take',"You're inside of it!",B,[IN_BOAT],p=30)
for t_,k_ in (('*',{}),):
    rule('drop','Dropped.',t_,[IN_BOAT,IN_HAND('@target')],[mv('*',B)],p=4)
LEFT="It seems that the {} didn't agree with the boat, as evidenced by the loud hissing noise issuing therefrom. With a pathetic sputter, the boat deflates, leaving you without."
for w_ in ARMS:
    n_=LEFT.format(by[w_]['name']); out_ops=[*burst,setf('aboard',False),setf('burst')]
    rule('drop',n_,w_,[IN_BOAT,IN_HAND(w_)],out_ops,p=90); rule('put',n_,w_,[IN_BOAT,IN_HAND(w_)],out_ops,p=90,context=B)
    for v_ in ('attack','break'): rule(v_,n_,'*',[IN_BOAT],out_ops,p=200+ARMS.index(w_),instrument=w_,instrument_any=True)
for t_ in TREASURES: rule('@tick','',when=[on('burst'),isin(t_,B)],ops=[mv(t_,'@anchor')],p=89)
for r_ in WATER:
    if r_ in RIVER: t_='In other words, fighting the fierce currents of the Frigid River. You manage to hold your own for a bit, but then you are carried over a waterfall and into some nasty rocks. Ouch!'
    else: t_='Another pathetic sputter, this time from you, heralds your drowning.'
    rule('@tick','\n'+t_,when=[on('burst'),isin('player',r_)],ops=[setf('dying')],p=88)
rule('@tick','',when=[on('burst')],ops=[setf('burst',False)],p=87)
# Launching.
LAUNCH=dict(dam_base='river_1',white_cliffs_north='river_3',white_cliffs_south='river_4',shore='river_5',sandy_beach='river_4',reservoir_south='reservoir',reservoir_north='reservoir',stream_view='in_stream')
for t_,pre in (('@none','(magic boat)\n'),(B,'')):
    for a_,b_ in LAUNCH.items():
        rule('launch',pre,t_,[IN_BOAT],[tp('player',b_),mv(B,b_),*([setf('flow',SPEED[b_])] if b_ in SPEED else [])],p=21,location=a_)
        if b_=='reservoir': rule('launch',pre+NOT_BY_BOAT,t_,[IN_BOAT,on('low_tide')],p=22,location=a_)
    for r_ in WATER:
        if r_!='river_5': rule('launch',pre+f"You are on the {'reservoir' if r_=='reservoir' else 'stream' if r_=='in_stream' else 'river'}, or have you forgotten?",t_,[IN_BOAT],p=21,location=r_)
    rule('launch',pre+"You can't launch it here.",t_,[IN_BOAT],p=20)
    rule('launch',pre+"You can't launch that by saying \"launch\"!",t_,[isin(B,'@anchor')] if t_=='@none' else [],p=19)
rule('launch','What do you want to launch?','@none',free=True); rule('launch',"That's pretty weird.",'*')
# Air.
I_,P_='inflatable_boat','punctured_boat'; AIR='The boat inflates and appears seaworthy.'
fill_=[mv(I_,None),mv(B,'@anchor')]; pump_=dict(instrument='pump',instrument_any=True)
for v_ in ('inflate','fill'):
    for pre,k_,w_,p_ in (('',pump_,[],30),('(with the hand-held air pump)\n',{},[IN_HAND('pump')],20)):
        rule(v_,pre+'The boat must be on the ground to be inflated.',I_,[*w_,notin(I_,'@anchor')],p=p_+2,**k_)
        rule(v_,pre+AIR+'\nA tan label is lying inside the boat.',I_,[*w_,off('label_moved')],fill_,p=p_+1,**k_); rule(v_,pre+AIR,I_,w_,fill_,p=p_,**k_)
        rule(v_,pre+'Inflating it further would probably burst it.',B,w_,p=p_,**k_); rule(v_,pre+'No chance. Some moron punctured it.',P_,w_,p=p_,**k_)
    for t_ in (I_,B,P_): rule(v_,'What do you want to inflate the {said_target} with?',t_,p=10,free=True)
    for t_,x_ in ((B,'Inflating it further would probably burst it.'),(P_,'No chance. Some moron punctured it.')): rule(v_,x_,t_,p=25,instrument='*')
for o_ in objs:
    if o_['components']['takeable']: rule('inflate',f"With a {o_['name']}? Surely you jest!",I_,p=26,instrument=o_['entity_id'],instrument_any=True)
rule('inflate','How can you inflate that?','*'); rule('inflate','How can you inflate that?','*',instrument='*'); rule('deflate','Come on, now!','*')
rule('@tick','',when=[notin('boat_label',B),off('label_moved')],ops=[setf('label_moved')],p=-62)
rule('deflate',"You can't deflate the boat while you're in it.",B,[IN_BOAT],p=22); rule('deflate','The boat must be on the ground to be deflated.',B,[notin(B,'@anchor')],p=21)
rule('deflate','The boat deflates.',B,ops=[mv(B,None),mv(I_,'@anchor')],p=20)
FIX='Well done. The boat is repaired.'
for at_ in ('player','@anchor'):
    f_=[mv(P_,None),mv(I_,at_)]; p_=20+(at_=='player')
    rule('plug',FIX,P_,[isin(P_,at_)],f_,p=p_,instrument='putty',instrument_any=True); rule('put',FIX,'putty',[isin(P_,at_)],f_,p=p_,context=P_)
for o_ in objs:
    if o_['components']['takeable'] and o_['entity_id']!='putty': rule('plug',f"With a {o_['name']}?",P_,p=19,instrument=o_['entity_id'],instrument_any=True)
rule('examine',"There's nothing special about the {name}.",B,p=20)
# The river itself.
rule('put','The {name} splashes into the water and is gone forever.','*',[IN_HAND('@target')],[mv('*',None),setf('gone_out')],p=14,context='river')
rule('put','You should get in the boat then launch it.',B,p=20,context='river')
for t_ in BURNS:
    if t_!=B: rule('put','The {name} floats for a moment, then sinks.',t_,[IN_HAND(t_)],[mv(t_,None)],p=16,context='river')
for v_ in ('jump','go'): rule(v_,'A look before leaping reveals that the river is wide and dangerous, with swift currents and large, half-hidden rocks. You decide to forgo your swim.','river',p=20)
# Sand.
rule('@tick','',when=[has('buoy','reach_inside',True),off('took_emerald')],ops=[setf('took_emerald'),add('score',5)],p=82)
SP=dict(instrument='shovel',instrument_any=True)
for i,t_ in enumerate(('You seem to be digging a hole here.',"The hole is getting deeper, but that's about it.",'You are surrounded by a wall of sand on all sides.')): rule('dig',t_,'sand',[eq('dug',i)],[add('dug',1)],p=20,**SP)
rule('dig','You can see a scarab here in the sand.','sand',[eq('dug',3),off('scarab_seen')],[add('dug',1),mv('scarab','sandy_cave'),setf('scarab_seen')],p=21,**SP); rule('dig','','sand',[eq('dug',3)],[add('dug',1)],p=20,**SP)
rule('dig','The hole collapses, smothering you.','sand',[eq('dug',4)],[setf('dug',0),setf('dying')],p=20,**SP); rule('dig','The hole collapses, smothering you.','sand',[eq('dug',4),isin('scarab','sandy_cave')],[setf('dug',0),setf('dying'),mv('scarab',None),setf('scarab_seen',False)],p=21,**SP)
rule('dig','What do you want to dig in?','@none',free=True); rule('dig','Digging with the pair of hands is slow and tedious.','*')
rule('dig',"There's no reason to be digging here.",'*',p=5,**SP)
for o_ in objs:
    if o_['components']['takeable'] and o_['entity_id']!='shovel':
        tool='TOOLBIT' in T.get(o_['entity_id'].upper().replace('_','-'),{}).get('FLAGS',[])
        rule('dig',f"Digging with the {o_['name']} is slow and tedious." if tool else f"Digging with a {o_['name']} is silly.",'*',p=4,instrument=o_['entity_id'],instrument_any=True)
# The rainbow.
FALLS='You are at the top of Aragain Falls, an enormous waterfall with a drop of about 450 feet. The only path here is on the north end.\n'
reveal('aragain_falls',FALLS+'A solid rainbow spans the falls.',[on('rainbow_flag')],1); reveal('aragain_falls',FALLS+'A beautiful rainbow can be seen over the falls and to the west.')
SOLID='Suddenly, the rainbow appears to become solid and, I venture, walkable (I think the giveaway was the stairs and bannister).'
for v_ in ('wave','raise'):
    for r_ in ('aragain_falls','end_of_rainbow'):
        k_=dict(target='sceptre',location=r_); near_=r_=='end_of_rainbow'
        rule(v_,SOLID+('\nA shimmering pot of gold appears at the end of the rainbow.' if near_ else ''),when=[IN_HAND('sceptre'),off('pot_seen')],ops=[setf('rainbow_flag'),setf('pot_seen'),mv('pot_of_gold','end_of_rainbow')],p=32,**k_)
        rule(v_,SOLID+('\nA shimmering pot of gold appears at the end of the rainbow.' if near_ else ''),when=[IN_HAND('sceptre'),off('rainbow_flag'),isin('pot_of_gold','end_of_rainbow')],ops=[setf('rainbow_flag')],p=31,**k_)
        rule(v_,SOLID,when=[IN_HAND('sceptre'),off('rainbow_flag')],ops=[setf('rainbow_flag')],p=30,**k_)
        rule(v_,'The rainbow seems to have become somewhat run-of-the-mill.',when=[IN_HAND('sceptre'),on('rainbow_flag')],ops=[setf('rainbow_flag',False),setf('faded')],p=33,**k_)
    rule(v_,'The structural integrity of the rainbow is severely compromised, leaving you hanging in midair, supported only by water vapor. Bye.','sceptre',[IN_HAND('sceptre')],[setf('rainbow_flag',False),setf('dying')],p=30,location='on_rainbow')
    rule(v_,"You don't have that!",'sceptre',[notin('sceptre','player')],p=40)
rule('@tick','',when=[on('faded')],ops=[{'type':'TRANSFER','entity':'@all','from_container':'on_rainbow','to_container':'void'}],p=88); rule('@tick','',when=[on('faded')],ops=[setf('faded',False)],p=87)
rule('cross','From here?!?','rainbow',p=22,location='canyon_view'); rule('cross','Can you walk on water vapor?','rainbow',[off('rainbow_flag')],p=21); rule('cross',"You'll have to say which way...",'rainbow',p=20)
for a_,b_ in (('aragain_falls','end_of_rainbow'),('end_of_rainbow','aragain_falls')): rule('cross','','rainbow',[on('rainbow_flag')],[tp('player',b_)],p=22,location=a_)
rule('go',"It's here!",'*',p=-1)
# The canary and the egg.
WOODS=('forest_1','forest_2','forest_3','path','up_a_tree')
for r_ in WOODS:
    rule('wind','The canary chirps, slightly off-key, an aria from a forgotten opera. From out of the greenery flies a lovely songbird. It perches on a limb just over your head and opens its beak to sing. As it does so a beautiful brass bauble drops from its mouth, bounces off the top of your head, and lands glimmering in the grass. As the canary winds down, the songbird flies away.','canary',[off('sung')],[setf('sung'),mv('bauble','path' if r_=='up_a_tree' else r_)],p=21,location=r_)
rule('wind','The canary chirps blithely, if somewhat tinnily, for a short time.','canary',p=20); rule('wind','There is an unpleasant grinding noise from inside the canary.','broken_canary',p=20); rule('wind','You cannot wind up a {name}.','*')
for v_ in ('find','take'): rule(v_,'The songbird is not here but is probably nearby.','songbird',p=30)
rule('listen',"You can't hear the songbird now.",'songbird',p=30); rule('@any',"You can't see any songbird here.",'songbird',p=29)
CHICK=' '+T['BROKEN-CANARY']['FDESC']; shut_=has('egg','reach_inside',False); in_egg=isin('canary','egg')
CLUMSY='The egg is now open, but the clumsiness of your attempt has seriously compromised its esthetic appeal.'; ROUGH='Your rather indelicate handling of the egg has caused it some damage, although you have succeeded in opening it.'
rule('open','I doubt you could do that without damaging it.','egg',[shut_],p=5,instrument='@absent')
def spoil(v_,text,p_,at_=('player','@anchor','nest'),to_=None,**k_):
    for i,a_ in enumerate(at_):
        for full_ in (True,False): rule(v_,text+(CHICK if full_ else ''),'egg',[isin('egg',a_),*([shut_] if v_!='throw' else []),*([in_egg] if full_ else [])],[mv('egg',None),mv('broken_egg',to_ or a_),*([] if full_ else [mv('broken_canary',None)])],p=p_+2*(3-i)+full_,**k_)
for o_ in objs:
    if not o_['components']['takeable']: continue
    k_=dict(instrument=o_['entity_id'],instrument_any=True); f_=T.get(o_['entity_id'].upper().replace('_','-'),{}).get('FLAGS',[])
    if o_['entity_id'] in ARMS or 'TOOLBIT' in f_ or 'WEAPONBIT' in f_: spoil('open',CLUMSY,30,**k_)
    else:
        rule('open',f"The concept of using a {o_['name']} is certainly original.",'egg',[shut_,off('egg_tried')],[setf('egg_tried')],p=31,**k_); rule('open',f"Not to say that using the {o_['name']} isn't original too...",'egg',[shut_],p=30,**k_)
    spoil('break',CLUMSY,30,**k_)
spoil('throw',ROUGH,30,('player',),'@anchor')
rule('@any',"You can't see any {said_target} here!",'@absent',p=-9)
rule('take',"The {name} isn't in the {said_context}.",'*',[notin('@target','@context'),notin('@target','player')],p=45,context='*')
# ---- the end
rule('@tick','An almost inaudible voice whispers in your ear, "Look to your treasures for the final secret."',when=[FL('score','gte',350),off('won_flag')],ops=[setf('won_flag'),forget('west_of_house'),mv('map','trophy_case')],p=60)
rule('@tick','',when=[isin('player','inside_the_barrow')],ops=[setf('won')],p=5)
rule('@room',"You are standing in an open field west of a white house, with a boarded front door. A secret path leads southwest into the forest.",'eye',[on('won_flag')],p=1,location='west_of_house'); reveal('west_of_house',DESC['WEST-OF-HOUSE'])
for v_ in ('open','close'): rule(v_,'The door is too heavy.','barrow_door',p=20)
rule('go','','barrow',ops=[tp('player','inside_the_barrow')],p=20)
w(f'{E}/things/things.yaml',objs)
save('river')

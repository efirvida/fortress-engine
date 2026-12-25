# Words that change nothing, as the original answers them.
YUKS=['A valiant attempt.',"You can't be serious.",'An interesting idea...','What a concept!']
SURF=[o_['entity_id'] for o_ in objs if o_['components'].get('opens') is False and 'reach_inside' in o_['components'] and o_['entity_id'] not in ('self','bottle','troll','raised_basket')]
MORE={}
def word(verb,said,target=None,also=(),p=0,**k):
    MORE.setdefault(verb,[]); MORE[verb]+=[a_ for a_ in also if a_ not in MORE[verb]]
    rule(verb,said,target or '@none',p=p,**k)
def about(verb,said,also=(),**k):
    """Whatever it is done with, and to whatever."""
    word(verb,said,'*',also,**k); rule(verb,said,'*',instrument='*',instrument_any=True); rule(verb,said,'*',context='*')
OWN={'instrument':'*','instrument_any':True}
for v_,t_,also_ in (
 ('answer','Nobody seems to be awaiting your answer.',['reply']),
 ('back','Sorry, my memory is poor. Please give a direction.',[]),
 ('blast',"You can't blast anything by using words.",[]),
 ('bug','Bug? Not in a flawless program like this! (Cough, cough).',[]),
 ('chomp','Preposterous!',['lose','barf']),
 ('follow',"You're nuts!",['pursue','chase','come']),
 ('frobozz','The FROBOZZ Corporation created, owns, and operates this dungeon.',[]),
 ('incant','The incantation echoes back faintly, but nothing else happens.',['chant']),
 ('mumble',"You'll have to speak up if you expect me to hear you!",['sigh']),
 ('repent','It could very well be too late!',[]),
 ('say','Say what?',[]),
 ('stay','You will be lost without me!',[]),
 ('treasure','Nothing happens.',['temple']),
 ('win','Naturally!',['winnage']),
 ('wish','With luck, your wish will come true.',[]),
 ('zork','At your service!',[]),
 ('walk around','Use compass directions for movement.',['go around']),
): word(v_,t_,also=also_)
for v_,t_,also_ in (('verbose','Maximum verbosity.',[]),('brief','Brief descriptions.',[]),('superbrief','Superbrief descriptions.',['super'])): word(v_,t_,ops=[setf('wordy',v_)],free=True,also=also_)
word('version','ZORK I: The Great Underground Empire\nAn adaptation of the interactive fiction whose source code was published under the MIT licence. Not an official product.',free=True)
about('follow',"You're nuts!"); about('walk around','Use compass directions for movement.')
for v_,t_,also_ in (
 ('answer','It is hardly likely that the {name} is interested.',[]),
 ('brush','If you wish, but heaven only knows why.',['clean']),
 ('disenchant','Nothing happens.',[]),('enchant','Nothing happens.',[]),
 ('drink from','How peculiar!',[]),
 ('hatch','Bizarre!',[]),
 ('knock','Why knock on a {name}?',['knock on','knock at','rap','rap on']),
 ('lean on','Getting tired?',[]),
 ('look behind','There is nothing behind the {name}.',[]),
 ('look on','Look on a {name}???',[]),
 ('make',"You can't do that.",[]),
 ('melt',"It's not clear that a {name} can be melted.",['liquify']),
 ('pick',"You can't pick that.",[]),
 ('play',"That's silly!",[]),
 ('pump',"It's really not clear how.",[]),
 ('search','You find nothing unusual.',['search in']),
 ('send for',"That doesn't make sends.",[]),
 ('slide',"You can't push things to that.",[]),
 ('spin',"You can't spin that!",[]),
 ('spray','How singularly useless.',[]),
 ('tell',"You can't talk to the {name}!",['ask','command']),
 ('wear',"You can't wear the {name}.",['put on']),
 ('jump over','That would be a good trick.',['jump across','jump in','jump from','jump off','leap over','leap across','go over','walk over']),
 ('go through','You hit your head against the {name} as you attempt this feat.',['walk through','walk in','walk with','walk on','climb with','enter']),
 ('climb on',"You can't climb onto the {name}.",['take on']),
): about(v_,t_,also_)
for a_ in ACTORS:
    word('tell',f'The {by[a_]["name"]} pauses for a moment, perhaps thinking that you should reread the manual.',a_,p=2)
    word('send for',f'Why would you send for the {by[a_]["name"]}?',a_,p=2)
    word('jump over',f'The {by[a_]["name"]} is too big to jump over.',a_,p=2)
    word('play',f'You become so engrossed in the role of the {by[a_]["name"]} that you kill yourself, just as he might have done!',a_,p=2,ops=[setf('dying')])
    rule('search','You find nothing unusual.',a_,p=1)
pick('jump over',['Very good. Now you can go to the second grade.','Are you enjoying yourself?','Wheeeeeeeeee!!!!!','Do you expect me to applaud?'],'*',when=[isin('@target','@anchor')],p=1)
word('go through','That would involve quite a contortion!','*',when=[isin('@target','player')],p=2)
word('go through',"You can't go that way.",'@absent',p=-3)
# Finding
word('find','You find it.','*',['where is','where','whereis','seek','see','look for','search for'],p=-5,free=False)
rule('find','You have it.','*',[isin('@target','player')],p=301)
rule('find',"It's right here.",'*',[isin('@target','@anchor')],p=300)
for n_,h_ in enumerate([o_['entity_id'] for o_ in objs if 'reach_inside' in o_['components'] and o_['entity_id']!='self']):
    rule('find',(f"The {by[h_]['name']} has it." if h_ in ACTORS else f"It's {'on' if h_ in SURF else 'in'} the {by[h_]['name']}."),'*',[isin('@target',h_)],p=100+n_)
# Cutting
word('cut','Strange concept, cutting the {name}....','*',['slice','pierce'],p=1,**OWN)
rule('cut','The "cutting edge" of a {said_instrument} is hardly adequate.','*',**OWN)
rule('cut','What do you want to cut the {said_target} with?','*',p=-5,free=True)
for w_ in ARMS:
    rule('cut','Strange concept, cutting the {name}....','*',p=3,instrument=w_)
    for f_ in BURNS: rule('cut',f"Your skillful {by[w_]['name']}smanship slices the {{name}} into innumerable slivers which blow away.",f_,ops=[mv(f_,None)],p=6,instrument=w_)
# Swinging
word('swing','Whoosh!','*',['thrust']); rule('swing',"I've known strange people, but fighting a {said_context}?",'*',context='*')
# In, on, under and behind
word('look in',"You can't look inside a {name}.",'*',['look inside','look through','look out','peer through','look with','examine in','examine on'])
rule('climb','You can\'t do that!','*',p=-9); rule('climb in','You have a theory on how to board a {name}, perhaps?','*'); MORE['climb in']=[]; rule('look','','*',ops=[setf('look_again')])
rule('look in','The {name} is closed.','*',[has('@target','reach_inside',False)],p=1)
rule('look in','The {name} contains:\n{inside:@listed|newest}','*',[has('@target','reach_inside',True)],p=2)
rule('look in','The {name} is empty.','*',[has('@target','reach_inside',True),filled],p=3)
for d_ in ('grate','trap_door','kitchen_window','front_door','wooden_door'):
    if 1: rule('knock',"Nobody's home.",d_,p=1)
word('hide','What do you want to hide?'); word('hide','That hiding place is too obvious.','*',context='*')
rule('knock down',"I've known strange people, but fighting a {name}?",'*'); MORE['knock down']=[]
rule('curse','What a loony!','*',p=-1)
rule('go','Use compass directions for movement.','@none',p=-9)
rule('put on top',"There's no good surface on the {said_context}.",'*',context='*'); MORE['put on top']=[]
MORE['exorcise']=['cast out','drive out','drive away','drive','begone']
# What is always there
GRUE='The grue is a sinister, lurking presence in the dark places of the earth. Its favorite diet is adventurers, but its insatiable appetite is tempered by its fear of light. No grue has ever been seen by the light of day, and few have survived its fearsome jaws to tell the tale.'
for v_,x_,t_ in (
 ('examine','grue',GRUE),('listen','grue','It makes no sound but is always lurking in the darkness nearby.'),
 ('find','grue',"There is no grue here, but I'm sure there is at least one lurking in the darkness nearby. I wouldn't let my light go out if I were you!"),
 ('tell','sailor',"You can't talk to the sailor that way."),('examine','sailor','There is no sailor to be seen.'),('hello','sailor','Nothing happens here.'),
 ('tell','me','Talking to yourself is said to be a sign of impending mental collapse.'),('make','me','Only you can do that.'),('eat','me','Auto-cannibalism is not the answer.'),
 ('throw','me',"Why don't you just walk like normal people?"),('take','me','How romantic!'),('examine','me',"That's difficult unless your eyes are prehensile."),
 ('find','me',"You're around here somewhere..."),*(('find',x_,"Within six feet of your head, assuming you haven't left that somewhere.") for x_ in ('hands','lungs')),
 ('disembark','me',"You'll have to do that on your own."),('count','blessings','Well, for one, you are playing Zork...'),
 ('dig','ground','The ground is too hard for digging here.'),
 ('examine','zorkmid','The zorkmid is the unit of currency of the Great Underground Empire.'),('find','zorkmid','The best way to find zorkmids is to go out and look for them.'),
): rule(v_,t_,x_,p=400)
for r_ in ('mirror_room_1','mirror_room_2'): rule('examine','Your image in the mirror looks tired.','me',p=401,location=r_)
for v_ in ('attack','break'):
    rule(v_,'Suicide is not the answer.','me',p=400,**OWN)
    for w_ in ARMS:
        rule(v_,"If you insist.... Poof, you're dead!",'me',ops=[setf('dying')],p=402,instrument=w_)
        rule(v_,f"(with the {by[w_]['name']})\nIf you insist.... Poof, you're dead!",'me',[isin(w_,'player')],[setf('dying')],p=390-ARMS.index(w_))
for x_ in ('teeth','me','hands','lungs','ground','grue','sailor','blessings','zorkmid'):
    if x_!='me': pick('take',YUKS,x_,p=399)
rule('put','Dropped.','*',[isin('@target','player')],[mv('*','@anchor')],p=150,context='ground'); rule('give','You already have that!','*',[isin('@target','player')],p=400,context='me')
# Going up, down and through things
def walk(verb,dir_,room,target='@none',p=0,when=()):
    """Take the first open way of *room* towards *dir_*, as going there does."""
    there=[e_ for e_ in ways if e_['from_anchor']==room and e_['passage_name']==dir_]
    for n_,e_ in enumerate(there):
        rule(verb,e_.get('crossing_text',''),target,[*when,*([on(e_['revealed_by'])] if e_.get('revealed_by') else [])],[tp('player',e_['to_anchor'])] if e_['to_anchor']!=room else [],p=p+len(there)-n_,location=room)
    return bool(there)
rule('climb up',"You can't go that way.",'@none',p=-9); rule('go through',"You can't go that way.",'@none',p=-9); rule('climb up',"You can't go that way.",'*',p=-9); rule('climb down',"You can't go that way.",'@none',p=-9); rule('climb down',"You can't do that!",'*',p=-9)
MORE['climb up']=['go up','walk up','run up']; MORE['climb down']=['go down','walk down','run down']
UPS=('stairs','ladder','tree','rope','chimney','slide','rainbow','climbable_cliff','white_cliff')
for r_ in ROOMS:
    here_=low(r_)
    for t_ in ('@none','*'): walk('climb up','up',here_,t_)
    walk('climb down','down',here_); walk('go through','in',here_)
    if {'STAIRS','LADDER','TREE'}&set(T[r_].get('GLOBAL',[])):  # felt in the dark
        for v_,d_ in (('climb up','up'),('climb down','down')): walk(v_,d_,here_,'@absent',p=40,when=[DARK])
    to_=T[r_]['exits'].get('DOWN',{}).get('to')
    for t_ in ('stairs','ladder','tree','climbable_cliff'):
        n_=t_.upper().replace('_','-')
        if n_ not in T[r_].get('GLOBAL',[]) or 'DOWN' not in T[r_]['exits']: continue
        if to_ in ROOMS and n_ in T[to_].get('GLOBAL',[]): walk('climb down','down',here_,t_)
        else: rule('climb down',f"The {T[n_]['DESC']} do{'' if t_=='stairs' else 'es'}n't lead downward.",t_,location=here_)
rule('climb down','Only Santa Claus climbs down chimneys.','chimney',p=5,location='kitchen')
walk('climb down','down','dome_room','rope',p=5)
for v_ in ('climb up','climb down','climb'): rule(v_,"Don't you believe me? The mountains are impassable!",'mountain_range',p=20)
MORE['go through']+=['climb through','walk in','go in']
for t_,r_,d_ in (*((d_,r_,None) for d_,r_ in ()),('kitchen_window','kitchen','east'),('kitchen_window','east_of_house','west'),('barrow_door','stone_barrow','west'),('gate','entrance_to_hades','in'),('wooden_door','living_room','west'),('studio_door','studio','south'),('white_house','east_of_house','west')):
    if t_ in EXTRA or t_ in by: walk('go through',d_,r_,t_,p=20)
rule('go through',"I can't see how to get in from here.",'white_house',p=10); rule('go through',"You can't fit through the crack.",'crack',p=10); rule('go through','You should say whether you want to go up or down.','stairs',p=10)
# The house and around it
for d_ in ('front_door','wooden_door'):
    rule('open','The door cannot be opened.',d_,p=9); rule('examine','The {name} is closed.',d_,p=8); rule('burn','You cannot burn this door.',d_,p=40,**OWN); rule('break',"You can't seem to damage the door.",d_,p=40,**OWN); rule('look behind',"It won't open.",d_,p=9)
rule('read','The engravings translate to "This space intentionally left blank."','wooden_door',p=9); rule('examine','The engravings translate to "This space intentionally left blank."','wooden_door',p=9)
rule('push','With a great effort, the rug is moved to one side of the room, revealing the dusty cover of a closed trap door.','rug',[off('rug_moved')],[setf('rug_moved'),mv('trap_door','living_room')],p=9); rule('push','Having moved the carpet previously, you find it impossible to move it again.','rug',p=8)
rule('raise','The rug is too heavy to lift, but in trying to take it you have noticed an irregularity beneath it.','rug',[off('rug_moved')],p=9); rule('raise','The rug is too heavy to lift.','rug',p=8)
rule('look under','Underneath the rug is a closed trap door. As you drop the corner of the rug, the trap door is once again concealed from view.','rug',[off('rug_moved')],p=9)
MORE['climb on']+=['sit on','stand on','sit']
rule('climb on','As you sit, you notice an irregularity underneath it. Rather than be uncomfortable, you stand up again.','rug',[off('rug_moved')],p=9); rule('climb on',"I suppose you think it's a magic carpet?",'rug',p=8)
rule('look under','You see a rickety staircase descending into darkness.','trap_door',[on('trap_open')],p=9); rule('look under',"It's closed.",'trap_door',p=8)
rule('look in','You can see a clear area leading towards a forest.','kitchen_window',p=9,location='kitchen'); rule('look in','You can see what appears to be a kitchen.','kitchen_window',p=8)
rule('open',"The windows are boarded and can't be opened.",'boarded_window',p=9); rule('break',"You can't break the windows open.",'boarded_window',p=40,**OWN)
for v_ in ('take','examine'): rule(v_,'The boards are securely fastened.','board',p=9)
for r_ in ('kitchen','living_room','attic'): rule('find','Why not find your brains?','white_house',p=400,location=r_)
rule('find',"It's right here! Are you blind or something?",'white_house',p=399); rule('burn','You must be joking.','white_house',p=40,**OWN)
rule('find','You cannot see the forest for the trees.','forest',p=400)
for v_ in ('find','take'): rule(v_,'The songbird is not here but is probably nearby.','songbird',p=400)
rule('follow',"It can't be followed.",'songbird',p=4)
for v_ in ('take','follow'): rule(v_,'You must specify a direction to go.','pathobj',p=400)
rule('find',"I can't help you there....",'pathobj',p=400); rule('dig','Not a chance.','pathobj',p=400)
rule('brush',"Dental hygiene is highly recommended, but I'm not sure what you want to brush them with.",'teeth',p=9); rule('brush','A nice idea, but with a {said_instrument}?','teeth',p=9,**OWN)
rule('brush','Well, you seem to have been brushing your teeth with some sort of glue. As a result, your mouth gets glued together (with your nose) and you die of respiratory failure.','teeth',[isin('putty','player')],[setf('dying')],p=12,instrument='putty')
for v_ in ('@held','@listed','@held2'): rule(v_,'','self',p=99)
save('words')

# ---- the thief: "prowler" is where he is and what he carries; "thief" is him when he can be seen
WALK=[low(n) for n in reversed([n for n in T if 'LDESC' in T[n] or 'exits' in T[n]]) if T[n].get('kind')=='ROOM' and 'RLANDBIT' in T[n].get('FLAGS',[]) and 'SACREDBIT' not in T[n]['FLAGS']]
SACRED=[low(n) for n in T if 'SACREDBIT' in T[n].get('FLAGS',[]) and T[n]['kind']=='OBJECT']
LOOT=[t_ for t_ in TREASURES if t_ not in SACRED or t_=='bar']; TIED={'bar':[on('loud_flag')]}
JUNK=[t_ for t_ in [o['entity_id'] for o in objs if o['components']['takeable']] if t_ not in TREASURES and t_ not in ('stiletto','broken_egg','broken_canary')]
TH='thief'; PR='prowler'; DEN='treasure_room'; AT='@subject_anchor'
class Seq:
    def __init__(s,n): s.n=n
    def __call__(s,out,when=(),ops=(),**c): s.n-=1; rule('@tick',out,when=when,ops=ops,p=s.n/1000,**c)
ne=lambda f,v:FL(f,'ne',v)
A_=Seq(29800)
lunge=on('lunge')
A_('',[eq('lunge','knife')],[setf('knifed')])
A_('You are still recovering from that last blow, so your attack is ineffective.',[lunge,on('dizzy')],[setf('dizzy',False),setf('lunge',False)])
A_('',[lunge,on('engrossed'),FL('thief_loss','lt',3)],[setf('thief_loss',3)])
A_('',[lunge,on('engrossed')],[setf('engrossed',False)])
A_('',[eq('lunge','knife'),FL('thief_loss','lte',3),off('thief_out')],[add('thief_loss',1)])
A_('The unconscious thief cannot defend himself: He dies.',[lunge,on('thief_out')],[setf('stab',KILL),setf('silent')])
A_('The unarmed thief cannot defend himself: He dies.',[lunge,off('thief_out'),notin('stiletto',TH),*[notin(w_,PR) for w_ in WEAPONS]],[setf('stab',KILL),setf('silent')])
for s_ in (1,2):
    for att,mw in MIGHT: table(att,s_,'stab','die',[lunge,eq('thief_loss',5-s_),*mw],A_.n/1000-.001)
A_.n-=5
for s_ in (3,4,5):
    for c_ in range(-2,3):
        m_=[FL('might','lte',s_-4)] if c_==-2 else [FL('might','gte',s_)] if c_==2 else [eq('might',s_+c_-2)]
        table(10+c_,10,'stab','die',[lunge,eq('thief_loss',5-s_),*m_],A_.n/1000-.001)
A_.n-=5
A_('',[lunge,eq('stab',DIZZY),eq('quarter',1)],[setf('stab',DISARM)])
name_t=lambda t:t.replace('{W}','{flag:weapon}').replace('{X}','thief')
for k in STRIKE: remarks([name_t(t) for t in STRIKE[k]],'stab',k,[lunge,off('silent')],A_.n/1000-.001)
A_.n-=5
A_('',[lunge,eq('stab',LIGHT)],[add('thief_loss',1)]); A_('',[lunge,eq('stab',SERIOUS)],[add('thief_loss',2)])
A_('',[lunge,FL('thief_loss','gte',5)],[setf('stab',KILL)])
A_('',[lunge,eq('stab',DIZZY)],[setf('thief_dizzy')])
for w_ in WEAPONS: A_('',[lunge,eq('stab',DISARM),isin(w_,PR)],[mv(w_,'@anchor'),setf('stab',MISS)])
A_('',[lunge,eq('stab',DISARM),isin('stiletto',TH)],[mv('stiletto','@anchor')])
A_('',[lunge,eq('stab',KO)],[setf('thief_out'),setf('thief_off'),setf('thief_angry',False),setf('rousing',0)])
A_('',[lunge,eq('stab',KO),isin('stiletto',TH)],[mv('stiletto','@anchor')])
A_(FOG.replace('troll','thief'),[lunge,eq('stab',KILL)],[mv(TH,None),setf('thief_off'),setf('thief_out',False),setf('thief_angry',False),setf('thief_dead'),setf('booty',False)])
fell=[lunge,eq('stab',KILL)]
A_('',[*fell,isin('stiletto',TH)],[mv('stiletto','@anchor')])
def pocket(q):
    """What he was given goes into the bag once he is out of sight."""
    for t_ in (*TREASURES,*JUNK): q('',[on('gifted'),{'type':'entity_dead','entity':TH},isin(t_,TH)],[mv(t_,PR)])
    q('',[on('gifted'),{'type':'entity_dead','entity':TH}],[setf('gifted',False)])
def yield_up(q,when,to,flag=None,**c):
    """All his treasures go to *to*; the egg, by then, has been opened."""
    extra=[setf(flag)] if flag else []
    q('',[*when,isin('egg',PR),has('egg','reach_inside',False)],[mv('egg',to),chg('egg','reach_inside',False,True),*extra],**c)
    for t_ in TREASURES: q('',[*when,isin(t_,PR)],[mv(t_,to),*extra],**c)
pocket(A_)
yield_up(A_,fell,'@anchor','booty')
A_('',[*fell,isin('player',DEN),isin('sword',PR),FL('glow','gte',1)],[mv('sword','@anchor')])
A_('',[*fell,isin('player',DEN)],[{'type':'TRANSFER','entity':'@all','from_container':'stash','to_container':'@anchor'}])
A_('As the thief dies, the power of his magic decreases, and his treasures reappear:\n{contents:@booty|newest}\nThe chalice is now safe to take.',[*fell,isin('player',DEN)])
A_('His booty remains.',[*fell,notin('player',DEN),on('booty')])
A_('',[lunge],[setf('stab',0),setf('silent',False),setf('lunge',False)])
rule('@booty','  A {name}','*'); rule('@booty','','*',[has('@target','hidden',True)],p=9); rule('@booty','','chalice',p=8)
rule('@booty','  A {name}, with {inside:@a}','*',[has('@target','reach_inside',True)],p=1)
rule('@booty','  A {name}','*',[filled],p=2)
# What he does on his own.  Each turn he acts where he is, moves on and acts again.
A_('',[off('thief_off'),off('dying')],[setf('prowling')])
A_('',[on('prowling'),has('@anchor','maze',True)],[setf('in_maze')])
Pw=dict(subject=PR); go=on('prowling')
ROB_YOU={'room':'The thief just left, still carrying his large bag. You may not have noticed that he appropriated the valuables in the room.','you':'The thief just left, still carrying his large bag. You may not have noticed that he robbed you blind first.'}
SEEDY='A seedy-looking individual with a large bag just wandered through the room. On the way through, he quietly abstracted some valuables from {}, mumbling something about "Doing unto others before..."'
for lap in (1,2):
    q=A_
    q('',[go],[setf('mode','loot')],**Pw)
    q('',[go,isin('player','@anchor'),has('@anchor','dim',True),notin('troll','@anchor')],[setf('mode','meet')],**Pw)
    q('',[go,eq('mode','meet'),on('dead')],[setf('mode','idle')],**Pw)
    q('',[go,isin(PR,DEN),notin('player',DEN)],[setf('mode','den')],**Pw)
    den=[go,eq('mode','den')]; meet=[go,eq('mode','meet'),notin(PR,DEN)]; loot=[go,eq('mode','loot')]
    q('',[*den,isin(TH,DEN)],[mv(TH,None)],**Pw)
    q('',den,[{'type':'TRANSFER','entity':'@all','from_container':'stash','to_container':DEN}],**Pw)
    pocket(q); yield_up(q,den,DEN,**Pw)
    q('',[*meet,isin(TH,'@anchor')],[roll('luck',100)],**Pw)
    q('',[*meet,isin(TH,'@anchor'),FL('luck','lte',29)],[mv(TH,None),setf('leaving'),setf('rob',2)],**Pw)
    q('',[*meet,off('thief_here'),notin(TH,'@anchor')],[roll('luck',100),roll('whim',100)],**Pw)
    q('Someone carrying a large bag is casually leaning against one of the walls here. He does not speak, but it is clear from his aspect that the bag will be taken only over his dead body.',[*meet,off('thief_here'),notin(TH,'@anchor'),FL('luck','lte',29)],[mv(TH,AT),setf('thief_here'),setf('prowling',False)],**Pw)
    q('',[*meet,off('thief_here'),notin(TH,'@anchor'),FL('whim','gte',70)],[setf('passing'),setf('thief_here'),setf('rob',2)],**Pw)
    q('',[*loot,isin(TH,'@anchor')],[mv(TH,None)],**Pw)
    q('',[*loot,has('@anchor','visited',True)],[setf('rob',1)],**Pw)
    for t_ in (*LOOT,'sword'):
        c_=[isin(t_,'@anchor'),*TIED.get(t_,()),*([FL('glow','gte',1)] if t_=='sword' else [])]
        q('',[go,eq('rob',1),*c_],[roll('luck',100)],**Pw)
        q('',[go,FL('rob','gte',1),*c_,{'or':[eq('rob',2),FL('luck','lte',74)]}],[mv(t_,PR),setf('robbed','room')],**Pw)
    for t_ in (*LOOT,'sword'):
        c_=[isin(t_,'player'),*TIED.get(t_,()),*([FL('glow','gte',1)] if t_=='sword' else [])]
        q('',[go,eq('rob',2),ne('robbed','room'),*c_],[mv(t_,PR),setf('robbed','you')],**Pw)
    for r_,t in (('room','the room'),('you','your possession')):
        q(SEEDY.format(t),[on('passing'),eq('robbed',r_)],[setf('passing',False)],**Pw)
        q(ROB_YOU[r_],[on('leaving'),eq('robbed',r_)],[setf('leaving',False)],**Pw)
    q('A "lean and hungry" gentleman just wandered through, carrying a large bag. Finding nothing of value, he left disgruntled.',[on('passing')],[setf('passing',False),setf('prowling',False)],**Pw)
    q('The thief, finding nothing of value, left disgusted.',[on('leaving')],[setf('leaving',False)],**Pw)
    # Trifles: one at most, and in the maze he talks to himself.
    maze=[go,eq('rob',1),on('in_maze'),has('@anchor','maze',True)]
    for t_ in (*TREASURES,*JUNK,'stiletto'):
        q('',[*maze,isin(t_,'@anchor')],[roll('luck',100),roll('whim',100)],**Pw)
        q('',[*maze,isin(t_,'@anchor'),FL('luck','lte',39)],[setf('fancied',by[t_]['name']),setf('rob',3)],**Pw)
        q('',[go,eq('rob',3),isin(t_,'@anchor'),FL('whim','lte',59),eq('fancied',by[t_]['name'])],[mv(t_,PR)],**Pw)
    q('You hear, off in the distance, someone saying "My, I wonder what this fine {flag:fancied} is doing here."',[on('fancied')])
    q('',[on('fancied')],[setf('fancied',False)])
    pinch=[go,eq('rob',1),{'or':[off('in_maze'),has('@anchor','dull',True)]}]
    for t_ in JUNK:
        if t_ in SACRED: continue
        c_=[isin(t_,'@anchor'),*([eq('glow',0)] if t_=='sword' else [])]
        q('',[*pinch,*c_],[roll('luck',100)],**Pw)
        q(f"You suddenly notice that the {by[t_]['name']} vanished.",[*pinch,*c_,FL('luck','lte',9)],[mv(t_,PR),setf('rob',0)],**Pw)
    for t_ in (*TREASURES,*JUNK):
        if by[t_]['components']['fresh']: q('',[isin(t_,PR),has(t_,'fresh',True)],[chg(t_,'fresh',True,False)])
    q('',[],[setf('rob',0),setf('robbed',False)])
    pocket(q)
    if lap==1:
        q('',[go,{'type':'entity_dead','entity':TH}],[setf('move'),setf('thief_here',False),setf('thief_angry',False)])
        for i_,r_ in enumerate(WALK):
            q('',[on('move'),isin(PR,r_)],[mv(PR,WALK[(i_+1)%len(WALK)]),setf('move',False)])
        q('',[go,isin(TH,'@anchor')],[setf('settled')],**Pw)
        q('',[on('settled')],[setf('prowling',False)])
strew=[{'or':[go,on('settled')]},notin(PR,DEN)]
for t_ in JUNK:
    A_('',[*strew,{'or':[isin(t_,PR),isin(t_,TH)]}],[roll('luck',100)],**Pw)
    A_('',[*strew,{'or':[isin(t_,PR),isin(t_,TH)]},FL('luck','lte',29)],[mv(t_,AT),setf('strewn')],**Pw)
A_('The robber, rummaging through his bag, dropped a few items he found valueless.',[on('strewn'),isin('player','@anchor')],[setf('strewn',False)],**Pw)
A_('',[],[setf('strewn',False),setf('prowling',False),setf('settled',False),setf('in_maze',False)])
assert A_.n>13000,A_.n
# Into his den.
rule('@tick',"You hear a scream of anguish as you violate the robber's hideaway. Using passages unknown to you, he rushes to its defense.",when=[came,isin('player',DEN),off('thief_off'),off('dead'),notin(PR,DEN)],ops=[mv(PR,DEN)],p=69.9)
rule('@tick','The thief gestures mysteriously, and the treasures in the room suddenly vanish.\n',when=[came,isin('player',DEN),off('thief_off'),off('dead')],ops=[{'type':'TRANSFER','entity':'@all','from_container':DEN,'to_container':'stash'},mv(PR,DEN),setf('thief_angry')],p=69.8)
rule('@tick','',when=[isin('chalice','stash')],ops=[mv('chalice',DEN)],p=69.7)
rule('@tick','',when=[came,isin('player',DEN),off('thief_off'),off('dead')],ops=[mv(TH,DEN)],p=69.6)
rule('@tick','',when=[came,{'type':'entity_has_component','entity':'@anchor','component':'visited','value':False}],ops=[chg('@anchor','visited',False,True)],p=51.5)
# His side of the fight.
B_=Seq(9900); by_you=[isin(TH,'@anchor'),off('dying'),off('dead')]
B_('',by_you,[*dice,roll('chance',100),setf('parried',False)])
B_('',[*by_you,on('engrossed')],[setf('engrossed',False),setf('parried')])
RISE='The robber revives, briefly feigning continued unconsciousness, and, when he sees his moment, scrambles away from you.'
for k in (1,2,3,4): B_(RISE,[*by_you,on('thief_out'),eq('rousing',k),FL('chance','lt',25*k)],[setf('rousing',9)])
B_('',[*by_you,on('thief_out'),FL('rousing','lte',4)],[add('rousing',1)])
up_again=[setf('thief_woke'),setf('thief_out',False),setf('thief_off',False),setf('rousing',0)]
B_('',[*by_you,on('thief_out'),eq('rousing',9)],[*up_again,setf('thief_angry'),setf('parried'),setf('snatch'),setf('thief_woke')])
B_('',[*by_you,off('thief_out'),off('parried'),off('thief_angry'),on('thief_here'),FL('chance','lte',19)],[setf('thief_angry')])
fierce=[*by_you,on('thief_angry'),off('parried')]
B_('The robber, somewhat surprised at this turn of events, nimbly retrieves his stiletto.',[*fierce,isin('stiletto','@anchor')],[mv('stiletto',TH),setf('parried')])
B_('',[on('snatch'),isin('stiletto','@anchor')],[mv('stiletto',TH)]); B_('',[on('snatch')],[setf('snatch',False)])
B_('',fierce,[setf('dizzy',False),setf('weapon','')])
B_('The thief slowly regains his feet.',[*fierce,on('thief_dizzy')],[setf('thief_dizzy',False),setf('parried')])
for w_ in ('stiletto','axe','rusty_knife','knife','sword'): B_('',[*fierce,isin(w_,'player')],[setf('weapon',WNAME[w_])])
for w_ in WEAPONS: B_('',[*fierce,isin(w_,'player'),eq('grip',WNAME[w_])],[setf('weapon',WNAME[w_])])
for kn in (0,1):
    for s_ in range(1,6):
        a_=max(1,s_-kn); g_=[*fierce,(on if kn else off)('knifed'),eq('thief_loss',5-s_)]
        for d_ in (1,2): table(a_,d_,'wound','die',[*g_,*MIGHT[d_-1][1]],B_.n/1000-.001)
        for c_ in range(-2,3):
            m_=[FL('might','gte',max(1,a_))] if c_==-2 else [FL('might','gte',1),FL('might','lte',a_-4)] if c_==2 else [FL('might','gte',1),eq('might',a_-c_-2)]
            table(10+c_,10,'wound','die',[*g_,*m_],B_.n/1000-.001)
B_.n-=5
B_('',[*fierce,eq('wound',DIZZY),eq('quarter',1),ne('weapon','')],[setf('wound',DISARM)])
THIEF={MISS:['The thief stabs nonchalantly with his stiletto and misses.','You dodge as the thief comes in low.','You parry a lightning thrust, and the thief salutes you with a grim nod.','The thief tries to sneak past your guard, but you twist away.'],
 KO:['Shifting in the midst of a thrust, the thief knocks you unconscious with the haft of his stiletto.','The thief knocks you out.'],
 KILL:['Finishing you off, the thief inserts his blade into your heart.','The thief comes in from the side, feints, and inserts the blade into your ribs.','The thief bows formally, raises his stiletto, and with a wry grin, ends the battle and your life.'],
 LIGHT:['A quick thrust pinks your left arm, and blood starts to trickle down.','The thief draws blood, raking his stiletto across your arm.','The stiletto flashes faster than you can follow, and blood wells from your leg.','The thief slowly approaches, strikes like a snake, and leaves you wounded.'],
 SERIOUS:['The thief strikes like a snake! The resulting wound is serious.','The thief stabs a deep cut in your upper arm.','The stiletto touches your forehead, and the blood obscures your vision.','The thief strikes at your wrist, and suddenly your grip is slippery with blood.'],
 DIZZY:['The butt of his stiletto cracks you on the skull, and you stagger back.','The thief rams the haft of his blade into your stomach, leaving you out of breath.','The thief attacks, and you fall back desperately.'],
 DISARM:['A long, theatrical slash. You catch it on your {W}, but the thief twists his knife, and the {W} goes flying.','The thief neatly flips your {W} out of your hands, and it drops to the floor.','You parry a low thrust, and your {W} slips out of your hand.']}
for k in THIEF: remarks([name_t(t) for t in THIEF[k]],'wound',k,fierce,B_.n/1000-.001)
rule('@tick','',when=[on('knifed')],ops=[setf('knifed',False)],p=-12)
# Out of your sight he calms down and gets up.
apart=[notin(TH,'@anchor'),off('thief_dead')]
rule('@tick','',when=[isin('stiletto','@anchor'),on('thief_out'),notin('player','@anchor')],ops=[mv('stiletto',TH)],p=-12,subject=TH)
rule('@tick','',when=[*apart,on('thief_out')],ops=up_again,p=-13)
rule('@tick','',when=[*apart,{'or':[on('thief_angry'),on('thief_dizzy'),on('engrossed')]}],ops=[setf('thief_angry',False),setf('thief_dizzy',False),setf('engrossed',False)],p=-13)
# What can be said and done to him.
for v in ('@scene',):
    rule(v,'There is a suspicious-looking individual lying unconscious on the ground.',TH,[on('thief_out')],p=12); rule(v,'There is a suspicious-looking individual, holding a bag, leaning against one wall. He is armed with a vicious-looking stiletto.',TH,[on('thief_woke')],p=11); rule(v,T['THIEF']['LDESC'],TH,p=10)
    HOLDS='\nThe thief is holding:\n{inside:@listed|newest}'
    rule(v,'There is a suspicious-looking individual, holding a bag, leaning against one wall. He is armed with a vicious-looking stiletto.'+HOLDS,TH,[on('gifted'),on('thief_woke')],p=14); rule(v,T['THIEF']['LDESC']+HOLDS,TH,[on('gifted')],p=13)
for t_ in ('stiletto','large_bag'): rule('@listed','',t_,[isin(t_,TH)],p=10)
rule('examine',"The thief is a slippery character with beady eyes that flit back and forth. He carries, along with an unmistakable arrogance, a large bag over his shoulder and a vicious stiletto, whose blade is aimed menacingly in your direction. I'd watch out if I were you.",TH,p=10)
rule('take','Once you got him, what would you do with him?',TH,p=10)
rule('listen','The thief says nothing, as you have not been formally introduced.',TH); rule('talk','The thief is a strong, silent type.\nThe thief pauses for a moment, perhaps thinking that you should reread the manual.',TH,p=2)
rule('hello','The thief, being temporarily incapacitated, is unable to acknowledge your greeting with his usual graciousness.',TH,[on('thief_out')],p=2)
rule('take','The thief swings it out of your reach.','stiletto',[isin('stiletto',TH)],p=13); rule('take',"The stiletto seems white-hot. You can't hold on to it.",'stiletto',[isin(TH,'@anchor'),isin('stiletto','@anchor')],p=13)
BAG='large_bag'
rule('take','Sadly for you, the robber collapsed on top of the bag. Trying to take it would wake him.',BAG,[on('thief_out')],p=12); rule('take','The bag will be taken over his dead body.',BAG,p=11)
rule('put','It would be a good trick.','*',p=14,context=BAG)
for v in ('open','close'): rule(v,'Getting close enough would be a good trick.',BAG,p=12); rule(v,"You can't do that.",'chalice',p=12)
rule('examine',"The bag is underneath the thief, so one can't say what, if anything, is inside.",BAG,p=12); rule('examine','It looks pretty much like a chalice.','chalice',p=12)
rule('put',"You can't. It's not a very good chalice, is it?",'*',p=14,context='chalice')
rule('take',"You'd be stabbed in the back first.",'chalice',[isin(TH,'@anchor'),on('thief_angry'),off('thief_out'),isin('chalice','@anchor')],p=14)
WOKE='Your proposed victim suddenly recovers consciousness.\n'
for v in ('give','throw'):
    for out in (0,1):
        o_=[on('thief_out'),] if out else []; op_=[*up_again,setf('snatch')] if out else []
        rule(v,WOKE*out+'The thief places the {name} in his bag and thanks you politely.','*',[mine,*o_],[mv('*',TH),setf('gifted'),*op_],p=6+out,context=TH)
        for t_ in TREASURES: rule(v,WOKE*out+'The thief is taken aback by your unexpected generosity, but accepts the {name} and stops to admire its beauty.',t_,[isin(t_,'player'),*o_],[mv(t_,TH),setf('gifted'),*op_,setf('engrossed')],p=8+out,context=TH)
    rule(v,WOKE*0+'The thief places the {name} in his bag and thanks you politely.','stiletto',[isin('stiletto','player')],[mv('stiletto',TH)],p=9,context=TH)
rule('throw','',"knife",[isin('knife','player'),off('thief_angry')],[mv('knife','@anchor'),setf('hurled'),roll('luck',100)],p=12,context=TH)
hurl=[on('hurled'),FL('luck','lte',9)]; SCARE="You evidently frightened the robber, though you didn't hit him. He flees"
rule('@tick',SCARE+', but the contents of his bag fall on the floor.',when=hurl,ops=[{'type':'TRANSFER','entity':'@all','from_container':PR,'to_container':'@anchor'},mv(TH,None),setf('hurled',False)],p=29.99)
rule('@tick',SCARE+'.',when=hurl,ops=[mv(TH,None),setf('hurled',False)],p=29.98)
rule('@tick','You missed. The thief makes no attempt to take the knife, though it would be a fine addition to the collection in his bag. He does seem angered by your attempt.',when=[on('hurled')],ops=[setf('hurled',False),setf('thief_angry')],p=29.97)
for w_ in ARMS:
    blow=[*dice,setf('lunge',w_),setf('weapon',WNAME[w_]),setf('thief_angry')]
    rule('attack','',TH,(),blow,p=5,instrument=w_,instrument_any=True)
    rule('attack',f'(with the {WNAME[w_]})',TH,[isin(w_,'player')],blow,p={'sword':4,'knife':3,'axe':2,'rusty_knife':1,'stiletto':0,'sceptre':-3}[w_])
for o_ in objs:
    if o_['components']['takeable'] and o_['entity_id'] not in ARMS:
        rule('attack',f"Trying to attack the {{name}} with a {o_['name']} is suicidal.",TH,p=6,instrument=o_['entity_id'],instrument_any=True)
rule('open','The egg is already open.','egg',[has('egg','reach_inside',True)],p=6)
rule('wake','The thief is rudely awakened.\n'+RISE,TH,[on('thief_out')],[*up_again,setf('thief_angry'),setf('snatch')],p=3)
save('thief')

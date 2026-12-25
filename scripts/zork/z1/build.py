"""Write worlds/zork, episode 1: data from ZIL, rules by hand.

    python scripts/zork/z1/build.py [folder]

The places, things and texts come from the published source; the rules, which
the source keeps in routines, are written here and in the other files of this
folder, read in order: thief, dam, mine, river, words.  The names are short
because there are thousands of rules: ``rule`` writes one, ``pick`` one that
changes at random, ``save`` ends a file.
"""
import sys, shutil, yaml
from pathlib import Path
S=Path(__file__).parent; R=S.parents[2]; ZIL=S.parent/'zil'/'z1'
sys.path.insert(0,str(R/'scripts')); import import_zil as z
T=z.things((ZIL/'1dungeon.zil').read_text(encoding='latin-1'))
W=Path(sys.argv[1]) if len(sys.argv)>1 else R/'worlds'/'zork'
if W.exists(): shutil.rmtree(W)
W.mkdir(parents=True); shutil.copy(R/'tests/zork/original/LICENSE',W/'LICENSE')
E='episode-01'
class L(str): pass
yaml.SafeDumper.add_representer(L,lambda d,v:d.represent_scalar('tag:yaml.org,2002:str',v,style='|'))
def w(p,data):
    def lit(v):
        if isinstance(v,str): return L(v) if '\n' in v else str(v)
        if isinstance(v,dict): return {k:lit(x) for k,x in v.items()}
        return [lit(x) for x in v] if isinstance(v,list) else v
    f=W/p; f.parent.mkdir(parents=True,exist_ok=True); f.write_text(yaml.safe_dump(lit(data),sort_keys=False,allow_unicode=True,width=100))
low=lambda n:n.lower().replace('-','_')
ROOMS=('WEST-OF-HOUSE NORTH-OF-HOUSE SOUTH-OF-HOUSE EAST-OF-HOUSE FOREST-1 FOREST-2 FOREST-3 MOUNTAINS PATH UP-A-TREE GRATING-CLEARING CLEARING CANYON-VIEW CLIFF-MIDDLE CANYON-BOTTOM KITCHEN ATTIC LIVING-ROOM CELLAR TROLL-ROOM EAST-OF-CHASM EW-PASSAGE '+' '.join(f'MAZE-{i}' for i in range(1,16))+' DEAD-END-1 DEAD-END-2 DEAD-END-3 DEAD-END-4 GRATING-ROOM CYCLOPS-ROOM STRANGE-PASSAGE TREASURE-ROOM LAND-OF-LIVING-DEAD GALLERY STUDIO ROUND-ROOM DEEP-CANYON DAMP-CAVE LOUD-ROOM NS-PASSAGE CHASM-ROOM DOME-ROOM TORCH-ROOM NORTH-TEMPLE SOUTH-TEMPLE EGYPT-ROOM MIRROR-ROOM-1 MIRROR-ROOM-2 SMALL-CAVE TINY-CAVE COLD-PASSAGE NARROW-PASSAGE WINDING-PASSAGE TWISTING-PASSAGE ATLANTIS-ROOM ENTRANCE-TO-HADES ENGRAVINGS-CAVE RESERVOIR-SOUTH RESERVOIR RESERVOIR-NORTH STREAM-VIEW IN-STREAM DAM-ROOM DAM-LOBBY MAINTENANCE-ROOM DAM-BASE MINE-ENTRANCE SQUEEKY-ROOM BAT-ROOM SHAFT-ROOM SMELLY-ROOM GAS-ROOM LADDER-TOP LADDER-BOTTOM DEAD-END-5 TIMBER-ROOM LOWER-SHAFT MACHINE-ROOM MINE-1 MINE-2 MINE-3 MINE-4 SLIDE-ROOM STONE-BARROW RIVER-1 RIVER-2 RIVER-3 WHITE-CLIFFS-NORTH WHITE-CLIFFS-SOUTH RIVER-4 RIVER-5 SHORE SANDY-BEACH SANDY-CAVE ARAGAIN-FALLS ON-RAINBOW END-OF-RAINBOW').split()
T={**z.things((ZIL/'gglobals.zil').read_text(encoding='latin-1')),**T}
DESC={'BAT-ROOM':'You are in a small room which has doors only to the east and south.','MACHINE-ROOM':'',
 'WEST-OF-HOUSE':'You are standing in an open field west of a white house, with a boarded front door.',
 'UP-A-TREE':'You are about 10 feet above the ground nestled among some large branches. The nearest branch above you is above your reach.',
 'GRATING-CLEARING':'',
 'CELLAR':'You are in a dark and damp cellar with a narrow passageway leading north, and a crawlway to the south. On the west is the bottom of a steep metal ramp which is unclimbable.',
 'EAST-OF-HOUSE':'','KITCHEN':'','LIVING-ROOM':'','GRATING-ROOM':'','CYCLOPS-ROOM':'',**dict.fromkeys('LOUD-ROOM DEEP-CANYON MIRROR-ROOM-1 MIRROR-ROOM-2 ENTRANCE-TO-HADES DOME-ROOM TORCH-ROOM DAM-ROOM RESERVOIR-SOUTH RESERVOIR RESERVOIR-NORTH ARAGAIN-FALLS'.split(),'')}
BARROW='As you enter the barrow, the door closes inexorably behind you. Around you it is dark, but ahead is an enormous cavern, brightly lit. Through its center runs a wide stream. Spanning the stream is a small wooden footbridge, and beyond a path leads into a dark tunnel. Above the bridge, floating in the air, is a large sign. It reads:  All ye who stand before this bridge have completed a great and perilous adventure which has tested your wit and courage. You have mastered the first part of the ZORK trilogy. Those who pass over this bridge must be prepared to undertake an even greater adventure that will severely test your skill and bravery!'
THE_END='The ZORK trilogy continues with "ZORK II: The Wizard of Frobozz" and is completed in "ZORK III: The Dungeon Master."'
CREDITS="""ZORK I, II and III

Original games by Marc Blank and Dave Lebling, published by Infocom
(1980-1982), after the mainframe Zork they wrote at MIT with Tim Anderson
and Bruce Daniels.
Source code copyright (c) 2025 Microsoft, published under the MIT licence.

This is an unofficial port. The story, the texts and the puzzles are those
of the original games, and all rights remain with their owners. The Zork
name and trademarks are not covered by that licence.

HOW IT DIFFERS FROM THE ORIGINALS

- The three games are one adventure: each begins when the one before is won.
- Saving uses three slots. UNDO and SAVES are new; RESTART and SCRIPT are
  missing, and so is one offensive verb.
- When you die, your things always fall in the same places. The thief stays
  out of the empty reservoir.
- A few phrases need their full form, such as GIVE THE SWORD TO THE TROLL.
- Zork II: looking into a sphere shows what the published source says. The
  game that was sold always showed darkness, because of a mistake.
- Zork III: a garbled line about the jewels is told whole.
- Panels, maps or pictures around the text are not from the originals."""
w('world.yaml',{'world_id':'zork','name':'Zork','language':'en','defeat_flag':'lost_game','description':'An adaptation of Zork I, II and III, whose source code Microsoft published under the MIT licence. Not an official product.','narrator':{'plugin':'template','options':{'templates':{'entity_entered':'','episode_completed':'{victory_text}','game_completed':'','game_over':'','episode_started':'{episode_name}\n\n{description}'}}},'protagonists':['adventurer'],'prompt':'\n>','credits':CREDITS})
w('shared/adventurer.yaml',{'entity_id':'adventurer','type':'person','name':'cretin','components':{'max_weight':95},'spatial_anchor':None})
w(f'{E}/scenery/eye.yaml',{'entity_id':'eye','type':'marker','name':'(eye)','components':{'portable':False,'hidden':True},'spatial_anchor':'west_of_house'})
w('episodes/episode-01.yaml',{'id':E,'name':'ZORK I: The Great Underground Empire','order':1,'description':'West of House\n'+DESC['WEST-OF-HOUSE']+'\nThere is a small mailbox here.','start_anchor':'west_of_house','goal':{'conditions':[{'type':'flag_is_set','flag':'won'}],'output':THE_END},'carry_over':{}})
SCENERY='WHITE-HOUSE BOARD FOREST TREE BOARDED-WINDOW KITCHEN-WINDOW CLIMBABLE-CLIFF BODIES GLOBAL-WATER CRACK CHIMNEY STAIRS LADDER SLIDE GRANITE-WALL RIVER RAINBOW WHITE-CLIFF SONGBIRD'.split()
PSEUDO={'LAKE':'lake','STREAM':'stream','CHASM':'chasm','GATE':'gate','GATES':'gate','PAINT':'paint','CHAIN':'chain','GAS':'gas','ODOR':'gas'}
rooms=[]; ways=[]
for r in ROOMS:
    t=T[r]
    rooms.append({'entity_id':low(r),'type':'room','name':t['DESC'],'components':{'description':'' if r=='WEST-OF-HOUSE' else DESC.get(r,t.get('LDESC')),**{f'has_{low(g)}':True for g in t.get('GLOBAL',[]) if g in SCENERY},**{'has_'+PSEUDO[g]:True for g in t.get('PSEUDO',[]) if g in PSEUDO},**({'has_granite_wall':True} if r in ('NORTH-TEMPLE','TREASURE-ROOM','SLIDE-ROOM') else {}),'seen':r=='WEST-OF-HOUSE' or 'MAZEBIT' in t['FLAGS'],**({'maze':True} if 'MAZEBIT' in t['FLAGS'] else {}),**({} if 'ONBIT' in t['FLAGS'] else {'dark':True})},'spatial_anchor':None})
    for d,x in t['exits'].items():
        e={'macro_edge_id':f'{low(r)}_{d.lower()}','from_anchor':low(r),'to_anchor':low(x.get('to',r)),'direction':'unidirectional','passage_name':d.lower()}
        if 'by' in x or ('to' in x and x['to'] not in ROOMS and 'else' not in x): continue
        if x.get('to') not in ROOMS: e['to_anchor']=low(r); e['requires_flag']='never'
        elif 'if' in x: e['requires_flag']=low(x['if'])
        elif 'open' in x: e['requires_flag']={'KITCHEN-WINDOW':'window_open','TRAP-DOOR':'trap_open','GRATE':'grate_open'}[x['open']]
        if 'else' in x: e['refusal']=x['else']
        elif 'open' in x: e['refusal']=f"The {T[x['open']]['DESC']} is closed."
        elif 'if' in x: e['refusal']="You can't go that way."
        ways.append(e)
ways.append({'macro_edge_id':'living_room_down','from_anchor':'living_room','to_anchor':'cellar','direction':'unidirectional','passage_name':'down','requires_flag':'trap_open','refusal':'The trap door is closed.','revealed_by':'rug_moved'})
for a,b in (('maze_2','maze_4'),('maze_7','dead_end_1'),('maze_9','maze_11'),('maze_12','maze_5')):
    ways.append({'macro_edge_id':a+'_down','from_anchor':a,'to_anchor':b,'direction':'unidirectional','passage_name':'down','crossing_text':"You won't be able to get back up to the tunnel you are going through when it gets to the next room."})
ways.append({'macro_edge_id':'grating_clearing_down','from_anchor':'grating_clearing','to_anchor':'grating_room','direction':'unidirectional','passage_name':'down','requires_flag':'grate_open','revealed_by':'grate_revealed','refusal':'The grating is closed!'})
# Being turned back takes a turn: the way leads to where one already is.
for e in [e for e in ways if e.get('refusal')]:
    back={'crossing_text':e.pop('refusal')}; flag=e.pop('requires_flag')
    if flag=='never': e.update(back,to_anchor=e['from_anchor']); continue
    ways.insert(ways.index(e)+1,{**e,**back,'macro_edge_id':e['macro_edge_id']+'_shut','to_anchor':e['from_anchor']})
    e['revealed_by']=flag
for r in rooms: r['components'].update(visited=r['entity_id']=='west_of_house',dim='ONBIT' not in T[r['entity_id'].upper().replace('_','-')]['FLAGS'],dull=not r['components'].get('maze',False))
for n in T:  # still without exits: the thief already walks them
    if T[n]['kind']=='ROOM' and n not in ROOMS and 'RLANDBIT' in T[n]['FLAGS'] and 'SACREDBIT' not in T[n]['FLAGS']:
        rooms.append({'entity_id':low(n),'type':'room','name':T[n]['DESC'],'components':{'description':T[n].get('LDESC',''),'seen':False,'visited':False,'dim':True,'dull':True},'spatial_anchor':None})
for side in ('north','east'):  # once flooded, nobody goes in
    e=next(e for e in ways if e['macro_edge_id']==f'dam_lobby_{side}')
    ways.insert(ways.index(e),{**e,'macro_edge_id':e['macro_edge_id']+'_flooded','to_anchor':'dam_lobby','revealed_by':'flooded','crossing_text':'The room is full of water and cannot be entered.'})
up=dict(from_anchor='studio',direction='unidirectional',passage_name='up')
ways+=[{'macro_edge_id':'studio_up',**up,'to_anchor':'kitchen','revealed_by':'slim'},
 {'macro_edge_id':'studio_up_laden',**up,'to_anchor':'studio','revealed_by':'laden','crossing_text':"You can't get up there with what you're carrying."},
 {'macro_edge_id':'studio_up_empty',**up,'to_anchor':'studio','crossing_text':'Going up empty-handed is a bad idea.'}]
rooms.append({'entity_id':'inside_the_barrow','type':'room','name':'Inside the Barrow','components':{'description':BARROW,'seen':False,'visited':False,'dim':False,'dull':True},'spatial_anchor':None})
ways+=[{'macro_edge_id':f'stone_barrow_{d}','from_anchor':'stone_barrow','to_anchor':'inside_the_barrow','direction':'unidirectional','passage_name':d} for d in ('west','in')]
# In the boat one only goes ashore; where there is water, only the boat goes.
READ_IT="Read the label for the boat's instructions."; NOT_BY_BOAT="You can't go there in a magic boat."; NO_BOAT="You can't go there without a vehicle."
WATER=['river_1','river_2','river_3','river_4','river_5','reservoir','in_stream']; ASHORE='The magic boat comes to a rest on the shore.\n'
fixed=[]
def stay(r,d,text,flag=None): fixed.append({'macro_edge_id':f'{r}_{d}_boat'+(f'_{flag}' if flag else ''),'from_anchor':r,'to_anchor':r,'direction':'unidirectional','passage_name':d,**({'revealed_by':flag} if flag else {}),'crossing_text':text})
def sail(r,d,to,text='',flag=None): fixed.append({'macro_edge_id':f'{r}_{d}_sail'+(f'_{flag}' if flag else ''),'from_anchor':r,'to_anchor':to,'direction':'unidirectional','passage_name':d,**({'revealed_by':flag} if flag else {}),'crossing_text':text})
WAYS=['north','south','east','west','ne','nw','se','sw','up','down','in','out']
for r in WATER[:5]:
    for d in WAYS:
        if d not in ('east','west'): stay(r,d,READ_IT)
    for e in [e for e in ways if e['from_anchor']==r]:
        if e['passage_name'] in ('up','down'): ways.remove(e)
        elif e['to_anchor']!=r: e['crossing_text']=ASHORE
ways=[e for e in ways if e['from_anchor'] not in ('reservoir','in_stream')]
for d,to in (('north','reservoir_north'),('south','reservoir_south')):
    sail('reservoir',d,to,ASHORE,'afloat'); stay('reservoir',d,NOT_BY_BOAT,'aboard')
    fixed.append({'macro_edge_id':f'reservoir_{d}','from_anchor':'reservoir','to_anchor':to,'direction':'unidirectional','passage_name':d})
sail('reservoir','west','in_stream','','aboard'); stay('reservoir','west',NO_BOAT); stay('reservoir','up',READ_IT,'aboard'); stay('reservoir','up',NO_BOAT); stay('reservoir','down',READ_IT,'aboard'); stay('reservoir','down','The dam blocks your way.')
for d in WAYS:
    if d not in ('north','south','east','west','up','down'): stay('reservoir',d,READ_IT,'aboard')
    if d not in ('east','west','south'): stay('in_stream',d,READ_IT)
sail('in_stream','land','stream_view',ASHORE); sail('in_stream','east','reservoir','','afloat'); sail('in_stream','east','reservoir',ASHORE); stay('in_stream','west','The channel is too narrow.')
BANKS=['dam_base','white_cliffs_north','white_cliffs_south','shore','sandy_beach','reservoir_south','reservoir_north','stream_view']
for r in [r['entity_id'] for r in rooms]:
    if r in WATER: continue
    here={e['passage_name'] for e in ways if e['from_anchor']==r}
    for d in WAYS:
        if d in ('east','west'):
            if d in here: stay(r,d,NOT_BY_BOAT,'aboard')
        elif d in here or r in BANKS: stay(r,d,READ_IT,'aboard')
ways=fixed+ways
w(f'{E}/rooms/rooms.yaml',rooms); w(f'{E}/macros/exits.yaml',ways)
OBJ='LEAVES NEST EGG CANARY BROKEN-EGG BROKEN-CANARY MAILBOX ADVERTISEMENT KITCHEN-TABLE BOTTLE WATER SANDWICH-BAG LUNCH GARLIC TROPHY-CASE SWORD LAMP RUG TRAP-DOOR ATTIC-TABLE KNIFE ROPE TROLL AXE CYCLOPS BONES BURNED-OUT-LANTERN BAG-OF-COINS RUSTY-KNIFE KEYS CHALICE THIEF STILETTO LARGE-BAG BELL BOOK CANDLES HOT-BELL GHOSTS MATCH GUIDE BOLT BUBBLE BLUE-BUTTON RED-BUTTON BROWN-BUTTON YELLOW-BUTTON TOOL-CHEST SCREWDRIVER WRENCH TUBE PUTTY LEAK DAM CONTROL-PANEL TRUNK PUMP TRIDENT MIRROR-1 MIRROR-2 PEDESTAL TORCH RAILING ALTAR PRAYER COFFIN SCEPTRE ENGRAVINGS BAR SKULL INFLATABLE-BOAT BROKEN-LAMP PAINTING OWNERS-MANUAL LOWERED-BASKET RAISED-BASKET BAT TIMBERS DIAMOND JADE MACHINE GUNK BRACELET COAL MACHINE-SWITCH INFLATED-BOAT PUNCTURED-BOAT POT-OF-GOLD BUOY EMERALD SHOVEL SAND SCARAB MAP BOAT-LABEL BAUBLE BARROW BARROW-DOOR'.split()
POS={'SWORD':1,'LAMP':2,'BOTTLE':1,'SANDWICH-BAG':2,'LUNCH':1,'GARLIC':0,'RUSTY-KNIFE':1,'BURNED-OUT-LANTERN':2,'KEYS':3,'BAG-OF-COINS':4,'WRENCH':1,'TUBE':2,'SCREWDRIVER':3,'TOOL-CHEST':4,'JADE':1,'BAT':2}
def obj(n,eid=None,at=...):
    t=T[n]; f=t.get('FLAGS',[]); a=(low(t['IN']) if 'IN' in t else None) if at is ... else at
    c={'aliases':[' '.join([*t.get('ADJECTIVE',[]),*t.get('SYNONYM',[])]).lower()],'takeable':'TAKEBIT' in f,'here':t.get('LDESC') or f"There is a {t['DESC']} here."}
    if 'TAKEBIT' not in f: c['portable']=False
    if 'NDESCBIT' in f: c['hidden']=True
    if 'FDESC' in t: c['first']=t['FDESC']; c['fresh']=True
    else: c['fresh']=False
    if 'SIZE' in t or 'TAKEBIT' in f: c['weight']=int(t.get('SIZE',5))
    if n in SCENERY: c['hidden']=True
    if 'CAPACITY' in t: c['max_weight']=int(t['CAPACITY'])
    if 'TEXT' in t: c['text']=t['TEXT']
    c['readable']='READBIT' in f; c['wanted']='TAKEBIT' in f or 'TRYTAKEBIT' in f
    if 'CONTBIT' in f: c['reach_inside']='OPENBIT' in f; c['opens']='SURFACEBIT' not in f
    if n=='LAMP': c['light']=False
    if n in ('CANDLES','TORCH'): c['light']=True
    if n in POS: c['position']=POS[n]
    if n=='TORCH': c['here']='There is a torch here (providing light).'
    return {'entity_id':eid or low(n),'type':'thing','name':t['DESC'],'components':c,'spatial_anchor':a}
objs=[obj(n) for n in OBJ]
by={o['entity_id']:o for o in objs}
by['bottle']['components']['reach_inside']=True; by['bottle']['components']['opens']=False; by['bottle']['components']['uncorked']=False
by['inflated_boat']['components'].update(reach_inside=True,opens=False); by['pot_of_gold']['spatial_anchor']=by['scarab']['spatial_anchor']=by['map']['spatial_anchor']=None
by['trap_door']['spatial_anchor']=None; by['raised_basket']['components'].update(opens=False,shut=False)
objs+=[obj('TRAP-DOOR','trap_door_below','cellar'),*[obj(n,at='west_of_house' if n in T['WEST-OF-HOUSE']['GLOBAL'] else None) for n in SCENERY],obj('GRATE','grate','grating_room')]
for o in objs: by[o['entity_id']]=o
for n in ('nest','egg','broken_egg'): by[n]['components']['opens']=False
by['trophy_case']['components'].update(reach_inside=True); by['troll']['components'].update(reach_inside=True,opens=False); by['axe']['components']['hidden']=False
by['egg']['components']['reach_inside']=False; by['broken_egg']['spatial_anchor']=None
for t_ in ('large_bag','bag_of_coins','sandwich_bag'): by[t_]['components']['aliases'].append('bag')
by['thief']['spatial_anchor']=None; by['thief']['components'].update(reach_inside=True,opens=False); by['stiletto']['components']['hidden']=False
objs+=[{'entity_id':e_,'type':'marker','name':f'({e_})','components':{'portable':False,'hidden':True,'takeable':False,'fresh':False},'spatial_anchor':a_} for e_,a_ in (('prowler','round_room'),('stash',None),('deep',None),('void',None),('between',None))]
by['leak']['spatial_anchor']=None; by['trunk']['spatial_anchor']='deep'; by['hot_bell']['spatial_anchor']=None
by['global_water']['name']='quantity of water'
for n_ in ('book','tool_chest'): by[n_]['components'].update(opens=False)
for n_ in ('bubble','bolt','dam','control_panel','railing','ghosts','leak','prayer'): by[n_]['components']['hidden']=True
objs+=[{'entity_id':p_,'type':'thing','name':p_,'components':{'portable':False,'hidden':True,'takeable':False,'fresh':False,'here':'','aliases':[a_]},'spatial_anchor':None} for p_,a_ in (('lake','lake'),('stream','stream'),('chasm','chasm'),('gate','gates gateway'),('paint','paint'),('chain','chain'),('gas','gas odor'))]
EXTRA=[('mountain_range','MOUNTAIN-RANGE','mountains'),('front_door','FRONT-DOOR','west_of_house'),('wooden_door','WOODEN-DOOR','living_room')]
objs+=[{**obj(n_,i_,r_),'components':{**obj(n_,i_,r_)['components'],'hidden':True}} for i_,n_,r_ in EXTRA]; EXTRA=[x_[0] for x_ in EXTRA]
# What is everywhere: it goes along with whoever plays.
for i_,n_,a_ in (('self','(self)',''),('me','you','me myself self cretin'),('hands','pair of hands','bare pair hands hand'),('lungs','blast of air','lungs air mouth breath'),('ground','ground','ground dirt floor'),('grue','lurking grue','lurking sinister hungry silent grue'),('sailor','sailor','sailor footpad aviator'),('blessings','blessings','blessings graces'),('zorkmid','zorkmid','zorkmid'),('teeth','set of teeth','overboard teeth'),('pathobj','passage','forest narrow long winding trail path')):
    objs.append({'entity_id':i_,'type':'marker','name':n_,'components':{'portable':False,'weight':0,'hidden':True,'takeable':False,'fresh':False,**({'aliases':[a_]} if a_ else {'reach_inside':True})},'spatial_anchor':'self' if a_ else 'adventurer'})
objs.append({'entity_id':'halo','type':'marker','name':'(halo)','components':{'portable':True,'weight':0,'hidden':True,'takeable':False,'fresh':False,'light':True},'spatial_anchor':None})
w(f'{E}/things/things.yaml',objs)
# ---- rules
HEAVY='Your load is too heavy.'
rules=[]
def rule(verb,out,target=None,when=(),ops=(),p=0,context=None,free=False,refusal=None,**c):
    q={**({} if verb=='@tick' else {'subject':'player'}),'verb':verb,**({'target':target} if target else {}),**({'context':context} if context else {}),**c}
    last=out.rstrip('?').split(' ')[-1]
    asks={'asks':last if last in ('with','in','to','on','at') else ''} if out.startswith('What do you want to ') else {}
    n=f"{verb.strip('@').replace(' ','_')}_{len(rules)+1}"
    rules.append({'hyper_edge_id':n,'name':n,'priority':round(p*1000) if verb=='@tick' else p,'clique':q,**({'when':list(when)} if when else {}),**({'operators':list(ops)} if ops else {}),'output':out,**asks,**({} if free is False else {'time_passes':False if free is True else free}),**({'refusal':refusal or HEAVY} if refusal or verb=='take' and any(o.get('to_container')=='player' for o in ops) else {})})
has=lambda e,k,v:{'type':'entity_has_component','entity':e,'component':k,'value':v}
isin=lambda e,r:{'type':'entity_in_room','entity':e,'room':r}
notin=lambda e,r:{'type':'entity_not_in_room','entity':e,'room':r}
on=lambda f:{'type':'flag_is_set','flag':f}; off=lambda f:{'type':'flag_is_not_set','flag':f}
DARK={'type':'is_dark','room':'@anchor'}
setf=lambda f,v=True:{'type':'FLAG','flag':f,'value':v}
chg=lambda e,k,a,b:{'type':'TRANSFORM','entity':e,'component':k,'old_value':a,'new_value':b}
mv=lambda e,to:{'type':'TRANSFER','entity':e,'to_container':to}
def save(name):
    w(f'{E}/actions/{name}.yaml',list(rules)[save.n:]); save.n=len(rules)
save.n=0
def pick(verb,texts,*a,when=(),**k):
    """One of *texts*, by the number rolled at the end of the last turn."""
    n=len(texts)
    for i,t in enumerate(texts):
        c=lambda op,v:{'type':'flag_compare','flag':'quip','op':op,'value':v}
        rule(verb,t,*a,when=[*when,*([c('gt',i*60//n)] if i else []),*([c('lte',(i+1)*60//n)] if i<n-1 else [])],**k)
DUMMY=['Look around.','Too late for that.','Have your eyes checked.']
YUKS=['A valiant attempt.',"You can't be serious.",'An interesting idea...','What a concept!']
THINGS='\n{contents:@fresh}\n{contents:@scene|newest}\n{contents:@vessel}'; NAME='{name}{contents:@aboard}'
FULL=NAME+'\n{description}{contents:@room}'+THINGS
BLACK='It is pitch black. You are likely to be eaten by a grue.'
rule('look',BLACK,'@none',[DARK],p=9)
rule('look',FULL,'@none')
rule('look',FULL,'@none',[has('@anchor','seen',False)],[chg('@anchor','seen',False,True)],p=1)
# Arriving: the eye catches up with the adventurer.
came={'and':[notin('eye','@anchor'),off('dying')]}; eye=mv('eye','@anchor')
rule('@tick','You have moved into a dark place.',when=[came,DARK],p=70)
rule('@tick',BLACK,when=[came,DARK],ops=[eye],p=52)
rule('@tick',FULL,when=[came,has('@anchor','maze',True)],ops=[eye],p=51)
rule('@tick',FULL,when=[came,has('@anchor','seen',False)],ops=[eye,chg('@anchor','seen',False,True)],p=51)
rule('@tick',NAME,when=[came,{'type':'flag_compare','flag':'wordy','op':'eq','value':'superbrief'}],ops=[eye],p=51.5)
rule('@tick',FULL,when=[came,{'type':'flag_compare','flag':'wordy','op':'eq','value':'verbose'}],ops=[eye],p=50.5)
rule('@tick',NAME+THINGS,when=[came],ops=[eye],p=50)
filled={'type':'container_empty','room':'@target'}
ALLNEW={'type':'container_has_none','room':'@target','component':'fresh','value':False}
LIST='\nThe {name} contains:\n{inside:@listed|newest}'
for verb,text,cond in (('@fresh','{first}',[has('@target','fresh',True)]),('@scene','{here}',[]),('@scene','{here} (outside the magic boat)',[on('aboard')])):
    lift=3 if 'outside' in text else 0
    rule(verb,text+'\n{inside:@fresh}'+LIST,'*',[*cond,has('@target','reach_inside',True)],p=1+lift)
    rule(verb,text+'\n{inside:@fresh}','*',[*cond,has('@target','reach_inside',True),ALLNEW],p=2+lift)
    rule(verb,text,'*',cond,p=lift)
SURE=[isin('bottle','kitchen_table'),has('bottle','fresh',True),isin('water','bottle')]
for v in ('@scene','examine'):
    for t_ in ('kitchen_table','attic_table','altar','pedestal'):
        rule(v,'{inside:@fresh}\nSitting on the {name} is:\n{inside:@listed|newest}',t_,p=13); rule(v,'{inside:@fresh}',t_,[ALLNEW],p=16)
    rule(v,'{inside:@fresh}\n{inside:@scene|newest}','kitchen_table',SURE,p=14)
    rule(v,'{inside:@fresh}\nYour collection of treasures consists of:\n{inside:@listed|newest}','trophy_case',p=13)
rule('@scene','','trophy_case',[filled],p=14); rule('examine','The {name} is empty.','trophy_case',[filled],p=14)
rule('examine','There\'s nothing on the {name}.','kitchen_table',[filled],p=17); rule('examine','There\'s nothing on the {name}.','attic_table',[filled],p=17)
rule('@listed','','*',[has('@target','fresh',True)],p=9)
rule('@listed','  A {name}\n  The {name} contains:\n{inside:@held2|newest}','*',[has('@target','reach_inside',True)],p=1)
rule('@listed','  A {name}','*',[filled],p=2); rule('@listed','  A {name} (providing light)','*',[has('@target','light',True)],p=3); rule('@listed','  A {name}','*')
rule('@scene','','*',[has('@target','hidden',True)],p=9)
rule('@scene','','*',[has('@target','fresh',True)],p=8)
rule('@held','  A {name}\n  The {name} contains:\n{inside:@held2|newest}','*',[has('@target','reach_inside',True)],p=1)
rule('@held2','    A {name}','*')
rule('@held','  A {name}','*',[filled],p=2)
rule('@held','  A {name} (providing light)','*',[has('@target','light',True)],p=3)
rule('@held','  A {name}','*')
rule('inventory','You are carrying:\n{carried:@held|newest}','@none')
rule('inventory','You are empty-handed.','@none',[{'type':'container_has_none','room':'player','component':'takeable','value':True}],p=1)
save('scene')
window=lambda:None
rule('@room',' You are behind the white house. A path leads into the forest to the east. In one corner of the house there is a small window which is open.'[1:],'eye',[on('window_open')],p=1,location='east_of_house')
rule('@room','You are behind the white house. A path leads into the forest to the east. In one corner of the house there is a small window which is slightly ajar.','eye',location='east_of_house')
K='You are in the kitchen of the white house. A table seems to have been used recently for the preparation of food. A passage leads to the west and a dark staircase can be seen leading upward. A dark chimney leads down and to the east is a small window which is '
rule('@room',K+'open.','eye',[on('window_open')],p=1,location='kitchen'); rule('@room',K+'slightly ajar.','eye',location='kitchen')
V='You are in the living room. There is a doorway to the east, a wooden door with strange gothic lettering to the west, which appears to be nailed shut, a trophy case, '
rule('@room',V+'and a rug lying beside an open trap door.','eye',[on('rug_moved'),on('trap_open')],p=2,location='living_room')
rule('@room',V+'and a closed trap door at your feet.','eye',[on('rug_moved')],p=1,location='living_room')
rule('@room',V+'and a large oriental rug in the center of the room.','eye',location='living_room')
save('rooms')
rule('go',"You can't go that way.",'@absent')
for i,n in enumerate(SCENERY):
    rule('@tick','',when=[has('@anchor',f'has_{low(n)}',True),notin(low(n),'@anchor')],ops=[mv(low(n),'@anchor')],p=90)
for n in sorted(set(PSEUDO.values())):
    rule('@tick','',when=[has('@anchor',f'has_{n}',True),notin(n,'@anchor')],ops=[mv(n,'@anchor')],p=90)
rule('take','You already have that!','*',[isin('@target','player')],p=9)
for hurt_ in (False,True):
    if hurt_: HEAVY='Your load is too heavy, especially in light of your condition.'
    c_=[{'type':'flag_compare','flag':'wounds','op':'gte','value':1}] if hurt_ else []
    rule('take','Taken.','*',[has('@target','takeable',True),has('@target','fresh',True),*c_],[mv('*','player'),chg('*','fresh',True,False)],p=1)
    rule('take','Taken.','*',[has('@target','takeable',True),*c_],[mv('*','player')])
HEAVY='Your load is too heavy.'
pick('take',YUKS,'*',p=-1)
rule('take',"It's in the bottle. Perhaps you should take that instead.",'water',[isin('water','bottle')],p=10)
rule('take','The water slips through your fingers.','water',[isin('water','bottle'),has('bottle','uncorked',True)],p=11,context='bottle')
rule('take','The trophy case is securely fastened to the wall.','trophy_case')
rule('take','The rug is extremely heavy and cannot be carried.','rug')
rule('drop','Dropped.','*',[isin('@target','player')],[mv('*','@anchor')])
rule('drop',"You don't have the {name}.",'*',p=-1,free=True)
rule('put','Done.','*',[has('@context','reach_inside',True)],[mv('*','@context')],context='*',refusal="There's no room.")
rule('put',"You can't do that.",'*',context='*',p=-2)
rule('put',"The {said_context} isn't open.",'*',[has('@context','opens',True)],context='*',p=-1)
rule('open','It is already open.','*',[has('@target','opens',True),has('@target','reach_inside',True)],p=3)
op=chg('*','reach_inside',False,True)
rule('open','Opened.','*',[has('@target','opens',True),filled],[op],p=2)
rule('open','Opened.','*',[has('@target','opens',True),filled,has('@target','fresh',True)],[op,chg('*','fresh',True,False)],p=6)
rule('open','Opening the {name} reveals {inside:@a}.','*',[has('@target','opens',True)],[op],p=1)
rule('open','Opening the {name} reveals {inside:@a}.','*',[has('@target','opens',True),has('@target','fresh',True)],[op,chg('*','fresh',True,False)],p=5)
rule('open','You must tell me how to do that to a {name}.','*',p=-1)
rule('@a','a {name}','*')
rule('open','Opening the brown sack reveals a clove of garlic, and a lunch.','sandwich_bag',[has('sandwich_bag','reach_inside',False),isin('garlic','sandwich_bag'),isin('lunch','sandwich_bag')],[op],p=2)
rule('open','Opening the brown sack reveals a clove of garlic, and a lunch.','sandwich_bag',[has('sandwich_bag','reach_inside',False),isin('garlic','sandwich_bag'),isin('lunch','sandwich_bag'),has('@target','fresh',True)],[op,chg('*','fresh',True,False)],p=6)
rule('put',"You don't have the {name}.",'*',[notin('@target','player'),has('@context','reach_inside',True)],context='*',p=3,free=True)
rule('close','Closed.','*',[has('@target','opens',True),has('@target','reach_inside',True)],[chg('*','reach_inside',True,False)],p=1)
rule('close','It is already closed.','*',[has('@target','opens',True)])
rule('close','You must tell me how to do that to a {name}.','*',p=-1)
rule('read','{text}','advertisement'); rule('examine','{text}','advertisement')
rule('read','How does one read a {name}?','*',p=-1)
rule('examine',"There's nothing special about the {name}.",'*',p=-1)
save('common')
AB='You are in a small room near the maze. There are twisty passages in the immediate vicinity.\n'
rule('@room',AB+'Above you is an open grating with sunlight pouring in.','eye',[on('grate_open')],p=2,location='grating_room')
rule('@room',AB+'Above you is a grating.','eye',[on('unlocked')],p=1,location='grating_room')
rule('@room',AB+'Above you is a grating locked with a skull-and-crossbones lock.','eye',location='grating_room')
V2='You are in the living room. There is a doorway to the east. To the west is a cyclops-shaped opening in an old wooden door, above which is some strange gothic lettering, a trophy case, '
rule('@room',V2+'and a rug lying beside an open trap door.','eye',[on('magic_flag'),on('rug_moved'),on('trap_open')],p=5,location='living_room')
rule('@room',V2+'and a closed trap door at your feet.','eye',[on('magic_flag'),on('rug_moved')],p=4,location='living_room')
rule('@room',V2+'and a large oriental rug in the center of the room.','eye',[on('magic_flag')],p=3,location='living_room')
for win in ('kitchen_window',):
    rule('open','With great effort, you open the window far enough to allow entry.',win,[off('window_open')],[setf('window_open')],p=5)
    pick('open',DUMMY,win,p=4)
    rule('close','The window closes (more easily than it opened).',win,[on('window_open')],[setf('window_open',False)],p=5)
    pick('close',DUMMY,win,p=4)
rule('move','With a great effort, the rug is moved to one side of the room, revealing the dusty cover of a closed trap door.','rug',[off('rug_moved')],[setf('rug_moved'),mv('trap_door','living_room')],p=1)
rule('move','Having moved the carpet previously, you find it impossible to move it again.','rug')
rule('open','The door reluctantly opens to reveal a rickety staircase descending into darkness.','trap_door',[off('trap_open')],[setf('trap_open')],p=5)
pick('open',DUMMY,'trap_door',p=4); pick('close',DUMMY,'trap_door',p=4)
rule('close','The door swings shut and closes.','trap_door',[on('trap_open')],[setf('trap_open',False)],p=5)
rule('open','The door is locked from above.','trap_door_below',[off('trap_open')],p=5)
rule('@tick','The trap door crashes shut, and you hear someone barring it.',when=[isin('player','cellar'),came,on('trap_open'),off('barred')],ops=[setf('trap_open',False),setf('barred')],p=60)
save('house')
rule('turn on','It is already on.','lamp',[has('lamp','light',True)],p=1)
rule('turn on','The brass lantern is now on.','lamp',[has('lamp','light',False)],[chg('lamp','light',False,True)])
rule('turn on','The brass lantern is now on.','lamp',[has('lamp','light',False),DARK],[chg('lamp','light',False,True),setf('look_again')],p=2)
rule('turn on',"You can't turn that on.",'*',p=-3)
rule('turn off','The brass lantern is now off.','lamp',[has('lamp','light',True)],[chg('lamp','light',True,False),setf('light_out')],p=1)
rule('turn off','It is already off.','lamp')
rule('turn off',"You can't turn that off.",'*',p=-1)
rule('@tick',FULL,when=[on('look_again'),has('@anchor','seen',False)],ops=[setf('look_again',False),chg('@anchor','seen',False,True)],p=41)
rule('@tick',FULL,when=[on('look_again')],ops=[setf('look_again',False)],p=40)
rule('@tick','It is now pitch black.',when=[on('light_out'),DARK],ops=[setf('light_out',False)],p=41)
rule('@tick','',when=[on('light_out')],ops=[setf('light_out',False)],p=40)
save('lamp')
sw={'and':[isin('sword','player'),off('dying')]}
rule('@tick','',ops=[setf('danger',0)],p=13)
NEXT_TO={'troll':('troll_room','cellar ew_passage maze_1'),'cyclops':('cyclops_room','maze_15 treasure_room'),'bat':('bat_room','squeeky_room shaft_room'),'ghosts':('entrance_to_hades','tiny_cave land_of_living_dead')}
for v,(home,around) in NEXT_TO.items():
    for near in around.split():
        rule('@tick','',when=[isin('player',near),isin(v,home)],ops=[setf('danger',1)],p=12)
    rule('@tick','',when=[isin('player',home),isin(v,home)],ops=[setf('danger',2)],p=11)
rule('@tick','',when=[isin('thief','@anchor')],ops=[setf('danger',2)],p=11)
for n,t in ((2,'Your sword has begun to glow very brightly.'),(1,'Your sword is glowing with a faint blue glow.'),(0,'Your sword is no longer glowing.')):
    cmp=lambda f,op,v:{'type':'flag_compare','flag':f,'op':op,'value':v}
    rule('@tick',t,when=[sw,cmp('danger','eq',n),cmp('glow','ne',n)],ops=[setf('glow',n)],p=10)
save('sword')
# ---- forest
CL='You are in a clearing, with a forest surrounding you on all sides. A path leads south.'
rule('@room',CL+'\nThere is an open grating, descending into darkness.','eye',[on('grate_open')],p=2,location='grating_clearing')
rule('@room',CL+'\nThere is a grating securely fastened into the ground.','eye',[on('grate_revealed')],p=1,location='grating_clearing')
rule('@room',CL,'eye',location='grating_clearing')
show=[setf('grate_revealed'),mv('grate','grating_clearing')]
rule('@tick','',when=[isin('player','grating_room')],ops=[mv('grate','grating_room')],p=90)
rule('@tick','',when=[isin('player','grating_clearing'),on('grate_revealed')],ops=[mv('grate','grating_clearing')],p=90)
G='In disturbing the pile of leaves, a grating is revealed.'
rule('take',G+'\nTaken.','leaves',[off('grate_revealed')],[*show,mv('leaves','player')],p=5)
rule('move','Done.\n'+G,'leaves',[off('grate_revealed')],show,p=5)
rule('move','Done.','leaves',p=4)
rule('count','There are 69,105 leaves here.','leaves')
rule('look under','Underneath the pile of leaves is a grating. As you release the leaves, the grating is once again concealed from view.','leaves',[off('grate_revealed')],p=5)
rule('look under','There is nothing but dust there.','*')
rule('open','The grating is locked.','grate',[off('unlocked')],p=9); rule('close','The grating is locked.','grate',[off('unlocked')],p=9)
pick('open',DUMMY,'grate',when=[on('grate_open')],p=8); pick('close',DUMMY,'grate',when=[off('grate_open')],p=8)
lit=chg('grating_room','dark',True,False); unlit=chg('grating_room','dark',False,True); OG='The grating opens to reveal trees above you.'
rule('open',OG+'\nA pile of leaves falls onto your head and to the ground.','grate',[off('grate_revealed')],[setf('grate_open'),setf('grate_revealed'),mv('leaves','grating_room'),lit],p=7,location='grating_room')
rule('open',OG,'grate',(),[setf('grate_open'),lit],p=6)
rule('close','The grating is closed.','grate',(),[setf('grate_open',False),unlit],p=6)
rule('examine','The grating is open.','grate',[on('grate_open')],p=5)
rule('unlock','The grate is unlocked.','grate',ops=[setf('unlocked')],p=5,instrument='keys',instrument_any=True,location='grating_room')
rule('unlock','(with the skeleton key)\nThe grate is unlocked.','grate',[isin('keys','player')],[setf('unlocked')],p=3,location='grating_room')
rule('lock','(with the skeleton key)\nThe grate is locked.','grate',[isin('keys','player')],[setf('unlocked',False)],p=3,location='grating_room')
rule('unlock',"You can't reach the lock from here.",'grate',p=5,instrument='keys',instrument_any=True,location='grating_clearing')
rule('unlock',"Can you unlock a grating with a {said_instrument}?",'grate',p=4,instrument='*',instrument_any=True)
rule('unlock',"It doesn't seem to work.",'*',p=-1,instrument='*',instrument_any=True)
rule('lock','The grate is locked.','grate',ops=[setf('unlocked',False)],p=5,location='grating_room',instrument='keys',instrument_any=True)
rule('lock',"You can't lock it from this side.",'grate',p=5,location='grating_clearing',instrument='keys',instrument_any=True)
rule('lock',"It doesn't seem to work.",'*',p=-1,instrument='*',instrument_any=True)
for v_ in ('unlock','lock'): rule(v_,f'What do you want to {v_} the {{said_target}} with?','*',p=-2,free=True)
for h_ in [o['entity_id'] for o in objs if o['components']['takeable'] and o['components'].get('weight',5)>20]:
    rule('put',"It won't fit through the grating.",h_,[isin(h_,'player')],p=13,context='grate')
rule('put','The {name} goes through the grating into the darkness below.','*',[isin('@target','player')],[mv('*','grating_room')],p=12,context='grate')
rule('examine','The grating is closed.','grate',[off('grate_open')],p=5)
rule('climb','','tree',[isin('player','path')],[{'type':'TELEPORT','entity':'player','to_anchor':'up_a_tree'}])
rule('jump','In a feat of unaccustomed daring, you manage to land on your feet without killing yourself.','@none',ops=[{'type':'TELEPORT','entity':'player','to_anchor':'path'}],p=5,location='up_a_tree')
rule('drop','The nest falls to the ground, and the egg spills out of it, seriously damaged.','nest',[isin('nest','player'),isin('egg','nest')],[mv('nest','path'),mv('egg',None),mv('broken_egg','path')],p=6,location='up_a_tree')
rule('drop','The egg falls to the ground and springs open, seriously damaged. '+T['BROKEN-CANARY']['FDESC']+'','egg',[isin('egg','player')],[mv('egg',None),mv('broken_egg','path')],p=6,location='up_a_tree')
rule('drop','The {name} falls to the ground.','*',[isin('@target','player')],[mv('*','path')],p=5,location='up_a_tree')
rule('open','You have neither the tools nor the expertise.','egg',p=5)
rule('examine','The {name} is closed.','*',[has('@target','reach_inside',False)],p=1)
rule('examine','The {name} is empty.','*',[has('@target','reach_inside',True),filled],p=4)
rule('examine','{inside:@fresh}'+LIST,'*',[has('@target','reach_inside',True)],p=1)
rule('examine','{inside:@fresh}','*',[has('@target','reach_inside',True),ALLNEW],p=3)
rule('examine',LIST.strip(),'*',[has('@target','reach_inside',True),{'type':'container_has_none','room':'@target','component':'fresh','value':True}],p=2)
rule('examine','The house is a beautiful colonial house which is painted white. It is clear that the owners must have been extremely wealthy.','white_house')
rule('open',"I can't see how to get in from here.",'white_house',p=5); rule('go',"I can't see how to get in from here.",'white_house')
rule('examine','The boards are securely fastened.','board'); rule('take','The boards are securely fastened.','board')
rule('open',"The windows are boarded and can't be opened.",'boarded_window',p=5)
rule('listen','The pines and the hemlocks seem to be murmuring.','forest')
save('forest')
# ---- fighting
FL=lambda f,op,v:{'type':'flag_compare','flag':f,'op':op,'value':v}
eq=lambda f,v:FL(f,'eq',v)
between=lambda f,a,b:[FL(f,'gte',a),FL(f,'lte',b)]
roll=lambda f,n:{'type':'FLAG','flag':f,'roll':n}
add=lambda f,n:{'type':'FLAG','flag':f,'add':n}
MISS,KO,KILL,LIGHT,SERIOUS,DIZZY,DISARM=range(1,8)
def odds(att,dfn):
    """What each face of a nine-sided die means, as in the original tables."""
    row=lambda *n:[r for r,k in zip((MISS,DIZZY,LIGHT,SERIOUS,KO,KILL),n) for _ in range(k)]
    if dfn==1: return {1:row(4,2,0,0,2,1),2:row(3,2,0,0,2,2),3:row(2,2,0,0,2,3)}[min(att,3)]
    if dfn==2: return {1:row(5,2,2,0,0,0),2:row(3,2,3,0,1,0),3:row(2,2,3,0,1,1),4:row(1,2,3,0,1,2)}[min(att,4)]
    return {-2:row(5,2,2,0,0,0),-1:row(4,2,2,1,0,0),0:row(3,2,3,1,0,0),1:row(2,2,3,2,0,0),2:row(1,2,4,2,0,0)}[max(-2,min(2,att-dfn))]
def table(att,dfn,hit,die,when,p):
    row=odds(att,dfn); i=0
    while i<9:
        j=i
        while j<9 and row[j]==row[i]: j+=1
        rule('@tick','',when=[*when,eq(hit,0),*between(die,i+1,j)],ops=[setf(hit,row[i])],p=p); i=j
def remarks(texts,hit,k,when,p):
    n=len(texts)
    for i,t in enumerate(texts):
        rule('@tick',t,when=[*when,eq(hit,k),*between('word',i*60//n+1,(i+1)*60//n)],p=p)
STRIKE={MISS:["Your {W} misses the {X} by an inch.","A good slash, but it misses the {X} by a mile.","You charge, but the {X} jumps nimbly aside.","Clang! Crash! The {X} parries.","A quick stroke, but the {X} is on guard.","A good stroke, but it's too slow; the {X} dodges."],
 KO:["Your {W} crashes down, knocking the {X} into dreamland.","The {X} is battered into unconsciousness.","A furious exchange, and the {X} is knocked out!","The haft of your {W} knocks out the {X}.","The {X} is knocked out!"],
 KILL:["It's curtains for the {X} as your {W} removes his head.","The fatal blow strikes the {X} square in the heart: He dies.","The {X} takes a fatal blow and slumps to the floor dead."],
 LIGHT:["The {X} is struck on the arm; blood begins to trickle down.","Your {W} pinks the {X} on the wrist, but it's not serious.","Your stroke lands, but it was only the flat of the blade.","The blow lands, making a shallow gash in the {X}'s arm!"],
 SERIOUS:["The {X} receives a deep gash in his side.","A savage blow on the thigh! The {X} is stunned but can still fight!","Slash! Your blow lands! That one hit an artery, it could be serious!","Slash! Your stroke connects! This could be serious!"],
 DIZZY:["The {X} is staggered, and drops to his knees.","The {X} is momentarily disoriented and can't fight back.","The force of your blow knocks the {X} back, stunned.","The {X} is confused and can't fight back.","The quickness of your thrust knocks the {X} back, stunned."],
 DISARM:["The {X}'s weapon is knocked to the floor, leaving him unarmed.","The {X} is disarmed by a subtle feint past his guard."]}
TROLL={MISS:["The troll swings his axe, but it misses.","The troll's axe barely misses your ear.","The axe sweeps past as you jump aside.","The axe crashes against the rock, throwing sparks!"],
 KO:["The flat of the troll's axe hits you delicately on the head, knocking you out."],
 KILL:["The troll neatly removes your head.","The troll's axe stroke cleaves you from the nave to the chops.","The troll's axe removes your head."],
 LIGHT:["The axe gets you right in the side. Ouch!","The flat of the troll's axe skins across your forearm.","The troll's swing almost knocks you over as you barely parry in time.","The troll swings his axe, and it nicks your arm as you dodge."],
 SERIOUS:["The troll charges, and his axe slashes you on your {W} arm.","An axe stroke makes a deep wound in your leg.","The troll's axe swings down, gashing your shoulder."],
 DIZZY:["The troll hits you with a glancing blow, and you are momentarily stunned.","The troll swings; the blade turns on your armor but crashes broadside into your head.","You stagger back under a hail of axe strokes.","The troll's mighty blow drops you to your knees."],
 DISARM:["The axe hits your {W} and knocks it spinning.","The troll swings, you parry, but the force of his blow knocks your {W} away.","The axe knocks your {W} out of your hand. It falls to the floor."]}
name=lambda t:t.replace('{W}','{flag:weapon}').replace('{X}','troll')
WEAPONS=('sword','knife','axe','rusty_knife','stiletto')
ARMS=(*WEAPONS,'sceptre'); WNAME={w_:by[w_]['name'] for w_ in ARMS}
# The adventurer's blow.
dice=[roll('die',9),roll('word',60),roll('quarter',4)]
for w_ in ARMS:
    blow=[*dice,setf('blow',w_),setf('weapon',WNAME[w_]),setf('troll_angry')]
    rule('attack','','troll',(),blow,p=5,instrument=w_,instrument_any=True)
    rule('attack',f'(with the {WNAME[w_]})','troll',[isin(w_,'player')],blow,p={'sword':4,'knife':3,'axe':2,'rusty_knife':1,'stiletto':0,'sceptre':-3}[w_])
for o_ in objs:
    if o_['components']['takeable'] and o_['entity_id'] not in ARMS:
        rule('attack',f"Trying to attack the {{name}} with a {o_['name']} is suicidal.",'troll',p=6,instrument=o_['entity_id'],instrument_any=True)
rule('attack',"I've known strange people, but fighting a {name}?",'*',p=4,instrument='*',instrument_any=True)
rule('attack',"You don't have that!",'*',p=8,instrument='@absent',free=True)
rule('attack','What do you want to attack the {said_target} with?','*',p=-5,free=True)
for w_ in WEAPONS:
    rule('attack',f"You don't have the {WNAME[w_]}.",'*',[notin(w_,'player')],p=7,instrument=w_,free=True)
for w_ in WEAPONS:
    rule('attack',f"(with the {WNAME[w_]})\nI've known strange people, but fighting a {{name}}?",'*',[isin(w_,'player')],p={'sword':3,'knife':2,'axe':1,'rusty_knife':0,'stiletto':-1}[w_])
hero=on('blow'); T_='troll'; hero_sword=eq('blow','sword')
rule('@tick','You are still recovering from that last blow, so your attack is ineffective.',when=[hero,on('dizzy')],ops=[setf('dizzy',False),setf('hit',9)],p=39)
rule('@tick','The unconscious troll cannot defend himself: He dies.',when=[hero,on('troll_out')],ops=[setf('hit',KILL),setf('silent')],p=38)
rule('@tick','The unarmed troll cannot defend himself: He dies.',when=[hero,off('troll_out'),notin('axe',T_)],ops=[setf('hit',KILL),setf('silent')],p=38)
MIGHT=((1,[FL('might','lte',-1)]),(2,[eq('might',0)]),(3,[eq('might',1)]),(4,[FL('might','gte',2)]))
for att,mw in MIGHT:
    table(att,1,'hit','die',[hero,*mw,eq('blow','sword')],37)
    table(att,1,'hit','die',[hero,*mw,{'type':'flag_compare','flag':'blow','op':'ne','value':'sword'},on('troll_hurt')],37)
    table(att,2,'hit','die',[hero,*mw,{'type':'flag_compare','flag':'blow','op':'ne','value':'sword'},off('troll_hurt')],37)
rule('@tick','',when=[hero,eq('hit',DIZZY),eq('quarter',1)],ops=[setf('hit',DISARM)],p=36)
for k in STRIKE: remarks([name(t) for t in STRIKE[k]],'hit',k,[hero,off('silent')],35)
drop_axe=mv('axe','troll_room')
rule('@tick','',when=[hero,eq('hit',KO),isin('axe',T_)],ops=[drop_axe],p=34)
rule('@tick','',when=[hero,eq('hit',KO)],ops=[setf('troll_out'),setf('troll_flag'),setf('troll_angry',False),setf('stirring',0)],p=33)
rule('@tick','',when=[hero,eq('hit',DIZZY)],ops=[setf('troll_dizzy')],p=33)
rule('@tick','',when=[hero,eq('hit',DISARM)],ops=[drop_axe],p=33)
rule('@tick','',when=[hero,eq('hit',LIGHT)],ops=[setf('troll_hurt')],p=33)
rule('@tick','',when=[hero_sword,FL('hit','lt',9)],ops=[setf('troll_hurt')],p=32)
rule('@tick','',when=[hero,eq('hit',KILL),isin('axe',T_)],ops=[drop_axe],p=32)
FOG='Almost as soon as the troll breathes his last breath, a cloud of sinister black fog envelops him, and when the fog lifts, the carcass has disappeared.'
rule('@tick',FOG,when=[hero,eq('hit',KILL)],ops=[mv(T_,None),setf('troll_flag'),setf('troll_angry',False),setf('troll_out',False)],p=31)
rule('@tick','',when=[hero],ops=[setf('hit',0),setf('silent',False),setf('blow',False)],p=30)
rule('@tick','',when=[hero_sword],ops=[setf('sworded')],p=31)
# The troll's turn.
near=[isin(T_,'troll_room'),isin('player','troll_room'),off('dying'),off('dead')]
up=[*near,off('troll_out')]
rule('@tick','',when=near,ops=[*dice,roll('chance',100),setf('busy',False)],p=8)
rule('@tick','The troll stirs, quickly resuming a fighting stance.',when=[*near,on('troll_out'),eq('stirring',1),*between('chance',1,25)],ops=[setf('stirring',9)],p=7)
for k in (1,2,3,4):
    if k>1: rule('@tick','The troll stirs, quickly resuming a fighting stance.',when=[*near,on('troll_out'),eq('stirring',k),*between('chance',1,25*k)],ops=[setf('stirring',9)],p=7)
rule('@tick','',when=[*near,on('troll_out'),FL('stirring','lte',4)],ops=[add('stirring',1)],p=6)
awake=[setf('troll_out',False),setf('troll_flag',False),setf('stirring',0)]
rule('@tick','',when=[on('troll_out'),eq('stirring',9),isin('axe','troll_room')],ops=[mv('axe',T_)],p=5)
rule('@tick','',when=[on('troll_out'),eq('stirring',9)],ops=[*awake,setf('troll_angry'),setf('busy')],p=4)
rule('@tick','',when=[*up,off('troll_angry'),*between('chance',1,33)],ops=[setf('troll_angry'),roll('chance',100)],p=5)
mad=[*up,on('troll_angry'),off('busy')]
rule('@tick','The troll, angered and humiliated, recovers his weapon. He appears to have an axe to grind with you.',when=[*mad,isin('axe','troll_room'),*between('chance',1,75)],ops=[mv('axe',T_),setf('busy')],p=3)
rule('@tick','The troll, disarmed, cowers in terror, pleading for his life in the guttural tongue of the trolls.',when=[*mad,notin('axe',T_)],ops=[setf('busy')],p=2)
rule('@tick','',when=mad,ops=[setf('dizzy',False),setf('weapon','')],p=1)
rule('@tick','The troll slowly regains his feet.',when=[*mad,on('troll_dizzy')],ops=[setf('troll_dizzy',False),setf('busy')],p=0)
for w_,q in (('axe',-1),('knife',-2),('sword',-3)):
    rule('@tick','',when=[*mad,isin(w_,'player')],ops=[setf('weapon',WNAME[w_])],p=q)
for w_ in WEAPONS:  # the last one taken is the one at hand
    rule('@tick','',when=[*mad,isin(w_,'player'),eq('grip',WNAME[w_])],ops=[setf('weapon',WNAME[w_])],p=-3.5)
    rule('@tick','',when=[isin(w_,'player'),off(f'gripped_{w_}')],ops=[setf('grip',WNAME[w_]),setf(f'gripped_{w_}')],p=86)
    rule('@tick','',when=[notin(w_,'player'),on(f'gripped_{w_}')],ops=[setf(f'gripped_{w_}',False)],p=86)
for dfn,mw in MIGHT:
    table(1,dfn,'wound','die',[*mad,*mw,on('troll_hurt')],-4)
    table(1,dfn,'wound','die',[*mad,*mw,off('troll_hurt'),on('sworded')],-4)
    table(2,dfn,'wound','die',[*mad,*mw,off('troll_hurt'),off('sworded')],-4)
rule('@tick','',when=[on('sworded')],ops=[setf('sworded',False)],p=-12)
rule('@tick','',when=[*mad,eq('wound',DIZZY),eq('quarter',1),{'type':'flag_compare','flag':'weapon','op':'ne','value':''}],ops=[setf('wound',DISARM)],p=-5)
for k in TROLL: remarks([name(t) for t in TROLL[k]],'wound',k,mad,-6)
for k,n in ((LIGHT,1),(SERIOUS,2)):
    rule('@tick','',when=[eq('wound',k)],ops=[add('might',-n),add('wounds',n),{'type':'TRANSFORM','entity':'player','component':'max_weight','add':-10*n}],p=-7)
rule('@tick','',when=[eq('wound',DIZZY)],ops=[setf('dizzy')],p=-7)
for w_ in WEAPONS:
    rule('@tick','',when=[eq('wound',DISARM),eq('weapon',WNAME[w_]),isin(w_,'player')],ops=[mv(w_,'@anchor'),setf('lost',WNAME[w_])],p=-7)
for w_ in WEAPONS:
    rule('@tick',f'Fortunately, you still have a {WNAME[w_]}.',when=[on('lost'),isin(w_,'player')],ops=[setf('lost',False),setf('grip',WNAME[w_])],p=-8)
LAST="It appears that that last blow was too much for you. I'm afraid you are dead."
rule('@tick',LAST,when=[eq('wound',KILL)],ops=[setf('dying')],p=-9)
rule('@tick',LAST,when=[FL('wound','gte',LIGHT),FL('might','lte',-2),off('dying')],ops=[setf('dying')],p=-10)
for k in range(1,8): rule('@tick','',when=[FL('wound','gte',1),eq('wounds',k)],ops=[setf('heal',30*k+1)],p=-11)
rule('@tick','',when=[FL('wound','gte',1)],ops=[setf('wound',0),setf('lost',False)],p=-12)
# Alone again: the troll calms down and gets ready.
gone=[isin(T_,'troll_room'),notin('player','troll_room')]
rule('@tick','',when=[*gone,isin('axe','troll_room')],ops=[mv('axe',T_)],p=-12)
rule('@tick','',when=[*gone,on('troll_out')],ops=awake,p=-12)
rule('@tick','',when=gone,ops=[setf('troll_angry',False),setf('troll_dizzy',False)],p=-13)
# Wounds heal with time.
rule('@tick','',when=[FL('wounds','gte',1)],ops=[add('heal',-1)],p=-14)
for k in range(1,8):
    rule('@tick','',when=[eq('wounds',k),FL('heal','lte',30*(k-1))],ops=[add('might',1),add('wounds',-1),{'type':'TRANSFORM','entity':'player','component':'max_weight','add':10}],p=-15)
HURT={1:'a light wound,',2:'a serious wound,',3:'several wounds,',4:'serious wounds,'}
LEFT={-1:'be killed by one more light wound',0:'be killed by a serious wound',1:'survive one serious wound',2:'survive several wounds'}
for n,hurt in ((0,None),*HURT.items()):
    for m,left in LEFT.items():
        for d,times in ((0,''),(1,'\nYou have been killed once.'),(2,'\nYou have been killed twice.')):
            rule('diagnose',('You are in perfect health.' if not n else f'You have {hurt} which will be cured after {{flag:heal}} moves.')+f'\nYou can {left}.'+times,'@none',[FL('wounds','gte',n),FL('might','gte',m),eq('deaths',d)],p=n*10+m+1)
for i in range(1,6):
    rule('@tick','',when=[FL('score','gte',70*i),FL('tier','lt',i)],ops=[add('tier',1),add('might',1)],p=78)
    rule('@tick','',when=[FL('score','lt',70*i),FL('tier','gte',i)],ops=[add('tier',-1),add('might',-1)],p=78)
# Death.
rule('@tick','You clearly are a suicidal maniac. We don\'t allow psychotics in the cave, since they may harm other adventurers. Your remains will be installed in the Land of the Living Dead, where your fellow adventurers may gloat over them.',when=[on('dying'),FL('deaths','gte',2)],ops=[setf('lost_game')],p=-20)
TWICE='It takes a talented person to be killed while already dead. YOU are such a talent. Unfortunately, it takes a talented person to deal with it. I am not such a talent. Sorry.'
rule('@tick',TWICE,when=[on('dying'),on('dead')],ops=[setf('lost_game')],p=-19.5)
rule('@tick','Bad luck, huh?',when=[on('dying'),off('dead'),on('unlucky')],p=-19)
HELL="****  You have died  ****\n\nAs you take your last breath, you feel relieved of your burdens. The feeling passes as you find yourself before the gates of Hell, where the spirits jeer at you and deny you entry. Your senses are disturbed. The objects in the dungeon appear indistinct, bleached of color, even unreal."
AGAIN="****  You have died  ****\n\nNow, let's take a look here... Well, you probably deserve another chance. I can't quite fix you up completely, but you can't have everything."
seen_altar=has('south_temple','visited',True)
rule('@tick',HELL,when=[on('dying'),off('lost_game'),seen_altar],ops=[setf('dead'),setf('troll_flag'),mv('halo','player')],p=-20.5)
rule('@tick','',when=[on('dying'),off('lost_game'),seen_altar],ops=[add('deaths',1),add('score',-10),setf('reborn'),setf('dying',False),setf('might',-1)],p=-20.6)
rule('@tick',AGAIN,when=[on('dying'),off('lost_game')],ops=[add('deaths',1),add('score',-10),setf('reborn'),setf('dying',False),setf('might',-1),roll('place',8)],p=-21)
for i in range(6):
    rule('@tick','',when=[on('reborn'),eq('tier',i)],ops=[setf('wounds',1+i),setf('heal',30*(1+i))],p=-22)
rule('@tick','',when=[on('reborn'),isin('lamp','player')],ops=[mv('lamp','living_room')],p=-22)
ABOVE='west_of_house north_of_house east_of_house south_of_house forest_1 forest_2 forest_3 path clearing grating_clearing canyon_view'.split()
rule('@tick','',when=[on('reborn'),isin('coffin','player')],ops=[mv('coffin','egypt_room')],p=-22)
loose=[o['entity_id'] for o in objs if o['components']['takeable'] and o['entity_id'] not in ('lamp','coffin')]
rule('@tick','',when=[on('reborn')],ops=[setf('scatter',0)],p=-22)
for i,t_ in enumerate(loose):
    rule('@tick','',when=[on('reborn'),isin(t_,'player')],ops=[mv(t_,ABOVE[(i*5)%len(ABOVE)])],p=-23)
rule('@tick','',when=[on('reborn'),on('dead')],ops=[{'type':'TELEPORT','entity':'player','to_anchor':'entrance_to_hades'},{'type':'TELEPORT','entity':'eye','to_anchor':'entrance_to_hades'},setf('reborn',False),setf('glow',0),setf('newborn')],p=-23.5)
rule('@tick','',when=[on('reborn')],ops=[{'type':'TELEPORT','entity':'player','to_anchor':'forest_1'},{'type':'TELEPORT','entity':'eye','to_anchor':'forest_1'},setf('reborn',False),setf('glow',0),setf('newborn')],p=-24)
rule('@tick',FULL,when=[on('newborn')],ops=[setf('newborn',False)],p=-25)
# Walking in the dark.
rule('go','','@absent',[DARK],[setf('groping')],p=5)
rule('@tick','',ops=[roll('grue',100)],p=75,when=[DARK])
rule('@tick','Oh, no! You have walked into the slavering fangs of a lurking grue!',when=[on('groping'),FL('grue','lte',80)],ops=[setf('groping',False),setf('dying')],p=74)
rule('@tick',"You can't go that way.",when=[on('groping')],ops=[setf('groping',False)],p=73)
rule('@tick','Oh, no! A lurking grue slithered into the room and devoured you!',when=[came,DARK,on('was_dark'),FL('grue','lte',80)],ops=[setf('dying')],p=72)
rule('@tick','',when=[on('was_dark')],ops=[setf('was_dark',False)],p=-30)
rule('@tick','',when=[DARK],ops=[setf('was_dark')],p=-31)
# The troll's company.
LOOK={'out':'An unconscious troll is sprawled on the floor. All passages out of the room are open.','axe':'A nasty-looking troll, brandishing a bloody axe, blocks all passages out of the room.','bare':'A pathetically babbling troll is here.'}
for v in ('@scene','examine'):
    rule(v,LOOK['out'],'troll',[on('troll_out')],p=12); rule(v,LOOK['axe'],'troll',[isin('axe','troll')],p=11); rule(v,LOOK['bare'],'troll',p=10)
rule('take','The troll swings it out of your reach.','axe',[isin('axe','troll')],p=10)
rule('take',"The bloody axe seems white-hot. You can't hold on to it.",'axe',[isin('troll','@anchor'),isin('axe','@anchor'),off('troll_flag')],p=10)
SPIT='The troll spits in your face, grunting "Better luck next time" in a rather barbarous accent.'
rule('take',SPIT,'troll',p=5); rule('move',SPIT,'troll',p=5)
rule('listen','Every so often the troll says something, probably uncomplimentary, in his guttural tongue.','troll')
rule('talk',"The troll isn't much of a conversationalist.",'troll')
START={'give':'The troll, who is not overly proud, graciously accepts the gift','throw':'The troll, who is remarkably coordinated, catches the {name}'}
for v,t in START.items():
    rule(v,'The troll scratches his head in confusion, then takes the axe.','axe',[isin('axe','player')],[mv('axe','troll'),setf('troll_angry')],p=6,context='troll')
    rule(v,t+' and not having the most discriminating tastes, gleefully eats it.','*',[isin('@target','player')],[mv('*',None)],p=3,context='troll')
    for w_ in ('sword','knife'):
        rule(v,'',w_,[isin(w_,'player')],[mv(w_,'troll_room'),roll('gift',5),setf('given',WNAME[w_]),setf('how',v)],p=5,context='troll')
        s_=t.replace('{name}',WNAME[w_])
        rule('@tick',s_+' and eats it hungrily. Poor troll, he dies from an internal hemorrhage and his carcass disappears in a sinister black fog.',when=[eq('given',WNAME[w_]),eq('how',v),eq('gift',1)],ops=[mv(w_,None),mv('axe','troll_room'),mv(T_,None),setf('troll_flag'),setf('given',False)],p=29)
        rule('@tick',s_+f' and, being for the moment sated, throws it back. Fortunately, the troll has poor control, and the {WNAME[w_]} falls to the floor. He does not look pleased.',when=[eq('given',WNAME[w_]),eq('how',v)],ops=[setf('given',False),setf('troll_angry')],p=28)
    rule(v,"You don't have the {name}.",'*',p=-1,context='*',free=True)
pick('hello',["Hello.","Good day.","Nice weather we've been having lately.","Goodbye."],'@none')
for v_ in ('give','drop','throw','put','wave','turn off'): rule(v_,"You don't have that!",'@absent',p=9,free=True)
rule('throw',"(at the you)\nYou don't have that!",'@absent',p=10,free=True,context='@none')
ACTORS=('troll','cyclops','thief')
rule('hello','It\'s a well known fact that only schizophrenics say "Hello" to a {name}.','*',p=-1)
for a_ in ACTORS: rule('hello','The {name} bows his head to you in greeting.',a_)
pick('jump',['Very good. Now you can go to the second grade.','Are you enjoying yourself?','Wheeeeeeeeee!!!!!','Do you expect me to applaud?'],'@none')
HUM=[" doesn't seem to work."," isn't notably helpful.",' has no effect.']
for v_,t_ in (('kick','Kicking the '),('push','Pushing the '),('rub','Fiddling with the '),('wave','Waving the '),('raise','Playing in this way with the '),('lower','Playing in this way with the ')): pick(v_,[t_+'{name}'+h_ for h_ in HUM],'*',p=-1)
rule('listen','The {name} makes no sound.','*',p=-1); rule('smell','It smells like a {name}.','*',p=-1)
save('fight')
# ---- the skeleton and the cyclops
TREASURES={low(n):(int(T[n].get('VALUE',0)),int(T[n].get('TVALUE',0))) for n in OBJ if int(T[n].get('TVALUE',0))>0}
GHOST='A ghost appears in the room and is appalled at your desecration of the remains of a fellow adventurer. He casts a curse on your valuables and banishes them to the Land of the Living Dead. The ghost leaves, muttering obscenities.'
for v in ('take','move','kiss','rub'): rule(v,GHOST,'bones',ops=[setf('cursed')],p=8)
rule('attack',GHOST,'bones',ops=[setf('cursed')],p=9); rule('attack',GHOST,'bones',ops=[setf('cursed')],p=9,instrument='*')
for t_ in TREASURES:
    for place in ('player','maze_5'):
        rule('@tick','',when=[on('cursed'),isin(t_,place)],ops=[mv(t_,'land_of_living_dead')],p=88)
rule('@tick','',when=[on('cursed')],ops=[setf('cursed',False)],p=87)
PULSE='As you touch the rusty knife, your sword gives a single pulse of blinding blue light.\nTaken.'
rule('take',PULSE,'rusty_knife',[isin('sword','player'),has('rusty_knife','fresh',True)],[mv('rusty_knife','player'),chg('rusty_knife','fresh',True,False)],p=6)
rule('take',PULSE,'rusty_knife',[isin('sword','player'),notin('rusty_knife','player')],[mv('rusty_knife','player')],p=5)
SLIT='As the knife approaches its victim, your mind is submerged by an overmastering will. Slowly, your hand turns, until the rusty blade is an inch from your neck. The knife seems to sing as it savagely slits your throat.'
rule('attack',SLIT,'*',ops=[mv('rusty_knife',None),setf('dying')],p=20,instrument='rusty_knife',instrument_any=True)
for a_ in ('bag_of_coins',):
    rule('open',"The coins are safely inside; there's no need to do that.",a_,p=6); rule('close',"The coins are safely inside; there's no need to do that.",a_,p=6)
    rule('examine','There are lots of coins in there.',a_,p=6)
    rule('put',"Don't be silly. It wouldn't be a {said_context} anymore.",'*',p=14,context=a_)
CY='This room has an exit on the northwest, and a staircase leading up.\n'
here=dict(location='cyclops_room')
rule('@room',CY+'The east wall, previously solid, now has a cyclops-sized opening in it.','eye',[on('magic_flag')],p=5,**here)
rule('@room',CY+'The cyclops is sleeping blissfully at the foot of the stairs.','eye',[on('cyclops_flag')],p=4,**here)
rule('@room',CY+'The cyclops, having eaten the hot peppers, appears to be gasping. His enflamed tongue protrudes from his man-sized mouth.','eye',[on('fed')],p=3,**here)
rule('@room',CY+"The cyclops is standing in the corner, eyeing you closely. I don't think he likes you very much. He looks extremely hungry, even for a cyclops.",'eye',[FL('wrath','gte',1)],p=2,**here)
rule('@room',CY+'A cyclops, who looks prepared to eat horses (much less mere adventurers), blocks the staircase. From his state of health, and the bloodstains on the walls, you gather that he is not very friendly, though he likes people.','eye',**here)
rule('odysseus',"The cyclops, hearing the name of his father's deadly nemesis, flees the room by knocking down the wall on the east of the room.",'@none',[off('cyclops_flag')],[setf('cyclops_flag'),setf('magic_flag'),mv('cyclops',None)],p=1,**here)
rule('odysseus',"Wasn't he a sailor?",'@none')
awk=[on('cyclops_flag')]; angry=setf('hungry')
rule('talk',"No use talking to him. He's fast asleep.",'cyclops',awk,p=2)
rule('talk','The {name} pauses for a moment, perhaps thinking that you should reread the manual.','cyclops',p=1); rule('talk',"You can't talk to the {name}!",'*',p=-1,free=True)
rule('examine','The cyclops is sleeping like a baby, albeit a very ugly one.','cyclops',awk,p=9); rule('examine','A hungry cyclops is standing at the foot of the stairs.','cyclops',p=8)
WAKE='The cyclops yawns and stares at the thing that woke him up.'; SHRUG='The cyclops shrugs but otherwise ignores your pitiful attempt.'
for extra,q in ((dict(instrument='*',instrument_any=True),19),):
    rule('attack',WAKE,'cyclops',awk,[setf('cyclops_flag',False),setf('fed',False)],p=q,**extra); rule('attack',SHRUG,'cyclops',(),[angry],p=q-1,**extra)
for w_,q in (('sword',14),('knife',12),('axe',10)):
    rule('attack',f'(with the {WNAME[w_]})\n'+WAKE,'cyclops',[*awk,isin(w_,'player')],[setf('cyclops_flag',False),setf('fed',False)],p=q+1)
    rule('attack',f'(with the {WNAME[w_]})\n'+SHRUG,'cyclops',[isin(w_,'player')],[angry],p=q)
rule('wake',WAKE,'cyclops',awk,[setf('cyclops_flag',False),setf('fed',False)],p=2)
rule('throw',SHRUG,'*',[isin('@target','player'),off('cyclops_flag')],[mv('*','@anchor'),angry],p=9,context='cyclops')
rule('take',"The cyclops doesn't take kindly to being grabbed.",'cyclops',[off('cyclops_flag')],p=6)
rule('listen','You can hear his stomach rumbling.','cyclops',p=2)
mine=isin('@target','player')
rule('give','The cyclops is not so stupid as to eat THAT!','*',[off('cyclops_flag')],p=9,context='cyclops')
rule('give','The cyclops may be hungry, but there is a limit.','garlic',[off('cyclops_flag')],p=10,context='cyclops')
MMM='The cyclops says "Mmm Mmm. I love hot peppers! But oh, could I use a drink. Perhaps I could drink the blood of that thing." From the gleam in his eye, it could be surmised that you are "that thing".'
rule('give',MMM,'lunch',[off('cyclops_flag'),off('fed'),FL('wrath','gte',1)],[mv('lunch',None),setf('fed'),angry],p=12,context='cyclops')
rule('give',MMM,'lunch',[off('cyclops_flag'),off('fed')],[mv('lunch',None),setf('fed'),setf('wrath',1),angry],p=11,context='cyclops')
YAWN="The cyclops takes the bottle, checks that it's open, and drinks the water. A moment later, he lets out a yawn that nearly blows you over, and then falls fast asleep (what did you put in that drink, anyway?)."
for w_ in ('water','bottle'):
    rule('give',YAWN,w_,[off('cyclops_flag'),on('fed'),isin('water','bottle')],[mv('water',None),mv('bottle','@anchor'),setf('cyclops_flag')],p=15,context='cyclops')
    rule('give','The cyclops apparently is not thirsty and refuses your generous offer.',w_,[off('cyclops_flag'),isin('water','bottle')],p=14,context='cyclops')
with_him=[isin('player','cyclops_room'),off('cyclops_flag'),off('dying'),off('dead')]
rule('@tick','',when=[notin('player','cyclops_room')],ops=[setf('hungry',False)],p=7)
rule('@tick','',when=[*with_him,FL('wrath','gte',1)],ops=[setf('hungry')],p=7)
rule('@tick',"The cyclops, tired of all of your games and trickery, grabs you firmly. As he licks his chops, he says \"Mmm. Just like Mom used to make 'em.\" It's nice to be appreciated.",when=[*with_him,on('hungry'),FL('wrath','gte',6)],ops=[setf('dying'),setf('hungry',False)],p=6)
MAD=['The cyclops seems somewhat agitated.','The cyclops appears to be getting more agitated.','The cyclops is moving about the room, looking for something.',"The cyclops was looking for salt and pepper. No doubt they are condiments for his upcoming snack.",'The cyclops is moving toward you in an unfriendly manner.','You have two choices: 1. Leave  2. Become dinner.']
for i,t in enumerate(MAD):
    rule('@tick',t,when=[*with_him,on('hungry'),eq('wrath',i)],ops=[add('wrath',1),setf('hungry',False)],p=5-0)
save('maze')
exec((S/'thief.py').read_text())
exec((S/'dam.py').read_text())
exec((S/'mine.py').read_text())
exec((S/'river.py').read_text())
# ---- score and common talk
rule('@tick','',ops=[{'type':'FLAG','flag':'moves','add':1},{'type':'FLAG','flag':'quip','roll':60}],p=-90)
for thing,(worth,_) in ((k_,v_) for k_,v_ in TREASURES.items() if v_[0]):
    rule('@tick','',when=[isin(thing,'player'),off(f'took_{thing}')],ops=[setf(f'took_{thing}'),{'type':'FLAG','flag':'score','add':worth}],p=80)
for t_,(_,w_) in TREASURES.items():
    rule('@tick','',when=[isin(t_,'trophy_case'),off(f'cased_{t_}')],ops=[setf(f'cased_{t_}'),{'type':'FLAG','flag':'score','add':w_}],p=80)
    rule('@tick','',when=[notin(t_,'trophy_case'),on(f'cased_{t_}')],ops=[setf(f'cased_{t_}',False),{'type':'FLAG','flag':'score','add':-w_}],p=80)
for room in [r for r in ROOMS if 'VALUE' in T[r]]:
    rule('@tick','',when=[isin('player',low(room)),off(f'been_{low(room)}')],ops=[setf(f'been_{low(room)}'),{'type':'FLAG','flag':'score','add':int(T[room]['VALUE'])}],p=80)
for least,rank in ((0,'Beginner'),(26,'Amateur Adventurer'),(51,'Novice Adventurer'),(101,'Junior Adventurer'),(201,'Adventurer'),(301,'Master'),(331,'Wizard'),(350,'Master Adventurer')):
    rule('score','Your score is {flag:score} (total of 350 points), in {flag:moves} moves.\nThis gives you the rank of '+rank+'.','@none',[{'type':'flag_compare','flag':'score','op':'gte','value':least}],p=least,free=True)
for v_ in 'examine take open close read move turn_on turn_off attack listen push kick rub climb eat look_under unlock lock wake smell raise lower wave talk hello'.split(): rule(v_.replace('_',' '),"It's too dark to see!",'@absent',[DARK],p=30,free=True)
rule('open','Opened.','trophy_case',[off('case_open')],[setf('case_open')],p=9)
rule('examine','The lamp is on.','lamp',[has('lamp','light',True)],p=9); rule('examine','The lamp is turned off.','lamp',p=8)
rule('close','Closed.','trophy_case',[on('case_open')],[setf('case_open',False)],p=9); rule('close','It is already closed.','trophy_case',p=8)
rule('put',"The trophy case isn't open.",'*',[off('case_open')],p=9,context='trophy_case')
for t_ in [o['entity_id'] for o in objs if o['components']['takeable']]: rule('take',"You can't reach something that's inside a closed container.",t_,[isin(t_,'trophy_case'),off('case_open')],p=12)
rule('kiss',"I'd sooner kiss a pig.",'*',p=-1); rule('wake',"The {name} isn't sleeping.",'*',p=-1)
for a_ in ACTORS: rule('wake',"He's wide awake, or haven't you noticed...",a_)
rule('wait','Time passes...','@none',free=3); rule('xyzzy','A hollow voice says "Fool."','@none')
rule('eat',"I don't think that the {name} would agree with you.",'*',p=-1)
for t_,x_ in (('lunch','Thank you very much. It really hit the spot.'),('garlic',"What the heck! You won't make friends this way, but nobody around here is too friendly anyhow. Gulp!")):
    rule('eat',"You're not holding that.",t_,p=8); rule('eat','(Taken)\n'+x_,t_,[isin(t_,'sandwich_bag'),isin('sandwich_bag','@anchor')],[mv(t_,None)],p=11); rule('eat','(Taken)\n'+x_,t_,[isin(t_,'@anchor')],[mv(t_,None)],p=10)
    rule('eat',x_,t_,[{'or':[isin(t_,'player'),*({'and':[isin(t_,b_),isin(b_,'player')]} for b_ in ('sandwich_bag','large_bag','raised_basket'))]}],[mv(t_,None)],p=9)
HURL="A terrific throw! The {name} hits you squarely in the head. Normally, this wouldn't do much damage, but by incredible mischance, you fall over backwards trying to duck, and break your neck, justice being swift and merciful in the Great Underground Empire."
SMASH='The bottle hits the far wall and shatters.'
rule('throw','Thrown.','*',[isin('@target','player')],[mv('*','@anchor')],p=1,context='*')
for at_,pre_ in ((dict(context='@none'),'(at the you)\n'),(dict(context='me'),''),(dict(context='*'),None)):
    p_=2 if pre_ is None else 5
    if pre_ is not None:
        rule('throw',pre_+"You don't have that!",'*',p=2,**at_); rule('throw',pre_+HURL,'*',[isin('@target','player')],[mv('*','@anchor'),setf('dying')],p=3,**at_)
    rule('throw',(pre_ or '')+SMASH,'bottle',[isin('bottle','player')],[mv('bottle',None)],p=p_,**at_)
    rule('throw',(pre_ or '')+SMASH+'\nThe water spills to the floor and evaporates.','bottle',[isin('bottle','player'),isin('water','bottle')],[mv('water',None),mv('bottle',None)],p=p_+1,**at_)
exec((S/'words.py').read_text())
VERBS={'go':['walk','run','enter'],'look':['l','stare','gaze','look around','look up','look down'],'inventory':['i'],'take':['get','carry','hold','pick up','grab','catch','remove'],'drop':['put down','leave'],'put':['insert','place','stuff','apply'],'open':['open up'],'close':[],'read':['skim','read from'],'examine':['x','describe','look at','what','whats','what is'],'move':[],'climb':[],'jump':['leap','dive','skip','hop'],'count':[],'listen':['listen to','listen for'],'look under':[],'score':[],'wait':['z'],'xyzzy':['plugh'],'eat':['bite','taste','consume'],'attack':['kill','fight','hit','murder','slay','strike','stab','hurt','injure','dispatch'],'give':['offer','feed','donate'],'throw':['hurl','toss','chuck'],'talk':['talk to'],'hello':['hi'],'unlock':[],'lock':[],'diagnose':[],'odysseus':['ulysses'],'kiss':['smooch'],'kick':['taunt'],'push':['press','push on'],'wave':['brandish','wave at'],'raise':['lift','raise up','lift up'],'lower':[],'smell':['sniff'],'rub':['touch','feel','pat','pet'],'wake':['awake','wake up','surprise','startle'],'turn on':['switch on','light','activate'],'turn off':['put out','switch off','extinguish','douse','blow out'],'turn':['set','flip'],'tie':['fasten','attach','secure'],'untie':['unfasten','release','free','unattach','unhook'],'ring':['peal'],'pray':[],'echo':[],'plug':['glue','patch','repair','fix'],'squeeze':[],'oil':['lubricate','grease'],'burn':['incinerate','ignite','burn down'],'break':['destroy','damage','smash','block','break down','destroy down','poke','puncture'],'exorcise':['banish','cast'],'drink':['imbibe','swallow'],'fill':[],'pour':['spill'],'swim':['bathe','wade'],'cross':['ford'],'stand':['stand up'],'yell':['scream','shout'],'curse':['damn','shit','fuck'],'shake':[],'pull':['tug','yank','pull on','pull up','roll','roll up'],'inflate':['inflat','pump up','blow up','blow in'],'deflate':[],'board':['embark','get in','get into','sit in'],'disembark':['get out','get off','get up'],'launch':[],'dig':['excavate','dig in'],'wind':['wind up']}
for v_,a_ in MORE.items(): VERBS.setdefault(v_,[]).extend(x_ for x_ in a_ if x_ not in VERBS[v_])
for v_,w_ in (('put','in'),('give','to'),('tie','to')): rule(v_,f'What do you want to {v_} the {{said_target}} {w_}?','*',p=-20,free=True,context='@none')
rule('climb',"You can't go that way.",'@none',p=-9)
silent={r_['clique']['verb'] for r_ in rules if r_['clique'].get('target','@none')=='@none'}
for v_ in VERBS:
    if v_ not in silent: rule(v_,'What do you want to {said}'+(' to' if v_=='listen' else '')+'?','@none',p=-20,free=True)
save('talk')
NO="You can't do that."
ENGLISH={'error_output.'+k:v for k,v in {
 **dict.fromkeys('wrong_target wrong_context not_now parser_error no_action already_open text_closed text_rejected blocked operator_failed transform_component_missing not_a_number combine_inputs_missing unknown_operator unhandled_operator needs_context condition requires_item forbids_item requires_flag forbids_flag not_portable entity_not_found entity_not_in_container container_not_found teleport_entity_not_found teleport_anchor_not_found'.split(),NO),
 'needs_target':'What do you want to {verb}?','riddle':'{question}','riddle_rejected':'{question}','no_repository':'Games cannot be saved here.','save_failed':'The game could not be saved: {reason}','load_failed':'The game could not be restored: {reason}','save_incompatible':'That game was saved with another version of the world.','invalid_protagonist':'There is nobody called {name}.','nothing_to_move':"There's nothing here you can take.",'ambiguous':'Which do you mean: {candidates}?',
 'nothing_to_undo':'There is nothing to undo.','no_hint':'There is no hint for this moment.','no_saves':'There are no saved games.','saves_unreadable':'The saved games cannot be read.','invalid_slot':'There is no such slot.','missing_slot':'There is no game in slot {slot}.'}.items()}
ENGLISH.update({'system_message.'+k:v for k,v in {'game_saved':'Ok. (Slot {slot}.)','game_loaded':'Ok. (Slot {slot}.)','turn_undone':'Undone: "{command}".','save_slot':'Slot {slot}: {episode_name}, turn {turn_number} ({date}).','save_slot_outdated':'Slot {slot}: made with another version of the world; it cannot be restored.','protagonist_switched':'You are now {name}.','party_active':'You are {name}, in {location_name}.','party_member':'{name} is in {location_name}.','protagonists_listed':'Party: {names}.\n{places}','passage_opened':'Opened.','progress':'You have been in {visited} of {total} places.'}.items()})
w('shared/vocabulary.yaml',{'language':'en','verbs':VERBS,'stopwords':['the','a','an'],'prepositions':{'instrument':['with','using'],'recipient':['in','into','inside','on','onto','to','at','from','out of']},'speech_markers':[],'speech_verbs':[],'movement_verbs':['go','climb'],'carried_first_verbs':['give','drop','put','throw'],'system_commands':{'wait':[],'inventory':[],'group':[],'switch':[],'hint':[],'save':['save'],'load':['restore','load'],'saves':['saves'],'quit':['quit','q'],'undo':['undo']},'conjunctions':['and',','],'except_words':['but','except'],'pronouns':['it','them','him','her'],'repeat_words':['again','g'],'order_separators':['then','.'],'all_words':['all','everything'],
 'directions':{'land':[],'north':['n'],'south':['s'],'east':['e'],'west':['w'],'ne':['northeast'],'nw':['northwest'],'se':['southeast'],'sw':['southwest'],'up':['u','climb up','go up','walk up'],'down':['d','climb down','go down','walk down'],'in':['enter'],'out':['exit','leave']},
 'messages':{'system_message.undo_offered':'(Type {undo} to go back one turn.)','system_message.farewell':'Goodbye.','error_output.no_room':"There's no room.",'error_output.not_in_scope':"You can't see any {phrase} here!",'error_output.unknown_verb':'I don\'t know the word "{phrase}".','error_output.empty':'I beg your pardon?','error_output.needs_instrument':'What do you want to {verb} the {target} with?','error_output.wrong_instrument':"You don't have the {instrument}.",'error_output.too_heavy':'Your load is too heavy.','error_output.inside_itself':'How can you do that?',**ENGLISH}})
print(len(rooms),'rooms',len(ways),'exits',len(objs),'things',len(rules),'rules')

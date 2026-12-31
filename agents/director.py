"""Direct one scene from a screenplay or revise a versioned storyboard."""
import argparse
import json
import math
import re
from pathlib import Path

from cinematography import compose, restyle
from geometry_qa import inspect
from scene_assets import assemble
from acting import GESTURES, REACTIONS, infer_reaction
from resource_monitor import probe, apply_budget, TIERS
from rhythm import schedule, apply_timing, MODES
from set_pieces import CUES
from film_methods import retrieve
from silent_blocking import interpret,prepare,stage_pair
from stage_reading import QUOTED, stage, units, parse, clean_cast_text, link_actions
from storyboard import require, xyz
from styles import affirmative, choose, cues as style_cues

# (motivation, proposed audience read, duration in seconds)
BEATS={
    'establish':('交代空间','让观众先辨认人物与边界',1.5),
    'approach':('缩短距离','先交代走向，再读被接近者的位置',1.8),
    'notice':('辨认对方','先给两人的距离，保留回应',1.8),
    'turn':('回应变化','先留半拍，再把注意力交给回头的人',1.4),
    'look':('寻找视线落点','留出视线方向，跟随谁先注意到变化',1.3),
    'hold':('延迟回答','保留两侧距离或空位，让停顿结束这一拍',1.7),
    'hide':('保留信息','先观察旁人的视线，延迟说明原因',1.55),
}
LAYOUT_CUES={'platform':('站台','车站','月台'),'cafe':('咖啡馆','咖啡店','咖啡厅'),
             'meeting':('会议室','董事会','长桌')}
LAYOUT_CUES.update(CUES)
PACE=dict(action=.74,poetic=1.27,fanhua=1.1,suspense=1.14)


def infer_cast(script):
    pair=re.search(r'(?:^|[，。！\s])([\u4e00-\u9fff]{1,3}?)(?:和|与)([\u4e00-\u9fff]{1,3}?)(?:拥抱|相拥|搀扶|告别)',script)
    if pair: return list(pair.groups())
    pair=re.search(r'(?:^|[，。！\s])([\u4e00-\u9fff]{1,3}?)[和与]([\u4e00-\u9fff]{1,3}?)(?:两人)?(?:没有|并未|未|拒绝)?(?:握手|握了握手)',script)
    if pair: return list(pair.groups())
    group=re.search(r'([\u4e00-\u9fff]{1,3})、([\u4e00-\u9fff]{1,3})[和与、]([\u4e00-\u9fff]{1,3}?)三人',script)
    if group: return list(group.groups())
    names=[]
    for part in re.split(r'[\s，。！？、；：,:]+',script):
        part=re.sub(r'(?:并没有|没有|不再|并未|并不|没|未|不)(?=回头|逃跑|转身|走近|靠近|看向|转头|抬手|举手|伸手|按住|捂住|举起|伸出|抬起)', '', part)
        m=re.match(r'([\u4e00-\u9fff]{1,3}?)(?=打断|抢话|插话|抱住|搀扶|扶住|把|递给|在身后|在一旁|回答|后退|握手|仍举着|举起|还没放下|尚未放下|仍未放下|沉默|静默|停了|停留|等了|停顿|绷紧|独自|从|向|走近|迟了|犹豫|迟疑|认真听|侧耳|倾听|松了|点头|警觉|转头|回头|看向|望向|隐瞒|跟着|站在|说|问|走进|停下|抬头|抬手|举手|伸手|捂住|按住|抬起|举起)',part)
        if m and m[1] not in ('他','她','看','望','回头','转头','转身','两人','三人','谁也','没有','再','只','才','都','随后','忽然','对方','正在','在'):
            names.append(m[1])
        other=re.search(r'(?:递给|交给|抱住|搀扶|扶住|打断)(?:了)?([\u4e00-\u9fff]{1,3})$',part)
        if other and other[1] not in ('他','她','对方'): names.append(other[1])
        m=re.search(r'(?:认出|看向|望向)(?:了)?(?:多年未见的)?([\u4e00-\u9fff]{2,3}|[甲乙丙丁])$',part)
        if m and not re.search(r'的|空椅|窗|门|边|对方|远处|前方|左侧|右侧',m[1]): names.append(m[1])
    names=list(dict.fromkeys(names))
    count=3 if '三人' in script else 2 if re.search('两人|二人|重逢|对方|相认',script) else 1
    return names+[f'role{i+1}' for i in range(len(names),count)]


def infer_beat(source,cast):
    text=affirmative(source)
    action=next((key for key,pattern in [
        ('turn','回头|转头|转身'),('notice','认出|相认|重逢'),('hide','隐瞒|掩饰|秘密'),
        ('look','望向|看向|凝望'),('approach','走近|靠近'),('hold','停顿|沉默|等待|隔着|没有靠近|没有回答')
    ] if re.search(pattern,text)),'establish')
    names=sorted([n for n in cast if n in source],key=source.index)
    lead=names[0] if names else cast[0]
    target=None
    look=re.search('(?:看向|望向|凝望)([^，。！？]+)',text)
    if look:
        target=next((n for n in cast if n in look[1]),None)
        observers=[n for n in cast if n in text[:look.start()]]
        if observers: lead=max(observers,key=lambda n:text[:look.start()].rfind(n))
    if not target and action in ('turn','notice') and len(cast)>1:
        target=next(n for n in (names+cast) if n!=lead)
    if names and action=='hide' and look and lead!=names[0]:
        action='look'
    return dict(source=source,actor=lead,action=action,target=target)


def direct(script,brief=None,style='auto',device='CPU'):
    brief=brief or {}
    require(bool(script.strip()),'Empty script')
    require(set(brief)<={'title','genre','layout','objective','obstacle','subtext','cast','beats','extras','style','fps','positions','rhythm','methods','pronouns'},
            'Unknown brief field')
    mode=brief.get('rhythm','auto')
    require(mode in MODES,'Unknown rhythm')
    methods=brief.get('methods',True)
    require(type(methods) is bool,'methods must be true or false')
    action_text=stage(script)
    cast=brief['cast'] if 'cast' in brief else infer_cast(clean_cast_text(script))
    require(isinstance(cast,list) and 1<=len(cast)<=3 and all(isinstance(n,str) and n.strip() for n in cast)
            and len(set(cast))==len(cast),'Provide one to three unique cast names or an authored storyboard')
    genre=brief.get('genre','')
    layout_hits=[k for k,terms in LAYOUT_CUES.items() if any(t in action_text for t in terms)]
    if 'meeting' in layout_hits and '会议室' not in script and len(layout_hits)>1:
        layout_hits.remove('meeting')
    if 'restaurant' in layout_hits and '餐桌' in script and len(layout_hits)>1 and not any(
            term in script for term in ('餐厅','餐馆','饭店','饭馆')):
        layout_hits.remove('restaurant')
    require(len(layout_hits)<=1 or 'layout' in brief,'Split scenes or specify the intended layout')
    layout=brief.get('layout',next(iter(layout_hits),'hall'))
    assets=assemble(layout,brief.get('extras',[]))
    if style=='auto': style=brief.get('style','auto')
    chosen=choose(style,genre,action_text)
    fps=brief.get('fps',15)
    require(type(fps)==int and 8<=fps<=60,'Expected fps 8–60')
    beats=brief.get('beats')
    if beats is None:
        beats=[]
        for s,linked in units(script,cast):
            beat=parse(s,cast,infer_beat)
            if linked:
                beat['hold_from']=beats[-1]['actor']
                if re.search('就|马上|立即|同时|立刻',s): beat['delay']=.07
            if QUOTED.search(s) and len(cast)>1 and beat['action']=='establish' and beats:
                beat['framing']='close'
            if beat.get('pause') and beats and infer_reaction(stage(s)) and len(cast)>1 and not beat.get('hold_from'):
                beat['framing']='close'
            beats.append(beat)
    require(isinstance(beats,list) and beats,'Empty beats')
    beats=[dict(b) for b in beats]
    warnings=interpret(beats,cast,brief.get('pronouns',{}),'beats' in brief)
    positions={1:[[-.72,.24,0]],2:[[-.96,.12,0],[1.12,.48,0]],
               3:[[-1.47,.16,0],[0,.91,0],[1.43,.2,0]]}[len(cast)]
    if layout=='home' and len(cast)==1 and '窗边' in script:
        positions[0]=[-3.2,3.03,0]
    if layout=='cafe' and len(cast)==1 and '窗边' in script:
        positions[0]=[.21,3.06,0]
    if len(cast)==2 and any(b.get('handshake') for b in beats) and not brief.get('positions'):
        positions=[[-.41,.2,0],[.41,.2,0]]
    for name,point in brief.get('positions',{}).items():
        require(name in cast,'Unknown placement actor')
        xyz(point,'Placement for '+name)
        positions[cast.index(name)]=point
    actors={n:dict(id=n,position=p,yaw=135 if p[0]<0 else 211,height=[1.72,1.785,1.67][i],
                   gray=[.45,.18,.64][i],hair=['bun','short','short'][i],wardrobe='coat',
                   attention=[],blinks=[],facing=[],performance='natural',phase=i*1.73,gestures={}) for i,(n,p) in enumerate(zip(cast,positions))}
    if len(cast)==2 and any(b.get('handshake') for b in beats):
        for name,other in ((cast[0],cast[1]),(cast[1],cast[0])):
            x,y,_=actors[name]['position']
            u,v,_=actors[other]['position']
            actors[name]['yaw']=math.degrees(math.atan2(u-x,v-y))
    prepare(actors,beats,brief.get('positions'))
    shots=[]
    decisions=[]
    frame=1
    cursor=0
    pending_positions={n:a['position'][:] for n,a in actors.items()}
    for i,b in enumerate(beats):
        require(set(b)<={'source','actor','target','action','intent','reveal','seconds','framing','approach','delay','destination','cut','focus','include_point','gesture','hand','reaction','amount','listener','pause','hold_from','handshake','other_hand','interaction','partner','object','interrupt','subtext_note','tail','listener_lag','camera_timing','rhythm','prompt_zh','prompt_en'},
                'Unknown beat field')
        source=b['source']
        visible=stage(source)
        if b.get('handshake'):
            require('pause' not in b, 'Split the pause and handshake into separate beats')
            require(b['handshake'] in cast and b['handshake']!=b['actor'],'Invalid handshake partner')
        if b.get('hold_from') and 'delay' not in b and b['action']=='turn' and re.search('就|马上|立即',visible):
            b=dict(b,delay=.07)
        if (b.get('hold_from') or b.get('handshake')) and 'framing' not in b: b=dict(b,framing='group')
        start=script.find(source,cursor)
        require(source.strip() and start>=0,'Beat evidence missing or out of order: '+source)
        cursor=start+len(source)
        action=b['action']
        actor=b['actor']
        require(action in BEATS and actor in actors,'Unknown action or actor')
        target=b.get('target')
        if target is None and '空椅' in visible and layout=='cafe' and action=='look':
            seats=[x['position'] for x in assets if x['group'].startswith('bistro') and '.chairback.' in x['id']]
            origin=actors[actor]['position']
            side=-1 if '左' in source else 1
            target=min((v for v in seats if (v[0]-origin[0])*side>0),key=lambda v:math.dist(v,origin),default=None)
        require(target is None or isinstance(target,list) or (target in actors and target!=actor),'Invalid target')
        intent,reveal,duration=BEATS[action]
        react=b.get('reaction') if 'beats' in brief or 'reaction' in b else infer_reaction(visible)
        listener=b.get('listener',actor)
        if react and 'beats' not in brief and b.get('rhythm',mode)!='off':
            # Only reassign an explicit named subject in the responding clause.
            for clause in re.split('[，。！？；]',visible):
                if infer_reaction(clause)==react:
                    names=[n for n in cast if clause.strip().startswith(n)]
                    if len(names)==1: listener=names[0]
                    break
        gesture=b.get('gesture')
        if 'gesture' not in b and 'beats' not in brief:
            words=re.sub(r'(?:没有|并未|没|不|未|别|不要)(?:再|敢|能|去)?(?:举手|抬手|伸手|捂住|按住|抬起[左右]?手|举起[左右]?手|伸出[左右]?手|示意停|制止)[^，。！？]*', '',visible)
            gesture=next((k for k,pattern in [('stop','示意停|示意别|制止'),('chest','捂住胸口|按住胸口'),
                         ('offer','伸出手|伸手'),('raise','举手|举起[左右]?手|抬起[左右]?手|抬手')] if re.search(pattern,words)),None)
        walk='destination' in b or b.get('approach',action=='approach' or bool(re.search('走近|靠近',affirmative(visible))))
        length,timing=schedule(dict(b,target=target,listener=listener),fps,chosen,duration*PACE.get(chosen,1.),
                               b.get('rhythm',mode),react,gesture,walk)
        if timing and gesture and not react and not walk and target is None and 'seconds' not in b and i+1<len(beats):
            following=beats[i+1]
            if following.get('hold_from')==actor and re.search('马上|立即|立刻|同时',stage(following['source'])):
                length=max(round(fps*.74),timing['cues']['gesture']+1)
                timing.update(settle=length-1,move_end=0 if timing['camera']=='still' else length-1,tail_frames=0)
                timing['cues']['gesture']=length-1
        end=frame+length-1
        cues=timing['cues'] if timing else {}
        framing=b.get('framing','wide' if i==0 else 'close' if action in ('turn','look','hide') else 'group')
        require(framing in ('wide','group','close'),'Unknown framing')
        if len(cast)>2 and i==len(beats)-1 and target in cast and 'framing' not in b:
            framing='group'
        subjects=[actor] if framing=='close' else cast[:]
        shot=dict(id=f'R{i+1:02}',start=frame,end=end,subjects=subjects,lead=actor,
                  intent=b.get('intent',intent),framing=framing,loc=[[0,-6,1.5]]*2,aim=[[0,0,1.4]]*2,
                  checks=[],safe_margin=.1)
        apply_timing(shot,timing)
        if len(cast)>1: shot['axis']=[cast[0],cast[-1]]
        if 'focus' in b:
            require(b['focus'] in subjects,'Focus actor must be on screen')
            shot['focus_actor']=b['focus']
        if 'include_point' in b:
            xyz(b['include_point'],'include_point')
            shot['include_point']=b['include_point']
        who=actors[actor]
        if react:
            require(react in REACTIONS and listener in actors,'Unknown reaction or listener')
            actors[listener].setdefault('reactions',[]).append(
                dict(kind=react,start=frame+cues.get('reaction_start',0),
                     end=frame+cues.get('reaction_end',end-frame),amount=b.get('amount',1)))
            if listener!=actor and 'framing' not in b:
                framing=shot['framing']='group'
                shot['subjects']=cast[:]
        for key in ('prompt_zh','prompt_en'):
            if key in b: shot[key]=b[key]
        if gesture:
            hand=b.get('hand','L' if '左手' in visible else 'R')
            require(hand in ('L','R') and gesture in GESTURES,'Unknown hand or gesture')
            who['gestures'].setdefault(hand,[]).append(dict(kind=gesture,start=frame+cues.get('gesture_start',0),end=frame+timing['settle'] if timing else end))
            peak=frame+cues['gesture'] if timing else (frame+end)//2
            shot.setdefault('key_frames',[peak])
            shot['checks'].append(dict(type='gesture',hand=hand,kind=gesture,actor=actor,frame=peak))
            if action=='establish' and 'intent' not in b:
                shot['intent']={'raise':'读清举手','chest':'看清手与胸口的关系',
                                'stop':'让停下的手势可读','offer':'保留手伸出的方向'}[gesture]
                reveal='动作达到最大幅度后，再看人物反应'
            if 'framing' not in b and shot['framing']=='close':
                framing=shot['framing']='group'
        p=pending_positions[actor]
        explicit='destination' in b
        if walk:
            origin=p
            if explicit:
                xyz(b['destination'],'destination')
                p=b['destination']
            elif frame==1 and actor not in brief.get('positions',{}):
                origin=[p[0]+(-.98 if p[0]<=0 else .98),p[1]-.22,0]
            else:
                partner=target if isinstance(target,str) else next((n for n in cast if n!=actor),None)
                goal=pending_positions[partner] if partner else [0,p[1]-.6,0]
                fraction=min(.4,.7/max(.01,math.dist(goal,p)))
                p=[v+fraction*(g-v) for v,g in zip(p,goal)]
            path=who.setdefault('path',[])
            if not path and frame>1: path.append(dict(frame=1,position=origin))
            path.extend([dict(frame=frame+cues.get('walk_start',0),position=origin),dict(frame=frame+cues.get('arrival',round((end-frame)*.75)),position=p)])
            pending_positions[actor]=p
            shot['checks'].append(dict(type='at_position',actor=actor,frame=end,target=p))
        if target is not None:
            point=pending_positions[target] if isinstance(target,str) else target
            require(len(point)==3 and all(math.isfinite(v) for v in point),'Invalid target point')
            shot['look_side']=1 if point[0]>p[0] else -1
            delay=b.get('delay',.34 if action=='turn' else .09)
            begin=frame+cues.get('look',round(fps*delay))
            turn=cues['gaze_set']-cues['look'] if timing else min(round(.38*fps),end-begin)
            require(turn>0,'No time for turn')
            if who['attention']: who['attention'][-1]['end']=begin-1
            who['attention'].append(dict(start=begin,end=end,target=target,turn_frames=turn))
            if timing: who['attention'][-1]['lead_eyes']=True
            old=who['facing'][-1]['yaw'] if who['facing'] else who['yaw']
            yaw=math.degrees(math.atan2(point[0]-p[0],point[1]-p[1]))
            yaw=old+((yaw-old+180)%360-180)*.75
            who['facing']+=[dict(frame=begin+(min(turn-1,round(.11*fps)) if timing else 0),yaw=old),dict(frame=begin+turn,yaw=yaw)]
            who['blinks'].append(max(frame,begin-round(.12*fps)) if timing else begin)
            shot['checks'].append(dict(type='attention',actor=actor,frame=end,target=target))
        elif not shot['checks']:
            shot['checks'].append(dict(type='at_position',actor=actor,frame=end,target=p))
        shot['beat']=dict(source=source,actor=actor,action=action,target=target,
                          gesture=gesture,reaction=react,listener=listener if react else None)
        for key in ('interaction','partner','object','interrupt'):
            if key in b: shot['beat'][key]=b[key]
        if b.get('interaction'):
            shot['intent']={'support':'支撑与回应','handoff':'交接与接收','embrace':'接近与松开'}[b['interaction']]
        if b.get('interrupt'): shot['intent']='注意力转向打断者，保留被打断者反应'
        shots.append(shot)
        match=retrieve(visible,shot,chosen,methods and b.get('rhythm',mode)!='off')
        decisions.append(dict(shot=shot['id'],source=source,span=[start,cursor],actor=actor,target=target,
                              action=action,gesture=gesture,reaction=react,listener=listener if react else None,intent=shot['intent'],reveal=b.get('reveal',reveal),
                              cut=b.get('cut','建立空间' if i==0 else '交接视线' if target is not None else '检查人物距离'),
                              framing=framing,frames=[frame,end],style_references=match['default_style'],
                              candidates=[dict(reference=row['reference'],matches=row['matched'])
                                          for row in match['results']]))
        frame=end+1
    for a in actors.values():
        if a['attention']: a['attention'][-1]['end']=frame-1
    plan=dict(version=1,title=brief.get('title',script[:22]),script=script,fps=fps,genre=genre,style=chosen,
              resolution=[768,324],actors=list(actors.values()),shots=shots,assets=assets,layout=layout,
              lights=[dict(position=[0,-2,4],target=[0,0,1],energy=400)],render_samples=10,device=device)
    notes=dict(layout=layout,cast=cast,style=chosen,style_basis='explicit' if style!='auto' else
               'genre' if style_cues(genre) else 'script' if style_cues(script) else 'fallback',
               cues=style_cues(script),interpretation={k:brief.get(k) for k in ('objective','obstacle','subtext')},
               decisions=decisions,beat_source='brief' if 'beats' in brief else 'literal',
               review=['核对角色、场次、语义和视线落点。method 为已执行的设计推断，其他候选仅供核读，镜头意图属于导演推断。'])
    for s in shots:
        if s['framing']=='group' and len(cast)==1:
            a=actors[s['lead']]
            previous=[e for e in a['attention'] if e['start']<=s['end']]
            if 'include_point' not in s and previous and isinstance(previous[-1]['target'],list):
                s['include_point']=previous[-1]['target']
                s['look_side']=1 if previous[-1]['target'][0]>a['position'][0] else -1
    link_actions(plan,notes,beats)
    notes['review'].extend(warnings)
    for s,b,d in zip(shots,beats,decisions):
        if b.get('interaction'): stage_pair(plan,s,b)
        if b.get('interrupt'): d['interrupted']=b['interrupt']
        if b.get('subtext_note'): d['interpretation']=b['subtext_note']
    result=compose(plan,chosen)
    notes['assets']={a['group']:a['priority'] for a in assets}
    notes['uncovered']=[]
    consumed=0
    for row,shot in zip(decisions,result['shots']):
        if 'method' in shot: row['method']=shot['method']
        a,b=row['span']
        if script[consumed:a].strip(' ，、。！？；\n\t'):
            notes['uncovered'].append([consumed,a])
        consumed=b
        if 'timing' in shot:
            row['timing']=shot['timing']
        row['cinematography']=dict(lens=shot['lens'],aperture=shot['fstop'],
                                   travel_m=0. if shot.get('timing',{}).get('camera')=='still' else round(math.dist(*shot['loc']),3),
                                   focus=shot.get('focus_actor',shot['lead']),subjects=shot['subjects'])
        if row['action'] in ('turn','look','notice') and row['target'] is None:
            notes['review'].append(row['shot']+' 未明确视线落点，需要人工核对')
    if script[consumed:].strip():
        notes['uncovered'].append([consumed,len(script)])
    return result,notes


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--brief',type=Path)
    cli.add_argument('--library',type=Path,help='Local folder with optional layout component lists')
    cli.add_argument('--style',default='auto')
    cli.add_argument('--no-methods',action='store_true',help='A/B control for text inputs')
    cli.add_argument('--rhythm',choices=MODES,help='New text plans only')
    cli.add_argument('--lock',action='append',default=[])
    cli.add_argument('--mode',choices=('preserve','suggest','recompose'),default='preserve')
    cli.add_argument('--device',choices=('auto','CPU','OPTIX'),default='auto')
    cli.add_argument('--quality',choices=('auto',*TIERS),default='auto')
    args=cli.parse_args()
    source=args.input.read_text(encoding='utf-8-sig')
    suggested=None
    resources=None
    if args.input.suffix.lower()=='.json':
        require(args.quality=='auto' and args.device=='auto','For existing plans edit device or resolution explicitly')
        require(not args.brief and not args.library and not args.rhythm and not args.no_methods,'Brief and rhythm require a text input')
        require(args.mode!='preserve' or args.style=='auto',
                'Use --mode suggest or recompose to change an existing style')
        plan,suggested,changes=restyle(json.loads(source),args.style,args.mode,args.lock)
        notes=dict(mode=args.mode,requested=args.style,style=plan['resolved_style'],changes=changes)
    else:
        require(not args.lock and args.mode=='preserve','Locks and edit modes require a storyboard')
        brief=json.loads(args.brief.read_text(encoding='utf-8-sig')) if args.brief else None
        if args.no_methods: brief=dict(brief or {},methods=False)
        if args.rhythm: brief=dict(brief or {},rhythm=args.rhythm)
        if args.library:
            brief=brief or {}
            name=brief.get('layout')
            require(name in (*LAYOUT_CUES,'hall'),'Specify the library layout in the brief')
            local=args.library/(name+'.json')
            components=json.loads(local.read_text(encoding='utf-8-sig'))
            require(isinstance(components,list),'Expected a list of components')
            brief['extras']=components+brief.get('extras',[])
        plan,notes=direct(source,brief,args.style)
        resources=apply_budget(plan,probe(args.output),args.quality,args.device)
        notes['quality']=plan['quality']
    files={'storyboard':plan,'direction':notes,'geometry':inspect(plan)}
    if any('timing' in s for s in plan['shots']):
        files['timing']=dict(fps=plan['fps'],frames=plan['shots'][-1]['end'],
            shots=[dict(id=s['id'],first=s['start'],last=s['end'],timing=s.get('timing')) for s in plan['shots']])
    elif (args.output/'timing.json').exists():
        raise ValueError('Use a fresh folder to avoid stale timing')
    if resources: files['resources']=resources
    if suggested is not None: files.update(suggestion=suggested,suggestion_geometry=inspect(suggested))
    args.output.mkdir(exist_ok=True,parents=True)
    if suggested is None and (args.output/'suggestion.json').exists():
        raise ValueError('Output contains an older proposal. Choose a fresh folder')
    for name in files:
        path=args.output/(name+'.json')
        require(path.resolve() not in (args.input.resolve(),args.brief and args.brief.resolve()),'Use a separate output directory')
    for name,data in files.items():
        (args.output/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(plan['resolved_style'],len(plan['shots']),files['geometry']['counts'])
    return int(bool(notes.get('uncovered')) or any(v['issues'] for k,v in files.items() if k.endswith('geometry')))


if __name__=='__main__':
    raise SystemExit(main())

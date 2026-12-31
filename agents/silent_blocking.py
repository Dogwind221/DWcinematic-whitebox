"""Silent blocking for explicit dialogue, static two-person contacts and object transfer."""
import math
import re
from stage_reading import stage, QUOTED
from storyboard import require
from camera_motion import vec
from performance import state_at, actor_origin


def interpret(beats,cast,aliases,authored):
    require(isinstance(aliases,dict) and all(k in ('他','她','对方') and v in cast for k,v in aliases.items()),
            'Pronouns must map to known cast names')
    flags=[]
    for i,b in enumerate(beats):
        raw=stage(b['source']).strip()
        if not authored:
            subject=re.match(r'(她|他|对方)(?!们)',raw)
            if subject:
                pr=subject[1]
                who=aliases.get(pr)
                if not who and len(cast)==1: who=cast[0]
                if not who and pr=='对方' and i and len(cast)==2:
                    who=next(n for n in cast if n!=beats[i-1]['actor'])
                if not who:
                    flags.append(f'R{i+1:02} 代词“{pr}”有歧义，需在 brief.pronouns 指定角色')
                    b['framing']='group'
                    b.update(action='hold',target=None,reaction=None,gesture=None,approach=False)
                    continue
                b['actor']=who
                if b.get('target')==who: b['target']=None
                if b['action'] in ('turn','look') and len(cast)==2 and b.get('target') is None:
                    b['target']=next(n for n in cast if n!=who)
            for pr,n in aliases.items():
                if re.search('(?:看向|望向)'+pr,raw) and n!=b['actor']: b['target']=n
            if not re.search('没有|不要|不愿|拒绝|没能|并未|假如|想象|不曾|不再|未曾|别再|不肯',raw):
                if re.search('打断|抢话|插话|抢先开口',raw):
                    prior=beats[i-1]['actor'] if i else None
                    target=next((n for n in cast if n!=b['actor'] and n in raw),prior)
                    if target and target!=b['actor']:
                        b.update(interrupt=target)
                    else: flags.append(f'R{i+1:02} 请确认打断对象')
                kind=next((k for k,r in [('embrace','拥抱|相拥|抱住'),('support','搀扶|扶住'),
                            ('handoff','递给|交给|递出')] if re.search(r,raw)),None)
                if kind and len(cast)==2 and not re.search('(?:不|没|未|别)(?:再|要)?(?:拥抱|抱住|搀扶|扶住|递给|交给|递出)',raw):
                    obj=next((w for w in ('信封','卡片','小盒','文件夹') if w in raw),None)
                    if kind!='handoff' or obj:
                        b.update(interaction=kind,partner=next(n for n in cast if n!=b['actor']),
                                 action='hold',target=None,gesture=None)
                        if obj: b['object']=obj
                    else: flags.append(f'R{i+1:02} 请确认递交物及抓持点')
                if QUOTED.search(b['source']) and re.search('却|但是|但又',raw) and re.search('绷紧|后退|攥紧|低头|避开',raw):
                    b['subtext_note']='言行可能有落差，优先呈现剧本明示的身体反应'
                    if '绷紧' in raw: b.update(reaction='tense',listener=b['actor'])
        if 'interrupt' in b:
            target=b['interrupt']
            require(target in cast and target!=b['actor'],'Invalid interruption')
            if not authored: b.update(framing='group',reaction='listen',listener=target)
            b.setdefault('framing','group')
            b.setdefault('reaction','listen')
            b.setdefault('listener',target)
            b.setdefault('listener_lag',.12)
            b.setdefault('action','hold')
        if 'interaction' in b:
            require(len(cast)==2 and b['interaction'] in ('handoff','support','embrace')
                    and b.get('partner') in cast and b['partner']!=b['actor'],'Provide two contact actors')
            require(not any(b.get(key) for key in ('handshake','hold_from','gesture','approach','pause','destination')),
                    'Separate contact from locomotion, gestures and pauses')
            b.setdefault('framing','group')
            b.setdefault('seconds',2.4)
    return flags


def prepare(actors,beats,positions):
    kinds={b['interaction'] for b in beats if 'interaction' in b}
    if not kinds: return
    require(len(kinds)==1 and not any(b.get('handshake') for b in beats),'Split contact layouts into scenes')
    kind=kinds.pop()
    a,b=actors.values()
    gap={'handoff':.88,'support':.62,'embrace':.48}[kind]
    if not positions:
        a['position'],b['position']=[-gap/2,.2,0],[gap/2,.2,0]
    for actor,other in ((a,b),(b,a)):
        x,y,_=actor['position']
        u,v,_=other['position']
        actor['yaw']=180 if kind=='support' else math.degrees(math.atan2(u-x,v-y))


def stage_pair(plan,s,b):
    kind=b['interaction']
    a,c=b['actor'],b['partner']
    require({a,c}<=set(s['subjects']),'Keep contact visible in one composition')
    people={p['id']:p for p in plan['actors']}
    start=s['start']
    end=s.get('timing',{}).get('settle',s['end'])
    require(end-start>=10,'Allow at least 11 active contact frames')
    peak=start+round((end-start)*.39)
    hold=start+round((end-start)*.68)
    mid=(peak+hold)//2
    for n in (a,c):
        require(all(math.dist(actor_origin(people[n],f),actor_origin(people[n],start))<.001 for f in range(start,end+1)),
                'Finish walking before contact')
    p=state_at(plan,mid)[0]
    x,y=[p[n]['origin'] for n in (a,c)]
    axis=(y-x).normalized()
    gap=math.dist(x,y)
    targets=[]
    def reach(n,h,point,lag=0,grip=.5):
        actor=people[n]
        require(h in ('L','R'),'Invalid contact hand')
        require(not any(e['start']<=end and e['end']>=start for channel in ('hands','gestures')
                        for e in actor.get(channel,{}).get(h,[])),'Conflicting hand assignments')
        actor.setdefault('hands',{}).setdefault(h,[]).append(dict(start=start+lag,end=end,
            target=list(point),blend=peak-start-lag,withdraw=end-hold,release=True,grip=grip))
        actor.setdefault('finger_sides',[]).append(h)
        targets.append(dict(actor=n,hand=h,point=list(point)))
    lag=max(1,round(plan['fps']*.1))
    if kind=='handoff':
        require(.66<=gap<=1.05,'Place handoff participants within reach')
        obj=b.get('object')
        require(isinstance(obj,str) and obj.strip() and not plan.get('props'),'One named transfer per scene')
        center=(x+y)*.5+vec([0,0,1.06])
        h,k=b.get('hand','R'),b.get('other_hand','R')
        offset=axis*.104
        reach(a,h,center-offset,0,.82)
        reach(c,k,center+offset,lag,.85)
        plan['props']=[dict(id=obj,shape='box',position=list(center),material='paper',bevel=.005,
            size=[.24,.065,.14] if abs(axis[0])>=abs(axis[1]) else [.065,.24,.14],
            ownership=[dict(start=1,end=mid-1,actor=a,hand=h,offset=list(offset)),
                       dict(start=mid,end=plan['shots'][-1]['end'],actor=c,hand=k,offset=list(offset*(-1)))])]
    elif kind=='support':
        require(.54<=gap<=.76 and abs(axis[0])>.9,'Support requires adjacent side-by-side blocking')
        h,k=('L','R') if axis[0]>0 else ('R','L')
        reach(a,h,p[c]['shoulder_'+k]-axis*.045+vec([0,-.16,-.16]),0,.66)
        reach(c,k,p[a]['shoulder_'+h]+axis*.08+vec([0,-.03,.06]),lag,.55)
    else:
        require(.44<=gap<=.53,'Embrace requires a close standing pair')
        for n,m,delay,height in [(a,c,0,-.06),(c,a,lag,-.25)]:
            for h,k in [('R','L'),('L','R')]:
                point=p[m]['shoulder_'+k]+vec([0,0,height])
                lateral=(p[n]['shoulder_'+h]-p[n]['chest']).normalized()
                reach(n,h,point+lateral*.074,delay,.3)
    for f in range(peak,hold+1):
        poses,_=state_at(plan,f)
        for t in targets:
            error=math.dist(poses[t['actor']]['hand_'+t['hand']],t['point'])
            require(error<=.045,f'{kind} unreachable by {t["actor"]}, adjust positions')
    s['contact']=dict(kind=kind,targets=targets,start=peak,end=hold)
    s['key_frames']=sorted(set(s.get('key_frames',[]))|{peak,mid,hold})
    if 'timing' in s:
        s['timing']['cues'].update(touch=peak,withdraw=hold)
        if kind=='handoff': s['timing']['cues']['transfer']=mid
        s['timing']['reason']='保留接近、接触、回应与收手'

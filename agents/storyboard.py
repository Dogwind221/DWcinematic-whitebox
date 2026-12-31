"""Versioned, platform-neutral storyboard input contract."""
import json
import math
import re
from styles import resolve
from acting import GESTURES, REACTIONS
from resource_monitor import TIERS
from pathlib import Path

VERSION=1

def require(condition,message):
    if not condition:
        raise ValueError(message)

def xyz(value,label):
    require(isinstance(value,list) and len(value)==3 and all(isinstance(x,(int,float)) and math.isfinite(x) for x in value),label+' needs three finite numbers')

def ordered(keys, fields, lo, hi, label):
    previous=lo-1
    for key in keys or []:
        f=key['frame']
        require(isinstance(f,int) and lo<=f<=hi and f>previous,label+' keys must be increasing and in range')
        previous=f
        for field in fields:
            xyz(key[field],label+'.'+field)

def interval(event,lo,hi,label):
    require(isinstance(event['start'],int) and isinstance(event['end'],int) and lo<=event['start']<=event['end']<=hi,label+' has invalid frame range')

def safe_id(value):
    require(isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9_-]+',value) is not None,
            'Shot ID must use letters, digits, underscore or hyphen')


def validate(plan):
    require(plan.get('version')==VERSION,'Unsupported storyboard version')
    require(all(isinstance(plan.get(k, ''), str) for k in ('genre', 'style', 'script')), 'Expected text for genre/style/script')
    require(bool(plan.get('lights')), 'At least one declared light required')
    require(bool(plan.get('shots')), 'At least one shot required')
    require('quality' not in plan or plan['quality'] in TIERS,'Invalid quality tier')
    plan = resolve(plan)
    near, far = plan.get('depth_range', [.1, 15.])
    require(0 < near < far and math.isfinite(far), 'Expected finite increasing depth range')
    fps=plan['fps']
    require(isinstance(fps,int) and 1<=fps<=60,'fps must be an integer from 1 to 60')
    require(isinstance(plan['title'],str) and plan['title'],'Title required')
    width,height=plan['resolution']
    require(all(isinstance(v,int) and 64<=v<=4096 and v%2==0 for v in (width,height)),'resolution must be even 64–4096')
    shots=plan['shots']
    ids=set()
    current=1
    from rhythm import check as check_timing
    for shot in shots:
        check_timing(shot)
        safe_id(shot['id'])
        require(shot['id'] not in ids,'Duplicate shot ID')
        ids.add(shot['id'])
        require(shot['start']==current and isinstance(shot['end'],int) and shot['end']>=current,'Shots must be contiguous from frame 1')
        current=shot['end']+1
        for field in ['loc','aim']:
            require(len(shot[field])==2,field+' needs two points')
            for v in shot[field]: xyz(v,field)
        require(math.isfinite(shot['lens']) and shot['lens']>0,'Positive lens required')
        require(bool(shot['intent']) and bool(shot['subjects']),'Shot intent and subjects required')
    end=current-1
    actors=plan['actors']
    names={a['id'] for a in actors}
    require(bool(actors) and len(names)==len(actors),'Unique actor IDs required')
    for actor in actors:
        xyz(actor['position'],'actor position')
        require(.8<=actor.get('height',1.72)<=2.3,'Unsupported actor height')
        ordered(actor.get('path'),['position'],1,end,'actor path')
        ordered(actor.get('facing'),[],1,end,'facing')
        ordered(actor.get('posture'),[],1,end,'posture')
        for k in actor.get('posture',[]):
            require(0<=k.get('sit',0)<=1,'sit must be 0–1')
        for event in actor.get('attention',[]):
            interval(event,1,end,'attention')
            require(0 <= event.get('max_angle', 20) <= 180 and event.get('turn_frames', 0) >= 0, 'Invalid attention angles or duration')
            require(isinstance(event.get('allow_occlusion', False), bool), 'Invalid allow_occlusion')
            require('target' in event, 'Attention target required')
            for field in ('target','from'):
                if field not in event: continue
                target=event[field]
                if isinstance(target,str): require(target in names,'Unknown gaze actor')
                else: xyz(target,'gaze')
        require(math.isfinite(actor.get('time_offset',0)), 'Invalid actor clock')
        require(actor.get('performance','legacy') in ('natural','legacy'),'Unknown performance')
        last=0
        for e in actor.get('reactions',[]):
            interval(e,1,end,'reaction')
            require(e['kind'] in REACTIONS and e['start']>last and e['end']-e['start']>=2
                    and 0<e.get('amount',1)<=1.5,'Invalid or overlapping reaction')
            last=e['end']
        for side,events in actor.get('gestures',{}).items():
            require(side in ('L','R'),'Gesture hand must be L or R')
            last=0
            for event in events:
                interval(event,1,end,'gesture')
                require(event['kind'] in GESTURES and event['start']>last and event['end']-event['start']>=2,
                        'Invalid or overlapping gesture')
                if 'hold_until' in event:
                    require(type(event.get('peak')) is int and type(event['hold_until']) is int and
                            event['start']<event['peak']<=event['hold_until']<event['end'],'Invalid held gesture')
                last=event['end']
        for side,events in actor.get('hands',{}).items():
            require(side in ('L','R'),'Hand must be L or R')
            for event in events:
                interval(event,1,end,'hand')
                xyz(event['target'],'hand target')
    assets=plan.get('assets',[])
    props=plan.get('props',[])
    all_ids=[a['id'] for a in actors+assets+props]
    require(len(set(all_ids))==len(all_ids),'Actor/asset/prop IDs must be unique')
    for item in assets+props:
        require(item.get('shape','box') in ('box','cylinder','sphere','shade'),'Unknown asset shape')
        xyz(item['position'],'asset position')
        xyz(item['size'],'asset size')
        require(min(item['size'])>0,'Asset size must be positive')
    for prop in props:
        ordered(prop.get('path'),['position'],1,end,'prop path')
        seen=set()
        for event in prop.get('ownership',[]):
            interval(event,1,end,'ownership')
            require(event['actor'] in names and event.get('hand','R') in ('L','R'),'Unknown prop owner/hand')
            frames=set(range(event['start'],event['end']+1))
            require(not frames & seen,'Conflicting prop owners')
            seen.update(frames)
    if 'practical_color' in plan:
        xyz(plan['practical_color'],'practical color')
        require(0<=min(plan['practical_color'])<=max(plan['practical_color'])<=1,'Invalid practical color')
    for light in plan.get('lights',[]):
        if 'color' in light:
            xyz(light['color'],'light color')
            require(0<=min(light['color'])<=max(light['color'])<=1,'Invalid light color')
        xyz(light['position'],'light position')
        xyz(light['target'],'light target')
        require(light['energy']>=0 and light.get('size',3)>0,'Invalid light')
    for shot in shots:
        require(set(shot['subjects'])<=names,'Unknown shot actor')
        require(isinstance(shot.get('axis_reset', False), bool), 'Invalid axis_reset')
        require(len(set(shot['subjects'])) == len(shot['subjects']), 'Duplicate shot subjects')
        if 'include_point' in shot: xyz(shot['include_point'],'framing target')
        if 'axis' in shot:
            pair = shot['axis']
            require(isinstance(pair, list) and len(pair) == 2 and len(set(pair)) == 2 and set(pair) <= names, 'Invalid axis')
        require(0 <= shot.get('safe_margin', 0) < .5, 'Invalid safe margin')
        points = shot.get('framing_points', ['head'])
        require(bool(points) and set(points) <= {'head','chest','hip','hand_L','hand_R','foot_L','foot_R'}, 'Invalid framing landmarks')
        for frame in shot.get('key_frames',[]):
            require(isinstance(frame,int) and shot['start']<=frame<=shot['end'],'Shot sample outside shot')
        for check in shot.get('checks',[]):
            require(shot['start']<=check['frame']<=shot['end'],'Check frame outside shot')
            require(check['actor'] in names,'Check references unknown actor')
            require(check['type'] in ('attention','hand_contact','seated','at_position','gesture'),'Unknown check type')
            if check['type']=='gesture':
                require(check['hand'] in ('L','R') and check['kind'] in GESTURES and check['actor'] in shot['subjects'],
                        'Gesture requires visible actor, hand and known kind')
            if check['type']=='hand_contact':
                require(check['other'] in names and check['hand'] in ('L','R') and check['other_hand'] in ('L','R'),'Invalid hand contact check')
            if check['type']=='attention':
                target=check['target']
                if isinstance(target,str): require(target in names,'Invalid attention check target')
                else: xyz(target,'attention check target')
            if check['type']=='at_position': xyz(check['target'],'position check target')
    return plan


def load(path):
    return validate(json.loads(Path(path).read_text(encoding='utf-8-sig')))

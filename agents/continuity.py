"""Cut boundary state and project continuity. Original scenes are never mutated."""
import argparse
from copy import deepcopy
import json
import math
from pathlib import Path
from camera_motion import camera_at,basis
from performance import state_at,active_event,scalar_track
from storyboard import load,validate,require
from geometry_qa import inspect
from audition import axis_side,project

IDENTITY=('height','wardrobe','gray','hair','phase','performance')


def snapshot(plan,shot,f):
    poses,props=state_at(plan,f)
    cam=camera_at(shot,f)
    right=basis(*cam[:2])[1]
    actors={}
    for a in plan['actors']:
        name=a['id']
        pose=poses[name]
        yaw=scalar_track(a.get('facing'),f,'yaw',a.get('yaw',0))
        screen=project(pose['head'],cam,plan['resolution'][0]/plan['resolution'][1])
        v=dict(profile={k:a[k] for k in IDENTITY if k in a},position=list(pose['origin']),
               yaw=yaw,attention=pose['attention'],sit=pose['sit'],screen=screen,
               hand_L=list(pose['hand_L']),hand_R=list(pose['hand_R']),
               gaze=list(pose['eye_forward']),look_x=pose['eye_forward'].dot(right),
               emotion=next((e['kind'] for e in a.get('reactions',[]) if e['start']<f<e['end']),None),
               time_offset=a.get('time_offset',0)+f/plan['fps'])
        other=min(shot['end'],f+2) if f==shot['start'] else max(shot['start'],f-2)
        dt=other-f
        delta=state_at(plan,other)[0][name]['origin']-pose['origin']
        v['travel_x']=delta.dot(right)*plan['fps']/dt if dt else 0.
        actors[name]=v
    ownership={}
    for obj in plan.get('props',[]):
        e=active_event(obj.get('ownership'),f)
        ownership[obj['id']]=dict(position=list(props[obj['id']]),owner=e['actor'] if e else None,
                                  hand=e.get('hand','R') if e else None,offset=e.get('offset',[0,0,0]) if e else None)
    return dict(frame=f,actors=actors,props=ownership,axis=sorted(shot.get('axis',
                shot['subjects'] if len(shot['subjects'])==2 else [])),side=axis_side(shot,poses,cam[0]),
                camera=dict(position=list(cam[0]),aim=list(cam[1]),lens=cam[2]))


def issues_between(a,b,reset=False):
    issues=[]
    def mark(kind,name=''): issues.append(dict(kind=kind,subject=name))
    if not reset and a['axis']==b['axis'] and a['side']*b['side']<0: mark('axis')
    for n in a['actors'].keys() ^ b['actors'].keys(): mark('cast_change',n)
    for n in a['actors'].keys() & b['actors'].keys():
        x,y=a['actors'][n],b['actors'][n]
        if x['profile']!=y['profile']: mark('identity',n)
        if math.dist(x['position'],y['position'])>.28: mark('position',n)
        if abs((y['yaw']-x['yaw']+180)%360-180)>50: mark('facing',n)
        if abs(x['sit']-y['sit'])>.28: mark('posture',n)
        if any(math.dist(x[k],y[k])>.37 for k in ('hand_L','hand_R')): mark('hand_jump',n)
        if not reset and x['travel_x']*y['travel_x']<-.04: mark('screen_direction',n)
        if not reset and x['attention'] is not None and x['attention']==y['attention'] and x['look_x']*y['look_x']<-.10:
            mark('eyeline',n)
        if x['emotion'] and y['emotion'] and x['emotion']!=y['emotion']: mark('emotion_change',n)
        if math.dist(x['gaze'],y['gaze'])>1.: mark('gaze_jump',n)
    for n in a['props'].keys()|b['props'].keys():
        x,y=a['props'].get(n),b['props'].get(n)
        if not x or not y: mark('missing_prop',n)
        elif (x['owner'],x['hand'])!=(y['owner'],y['hand']): mark('ownership',n)
        elif math.dist(x['position'],y['position'])>.37: mark('prop_jump',n)
    return sorted(issues,key=lambda x:(x['kind'],x['subject']))


def ledger(plan):
    rows=[]
    for s in plan['shots']:
        start=snapshot(plan,s,s['start'])
        end=snapshot(plan,s,s['end'])
        problems=issues_between(rows[-1]['end'],start,s.get('axis_reset',False)) if rows else []
        rows.append(dict(id=s['id'],start=start,end=end,issues=problems))
    return rows


def resume(previous,following):
    """Explicit match cut. Respect staged paths and surface conflicting keys."""
    p=deepcopy(following)
    if 'lights' not in p.get('locks',[]) and previous.get('layout')==p.get('layout'):
        for key in ('lights','ambient','practical_color','exposure','look'):
            if key in previous: p[key]=deepcopy(previous[key])
            else: p.pop(key,None)
    state=snapshot(previous,previous['shots'][-1],previous['shots'][-1]['end'])
    names={a['id'] for a in p['actors']}
    last=p['shots'][-1]['end']
    for a in p['actors']:
        n=a['id']
        if n not in state['actors']: continue
        old=state['actors'][n]
        for key in IDENTITY: a.pop(key,None)
        a.update(old['profile'])
        a['time_offset']=old['time_offset']
        if not a.get('path'): a['position']=old['position']
        a['yaw']=old['yaw']
        if a.get('facing') and a['facing'][0]['frame']>1:
            a['facing'].insert(0,dict(frame=1,yaw=old['yaw']))
        if not a.get('posture') and old['sit']: a['posture']=[dict(frame=1,sit=old['sit'])]
        target=old['attention']
        until=a['attention'][0]['start']-1 if a.get('attention') else last
        if until and target is not None and (isinstance(target,list) or target in names):
            a.setdefault('attention',[]).insert(0,dict(start=1,end=until,target=target,turn_frames=0))
    if 'set_state' in previous and 'set_state' not in p:
        p['set_state']=deepcopy(previous['set_state'])
    for obj in previous.get('props',[]):
        if any(x['id']==obj['id'] for x in p.get('props',[])): continue
        old=state['props'][obj['id']]
        if old['owner'] and old['owner'] not in names: continue
        data={k:deepcopy(v) for k,v in obj.items() if k not in ('path','ownership')}
        data['position']=old['position']
        if old['owner']:
            data['ownership']=[dict(start=1,end=last,actor=old['owner'],hand=old['hand'],offset=old['offset'])]
        p.setdefault('props',[]).append(data)
    return validate(p)


def project_report(scenes):
    results=[]
    profiles={}
    prior=None
    for i,(plan,mode,reason) in enumerate(scenes):
        require(mode in ('match','carry','cut'),'Unknown transition')
        if i and mode=='cut': require(isinstance(reason,str) and reason.strip(),'Explain discontinuity')
        original=plan
        if prior and mode=='carry': plan=resume(prior['plan'],plan)
        rows=ledger(plan)
        conflicts=[]
        changes=[]
        if prior and mode=='carry':
            source=original
            for key in ('actors','props','lights','ambient','look','practical_color','exposure','set_state'):
                if source.get(key)!=plan.get(key): changes.append(key)
        for actor in plan['actors']:
            ident=actor['id']
            profile=rows[0]['start']['actors'][ident]['profile']
            if profiles.setdefault(ident,profile)!=profile: conflicts.append(dict(kind='identity',subject=ident))
        if prior and mode!='cut':
            conflicts+=issues_between(prior['shots'][-1]['end'],rows[0]['start'],plan['shots'][0].get('axis_reset',False))
            previous=prior['plan']
            for key in ('layout','assets','lights','ambient','practical_color','exposure','look','set_state'):
                if plan.get(key)!=previous.get(key): conflicts.append(dict(kind='scene_change',subject=key))
        qa=inspect(plan)
        prior=dict(index=i+1,transition=mode,reason=reason,carried_fields=changes,shots=rows,issues=conflicts,geometry=qa,plan=plan)
        prior['status']='review' if conflicts or qa['issues'] or any(s['issues'] for s in rows) else 'pass'
        results.append(prior)
    return results


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('manifest',type=Path)
    cli.add_argument('out',type=Path)
    args=cli.parse_args()
    spec=json.loads(args.manifest.read_text(encoding='utf-8-sig'))
    scenes=spec['scenes']
    require(bool(scenes),'Empty scene list')
    results=project_report([(load(args.manifest.parent/s['plan']),s.get('transition','match'),s.get('reason',''))
                            for s in scenes])
    args.out.mkdir(exist_ok=True,parents=True)
    if any(args.out.iterdir()): raise ValueError('Use a new project output directory')
    for row in results:
        folder=args.out/f"scene_{row['index']:03}"
        folder.mkdir()
        row['file']=folder.name+'/storyboard.json'
        (folder/'storyboard.json').write_text(json.dumps(row.pop('plan'),ensure_ascii=False,indent=2),encoding='utf8')
    (args.out/'continuity.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
    print([row['status'] for row in results])
    return int(any(row['status']!='pass' for row in results))


if __name__=='__main__':
    raise SystemExit(main())

"""Geometry-first camera auditions. Keep the baseline, shortlist and evidence."""
import argparse
import copy
import json
import math
from pathlib import Path
import subprocess
import sys

if __name__=="__main__": sys.path.insert(0,str(Path(__file__).resolve().parent))
from camera_motion import basis,camera_at,camera_state_at,check_collisions,vec,_segment_box
from cinematography import apply_locks
from geometry_qa import in_frame,inspect,obstacles
from performance import state_at
from storyboard import load,validate


def project(point,cam,aspect):
    p,a,lens=cam
    f,r,u=basis(p,a)
    delta=point-p
    z=delta.dot(f)
    if z<=.04: return None
    return [.5+delta.dot(r)*lens/(36*z),.5-delta.dot(u)*lens*aspect/(36*z),z]


def axis_side(shot,pose,pos):
    pair=shot.get('axis',shot['subjects'] if len(shot['subjects'])==2 else [])
    if not pair: return 0
    a,b=(pose[n]['origin'] for n in sorted(pair))
    v=(b-a).cross(pos-a)[2]
    return 0 if abs(v)<.00001 else (1 if v>0 else -1)


def options(plan,s):
    yield 'original',copy.deepcopy(s)
    locks=set(plan.get('locks',[]))|set(s.get('locks',[]))
    if locks & {'camera','motion'} or s.get('move'): return
    for name,degrees,height,ratio,zoom in [
            ('left',-23,0,1,1),('right',23,0,1,1),('low',-12,-.32,1.03,1),
            ('high',12,.36,1.04,1),('tight',0,0,.84,1.12),
            ('wide',0,.08,1.23,.93),('profile_L',-41,.04,1.08,1.16),
            ('profile_R',41,.04,1.08,1.16)]:
        t=copy.deepcopy(s)
        if 'lens' in locks: zoom=1
        t['lens']=s['lens']*zoom
        r=math.radians(degrees)
        t['loc']=[]
        for p,a in zip(s['loc'],s['aim']):
            dx,dy,dz=vec(p)-vec(a)
            k=ratio*zoom
            t['loc'].append([a[0]+k*(dx*math.cos(r)-dy*math.sin(r)),
                             a[1]+k*(dx*math.sin(r)+dy*math.cos(r)),a[2]+dz+height])
        yield name,t


def assess(s,poses,boxes,aspect,previous,baseline):
    if check_collisions(s,boxes,s.get('camera_radius',.1))['hits']: return None,'collision'
    costs=[]
    gesture_clearance=0.
    for f,actors in poses.items():
        cam=camera_at(s,f)
        p,a,l=cam
        axes=basis(p,a)
        try: camera_state_at(s,f)
        except ValueError: return None,'focus'
        sign=axis_side(s,actors,p)
        if sign and baseline[f] and sign!=baseline[f]: return None,'axis'
        heads=[]
        lead=s.get('lead',s['subjects'][0])
        for n in s['subjects']:
            actor=actors[n]
            for part in set(s.get('framing_points',[]))|{'head'}:
                if not in_frame(actor[part],p,axes,l,aspect,max(.125,s.get('safe_margin',0))):
                    return None,'framing'
            head=actor['head']
            if any(_segment_box(p,head,b['min'],b['max']) is not None for b in boxes):
                return None,'blocked'
            x,y,z=project(head,cam,aspect)
            radius=.13*l/(36*z)
            if any(math.hypot(x-xx,(y-yy)/aspect)<.95*(radius+rr) for xx,yy,rr in heads):
                return None,'overlap'
            heads.append((x,y,radius))
        for c in s.get('checks',[]):
            if c['frame']!=f: continue
            if c['type']=='hand_contact':
                for role,side in [('actor','hand'),('other','other_hand')]:
                    pt=actors[c[role]]['hand_'+c[side]]
                    if not in_frame(pt,p,axes,l,aspect,.06): return None,'contact'
                continue
            if c['type']!='gesture': continue
            pt=actors[c['actor']]['hand_'+c['hand']]
            hand_xy=project(pt,cam,aspect)
            if hand_xy:
                for hx,hy,rad in heads:
                    gap=math.hypot(hx-hand_xy[0],(hy-hand_xy[1])/aspect)
                    gesture_clearance=max(gesture_clearance, max(0.,2.25-gap/rad)*.23)
            if not in_frame(pt,p,axes,l,aspect,.085) or any(
                    _segment_box(p,pt,b['min'],b['max']) is not None for b in boxes):
                return None,'hand'
        if 'include_point' in s and not in_frame(vec(s['include_point']),p,axes,l,aspect,.1):
            return None,'prop'
        # Screen-space objectives are not an aesthetic grade.
        x=sum(v[0] for v in heads)/len(heads)
        y=sum(v[1] for v in heads)/len(heads)
        size=sum(v[2] for v in heads)*2*aspect/len(heads)
        face=actors[lead]['head_forward']
        look=face.dot(axes[1])
        gaze=.5 if len(heads)>1 else .5-max(-.16,min(.16,look*.2))
        desired={'wide':.068,'group':.135,'close':.275}.get(s.get('framing'),.14)
        crowd=max(0,.22-(max(h[0] for h in heads)-min(h[0] for h in heads))) if len(heads)>1 else 0
        costs.append(abs(x-gaze)+abs(y-(.48 if desired<.1 else .37))*.62+
                     abs(size-desired)*1.65+crowd+max(0,face.dot(axes[0]))*.18)
    jump=0
    if previous and previous['subjects']==s['subjects']:
        old=camera_at(previous,previous['end'])
        new=camera_at(s,s['start'])
        if basis(*old[:2])[0].dot(basis(*new[:2])[0])>.866 and abs(math.log(old[2]/new[2]))<.19:
            jump=.17
    return dict(composition_deviation=round(sum(costs)/len(costs),5),similar_cut_penalty=jump,hand_near_face=round(gesture_clearance,5)),None


def transition(old,new):
    if old is None: return 0.
    a=camera_at(old,old['end'])
    b=camera_at(new,new['start'])
    similar=basis(*a[:2])[0].dot(basis(*b[:2])[0])>.866
    cost=.17 if similar and old['subjects']==new['subjects'] and abs(math.log(a[2]/b[2]))<.19 else 0.
    if old.get('framing')==new.get('framing') and old.get('lead')==new.get('lead'):
        cost+=.035
    return cost


def choose_sequence(rows,picks=None):
    """Shortest feasible path across shots. Re-run after ray tests and manual picks."""
    picks=picks or {}
    layers=[]
    for row in rows:
        allowed=[c for c in row['shortlist'] if not c.get('hidden') and
                 picks.get(row['id'],c['name'])==c['name']]
        if not allowed: raise ValueError('Review trial evidence for '+row['id'])
        layer=[]
        for c in allowed:
            local=sum(v for k,v in c['metrics'].items() if k!='similar_cut_penalty')
            local+=.5 if c.get('exposure_warning') else 0
            cost,j=min((v+transition(old['shot'],c['shot']),j) for j,(v,_,old) in enumerate(layers[-1])) if layers else (0.,0)
            layer.append((cost+local,j,c))
        layers.append(layer)
    j=min(range(len(layer)),key=lambda i:layer[i][0])
    for row,layer in zip(reversed(rows),reversed(layers)):
        _,j,c=layer[j]
        row['choice']=c['name']
        row['reason']='manual' if row['id'] in picks else 'sequence: visibility, framing, exposure and cut contrast'
    selection=[]
    for row in rows:
        c=next(c for c in row['shortlist'] if c['name']==row['choice'])
        c['metrics']['similar_cut_penalty']=transition(selection[-1] if selection else None,c['shot'])
        selection.append(c['shot'])
    return selection


def audition(plan,limit=3):
    if not 1<=limit<=3: raise ValueError('Use 1–3 candidates per shot')
    out=validate(plan)
    apply_locks(out,[])
    boxes=obstacles(out)
    aspect=out['resolution'][0]/out['resolution'][1]
    rows=[]
    for s in out['shots']:
        keys=range(s['start'],s['end']+1)
        poses={f:state_at(out,f)[0] for f in keys}
        sides={f:axis_side(s,poses[f],camera_at(s,f)[0]) for f in keys}
        good=[]
        rejected={}
        for name,shot in options(out,s):
            metrics,why=assess(shot,poses,boxes,aspect,None,sides)
            if why: rejected[name]=why
            else: good.append(dict(name=name,shot=shot,metrics=metrics))
        good.sort(key=lambda c:sum(c['metrics'].values()))
        if not good: raise ValueError(f"{s['id']}: no safe candidate {rejected}")
        cues=s.get('timing',{}).get('cues',{})
        frame=next((c['frame'] for c in s.get('checks',[]) if c['type'] in ('gesture','hand_contact')),
                   cues.get('gaze_set',cues.get('reaction_peak',(s['start']+s['end'])//2)))
        samples=sorted({s['start'],frame,s['end'],*s.get('key_frames',[]),
                        *(c['frame'] for c in s.get('checks',[]))})
        rows.append(dict(id=s['id'],trial_frame=frame,trial_frames=samples,evaluated_frames=len(keys),
                         rejected=rejected,feasible=[c['name'] for c in good],shortlist=good))
    choose_sequence(rows)
    for row in rows:
        good=row['shortlist']
        best=next(c for c in good if c['name']==row['choice'])
        control=[c for c in good if c['name']=='original' and c is not best]
        row['shortlist']=([best]+control+[c for c in good if c is not best and c not in control])[:limit]
    out['shots']=choose_sequence(rows)
    return out,rows


def render_trials(plan,rows):
    import bpy
    from blender_execute import setup,visible
    from camera_motion import bake_camera
    scene,actors,cameras,_=setup(plan,'CYCLES')
    scene.timeline_markers.clear()
    scene.render.resolution_percentage=50
    scene.cycles.samples=3
    for row in rows:
        frame=row['trial_frame']
        for c in row['shortlist']:
            shot=c['shot']
            data=bpy.data.cameras.new('Trial')
            data.sensor_fit='HORIZONTAL'
            data.sensor_width=36
            data.clip_start=.04
            cam=bpy.data.objects.new('Trial',data)
            scene.collection.objects.link(cam)
            data.dof.aperture_fstop=shot.get('fstop',4.5)
            bake_camera(cam,shot)
            c['hidden']=[]
            c['samples']=[]
            for frame in row['trial_frames']:
                scene.frame_set(frame)
                scene.camera=cam
                bpy.context.view_layer.update()
                poses=state_at(plan,frame)[0]

                for name in shot['subjects']:
                    own={o.name for part in actors[name].values() for o in (part,*part.children_recursive)}
                    if not visible(scene,cam,poses[name]['head'],own)['visible']: c['hidden'].append([frame,name])
                for check in shot.get('checks',[]):
                    if check['type']=='hand_contact' and check['frame']==frame:
                        hands=[(check['actor'],'hand_'+check['hand']),(check['other'],'hand_'+check['other_hand'])]
                        if not any(visible(scene,cam,poses[n][h],{actors[n][h].name})['visible'] for n,h in hands):
                            c['hidden'].append([frame,'contact'])
                    if check['type']=='gesture' and check['frame']==frame:
                        name=check['actor']
                        hand='hand_'+check['hand']
                        if not visible(scene,cam,poses[name][hand],{actors[name][hand].name})['visible']:
                            c['hidden'].append([frame,name+'.'+hand])
                image=row['id']+'_'+c['name']+f'_{frame:04}.png'
                c['samples'].append(dict(frame=frame,image=image))
                if frame==row['trial_frame']: c['image']=image
                scene.render.filepath=str(TRIALS/image)
                bpy.ops.render.render(write_still=True)
                if scene.camera!=cam or math.dist(cam.location,camera_state_at(shot,frame)['position'])>.001:
                    raise RuntimeError('Trial camera changed during render')
    write(TRIALS/'rendered.json',rows)


def write(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('plan',type=Path)
    cli.add_argument('out',type=Path)
    cli.add_argument('--blender',default='blender')
    cli.add_argument('--geometry-only',action='store_true')
    cli.add_argument('--limit',type=int,default=3)
    cli.add_argument('--pick',action='append',default=[])
    args=cli.parse_args()
    root=args.out.resolve()
    root.mkdir(exist_ok=True,parents=True)
    if any(root.iterdir()): raise ValueError('Use a fresh folder')
    original=load(args.plan)
    plan,rows=audition(original,args.limit)
    picks=dict(x.split('=',1) for x in args.pick)
    if set(picks)-{r['id'] for r in rows}: raise ValueError('Unknown shot')
    if not args.geometry_only:
        trials=root/'trials'
        trials.mkdir()
        write(trials/'input.json',dict(plan=plan,rows=rows))
        subprocess.run([args.blender,'-b','--factory-startup','--python-exit-code','1','--python',
                        str(Path(__file__).resolve()),'--',str(trials)],check=True)
        rows=json.loads((trials/'rendered.json').read_text(encoding='utf8'))
        from PIL import Image,ImageStat
        for row in rows:
            for c in row['shortlist']:
                for sample in c['samples']:
                    with Image.open(trials/sample['image']) as image:
                        stats=ImageStat.Stat(image.convert('L'))
                        sample['gray_mean']=round(stats.mean[0],2)
                        sample['gray_stddev']=round(stats.stddev[0],2)
                c['exposure_warning']=any(not (55<=v['gray_mean']<=195 and v['gray_stddev']>=26)
                                          for v in c['samples'])
    plan['shots']=choose_sequence(rows,picks)
    qa=inspect(plan)
    write(root/'audition.json',rows)
    write(root/'storyboard.json',plan)
    write(root/'geometry.json',qa)
    print([(r['id'],r['choice']) for r in rows])
    return int(bool(qa['issues']))


if __name__=='__main__':
    if 'bpy' in sys.modules:
        TRIALS=Path(sys.argv[sys.argv.index('--')+1])
        render_trials(**json.loads((TRIALS/'input.json').read_text(encoding='utf8')))
    else: raise SystemExit(main())

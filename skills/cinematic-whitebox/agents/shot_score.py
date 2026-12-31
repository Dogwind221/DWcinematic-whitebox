"""Technical checks on rendered samples, with bounded correction proposals."""
import argparse
import copy
import json
import math
from pathlib import Path
import statistics
from storyboard import load
from geometry_qa import inspect
from performance import state_at, target_point


def image_stats(path):
    from PIL import Image, ImageStat
    with Image.open(path) as im:
        im=im.convert('L')
        histogram=im.histogram()
        total=sum(histogram)
        stats=ImageStat.Stat(im)
        return {'mean':round(stats.mean[0],2),'contrast':round(stats.stddev[0],2),
                'clipped':round((sum(histogram[:5])+sum(histogram[251:]))/total,4)}


def evaluate(plan,evidence,folder):
    output=[]
    geometry=inspect(plan)
    for shot in plan['shots']:
        ident=shot['id']
        data=evidence[ident]
        samples=data['samples']
        expected={shot['start'],shot['end'],(shot['start']+shot['end'])//2,
                  *shot.get('key_frames',[]),*(c['frame'] for c in shot.get('checks',[]))}
        if not samples or not expected.issubset({s['frame'] for s in samples}):
            raise ValueError(f'{ident}: missing required sample frames')
        if any(set(sample['people']) != set(shot['subjects']) for sample in samples):
            raise ValueError(f'{ident}: missing or unexpected subjects')
        faults=[i for i in geometry['issues'] if i['shot']==ident]
        issues=[]
        changes=[]
        people=[p for sample in samples for p in sample['people'].values()]
        heads=[p['head'] for p in people]
        if not heads: raise ValueError('No subject evidence')
        visible=sum(h['visible'] for h in heads)/len(heads)
        centered=sum(h['inside'] and .12<=h['screen'][0]<=.88 and .13<=h['screen'][1]<=.88 for h in heads)/len(heads)
        if visible < 1:
            issues.append('Some declared subject heads are occluded or outside camera view')
        needs_wider = any(i['kind']=='out_of_frame' for i in faults)
        if centered < 1 or needs_wider:
            issues.append('Subject heads approach the image boundary')
            changes.append({'type':'widen','shot':ident,'factor':.85})
        # Required gestures are explicit semantic checks; absent checks leave
        # performance as incomplete evidence rather than claiming expression quality.
        checks=shot.get('checks',[])
        results=[]
        contact=shot.get('contact')
        if contact:
            start,end=contact['start'],contact['end']
            targets=contact['targets']
            worst=0.
            for f in range(start,end+1):
                poses,_=state_at(plan,f)
                for t in targets:
                    worst=max(worst,math.dist(poses[t['actor']]['hand_'+t['hand']],t['point']))
            readable=True
            for f in (start,(start+end)//2,end):
                sample=next(v for v in samples if v['frame']==f)
                hands=[sample['people'][t['actor']][t['hand']] for t in targets]
                readable &= all(h['inside'] for h in hands)
                if contact['kind']=='handoff':
                    readable &= any(h['visible'] for h in hands)
            results.append({'check':{'type':contact['kind'],'frame':start,'end':end},
                            'pass':worst<=.045 and readable,'measured':round(worst,5),
                            'visible_in_evidence':readable if contact['kind']=='handoff' else None})
        actors={a['id']:a for a in plan['actors']}
        for check in checks:
            frame=check['frame']
            poses,props=state_at(plan,frame)
            kind=check['type']
            if kind=='attention':
                pose=poses[check['actor']]
                delta=target_point(check['target'],actors,frame)-pose['head']
                angular_error=math.degrees(math.acos(max(-1.,min(1.,pose['eye_forward'].dot(delta.normalized()))))) if delta.length>1e-6 else 180.
                value={'target':pose['attention'],'angular_error_deg':round(angular_error,2)}
                success=pose['attention']==check['target'] and angular_error<=check.get('max_angle',20.)
            elif kind=='hand_contact':
                p=poses[check['actor']]['hand_'+check['hand']]
                q=poses[check['other']]['hand_'+check['other_hand']]
                value=round((p-q).length,3)
                success=value<=check.get('tolerance',.10)
                if not success:
                    changes.append({'type':'contact','shot':ident,'frame':frame,
                                    'actors':[check['actor'],check['other']],
                                    'sides':[check['hand'],check['other_hand']],
                                    'target':list((p+q)*.5),'gap':value,'allow_step':check.get('allow_step',False)})
            elif kind=='gesture':
                pose=poses[check['actor']]
                key='palm_'+check['hand']
                value=pose.get(key,('',0.))
                success=value[0]==check['kind'] and value[1]>.8
            elif kind=='seated':
                value=poses[check['actor']]['sit']
                success=value>=.95
            elif kind=='at_position':
                p=poses[check['actor']]['origin']
                value=round(math.dist(p,check['target']),3)
                success=value<=check.get('tolerance',.10)
            else:
                raise ValueError('Unknown performance check '+kind)
            sample=next((v for v in samples if v['frame']==frame),None)
            evidence_visible=None
            if kind=='gesture':
                hand=sample['people'][check['actor']][check['hand']]
                evidence_visible=hand['inside'] and hand['visible']
                if not evidence_visible: issues.append('Gesture hand is not readable at the peak')
            if sample and kind=='hand_contact' and check['actor'] in sample['people'] and check['other'] in sample['people']:
                hand_a=sample['people'][check['actor']][check['hand']]
                hand_b=sample['people'][check['other']][check['other_hand']]
                evidence_visible=hand_a['inside'] and hand_b['inside'] and (hand_a['visible'] or hand_b['visible'])
                if not evidence_visible:
                    issues.append('Contact region is not visible in the required frame')
            results.append({'check':check,'pass':success and evidence_visible is not False,'measured':value,'visible_in_evidence':evidence_visible})
        for result in results:
            if not result['pass']: issues.append('Performance check failed: '+result['check']['type'])
        stats=[image_stats(folder/s['image'].replace(chr(92),'/')) for s in samples]
        contrast=statistics.mean(i['contrast'] for i in stats)
        brightness=statistics.mean(i['mean'] for i in stats)
        clipped=statistics.mean(i['clipped'] for i in stats)
        if clipped > .08:
            issues.append('More than 8 percent near black or white')
        if contrast < 26:
            issues.append('Low grayscale separation')
            changes.append({'type':'contrast','shot':ident})
        if brightness < 55 or brightness > 195:
            issues.append('Image luminance outside broad preview range')
            changes.append({'type':'exposure','shot':ident,'factor':1.25 if brightness<55 else .8})
        report=data['motion']
        if report['collisions']['status']=='not_checked':
            issues.append('Missing collision evidence')
        if report['collisions']['status']=='collision':
            issues.append('Camera intersects declared obstacle')
        elif not report['subject_in_frame']:
            issues.append('Camera subject point leaves the field')
        elif shot.get('move',{}).get('type','static')!='static' and not report['effective']:
            issues.append('Declared camera motion is ineffective')
        duration=(shot['end']-shot['start']+1)/plan['fps']
        if duration<.65: issues.append('Very brief shot: playback review needed')
        issues.extend(i['kind']+': '+i['subject'] for i in faults)
        output.append(dict(id=ident, status='fail' if issues else 'pass', issues=issues,
                           geometry=faults, recommendations=changes,
                           measurements=dict(visible_heads=sum(h['visible'] for h in heads),
                                             expected_heads=len(heads),duration_s=round(duration,3)),
                           image_statistics=stats,performance_checks=results,
                           action_status=('not_checked' if not results else
                                          'pass' if all(r['pass'] for r in results) else 'fail')))
    return dict(title=plan['title'],status='fail' if any(r['issues'] for r in output) else 'pass',
                shots=output,requires_visual_review=True,
                scope='Geometry and sampled technical conditions only. Undeclared gestures are not tested.')


def revise(plan,report):
    revised=copy.deepcopy(plan)
    shots={s['id']:s for s in revised['shots']}
    actors={a['id']:a for a in revised['actors']}
    lighting={}
    for item in report['shots']:
        for rec in item['recommendations']:
            action=rec['type']
            locks=set(revised.get('locks',[])) | set(shots.get(rec.get('shot',item.get('id')),{}).get('locks',[]))
            if action=='widen' and locks & {'lens','motion','camera'}: continue
            if action in ('contrast','exposure') and 'lights' in locks: continue
            if action=='widen':
                shots[rec['shot']]['lens']=max(18,round(shots[rec['shot']]['lens']*rec['factor'],2))
                # Zoom increments scale with base focal length to preserve the
                # requested optical ratio after widening.
                move=shots[rec['shot']].get('move',{})
                if move.get('type')=='zoom': move['distance']*=rec['factor']
                if move.get('type')=='compound':
                    for channel in move['moves']:
                        if channel['type']=='zoom': channel['distance']*=rec['factor']
            elif action in ('contrast','exposure'):
                lighting.setdefault(action,rec)
            elif action=='contact':
                # Update the explicit relevant hand target; never change
                # who owns a prop or add an unscripted gesture.
                for name,side in zip(rec['actors'],rec['sides']):
                    actor=actors[name]
                    # A static actor may take a small scripted reach step toward
                    # the common contact location. Existing moving paths remain intact.
                    if rec.get('allow_step') and not actor.get('path') and rec.get('gap',0)>.12:
                        position=actor['position']
                        dx,dy=rec['target'][0]-position[0],rec['target'][1]-position[1]
                        length=math.hypot(dx,dy)
                        step=min(.25,rec['gap']*.55)
                        if length>1e-6:
                            actor['path']=[{'frame':1,'position':position[:]},
                                {'frame':max(2,rec['frame']-4),'position':[position[0]+dx/length*step,position[1]+dy/length*step,position[2]]}]
                    for event in actor.get('hands',{}).get(side,[]):
                        if event['start']<=rec['frame']<=event['end']:
                            event['target']=rec['target']
    if 'contrast' in lighting:
        revised['ambient']=max(.04,revised.get('ambient',.3)*.68)
        if revised['lights']:
            revised['lights'][0]['energy']*=1.16
    if 'exposure' in lighting:
        for light in revised['lights']:
            light['energy']*=lighting['exposure']['factor']
    return revised


def attach_notes(report, visual):
    """Attach observations without changing technical results."""
    output=copy.deepcopy(report)
    reviews={r['id']:r for r in visual['shots']}
    if set(reviews)!={r['id'] for r in output['shots']} or len(reviews)!=len(visual['shots']):
        raise ValueError('Review shot IDs must match the storyboard')
    for row in output['shots']:
        review=reviews[row['id']]
        if not review.get('evidence') or 'issues' not in review:
            raise ValueError('Record observations and issues')
        row['observations']={key:review[key] for key in ('evidence','issues')}
    return output


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('plan');parser.add_argument('render_dir')
    parser.add_argument('--revise',type=Path);parser.add_argument('--visual',type=Path)
    args=parser.parse_args()
    p=load(args.plan);folder=Path(args.render_dir)
    evidence=json.loads((folder/'evidence.json').read_text(encoding='utf-8'))
    report=evaluate(p,evidence,folder)
    if args.visual:
        report=attach_notes(report,json.loads(args.visual.read_text(encoding='utf-8')))
    (folder/'technical.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    if args.revise:
        args.revise.write_text(json.dumps(revise(p,report),ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps([{'id':r['id'],'status':r['status'],'issues':r['issues']} for r in report['shots']],ensure_ascii=False))
    return int(report['status'] != 'pass')


if __name__=='__main__':
    raise SystemExit(main())

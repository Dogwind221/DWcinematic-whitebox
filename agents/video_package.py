"""Produce per-shot references from rendered frame sequences without re-rendering."""
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import zipfile

from acting import reference_frames
from audition import project,write
from camera_motion import camera_at,camera_state_at
from continuity import ledger
from performance import state_at
from storyboard import load,require

LEVELS=('minimal','standard','control','full')
BONES=[('head','neck'),('neck','chest'),('chest','hip')]
for side in 'LR':
    for chain in (['chest','shoulder','elbow','hand'],['hip','hip_side','knee','foot']):
        parts=[chain[0]]+[n.replace('_side','')+'_'+side for n in chain[1:]]
        BONES+=list(zip(parts,parts[1:]))
JOINTS=sorted({j for bone in BONES for j in bone})
REACTION={'listen':('侧耳倾听','leans in to listen'),'nod':('轻轻点头','nods slightly'),
          'hesitate':('稍显迟疑','hesitates'),'tense':('肩膀绷紧','tenses the shoulders'),
          'release':('松开肩膀','relaxes the shoulders'),'guard':('警觉地后倾','draws back warily')}
GESTURE={'raise':('举手','raises a hand'),'chest':('手放在胸前','places a hand on the chest'),
         'stop':('抬手示意停下','raises a palm to signal stop'),'offer':('伸手','extends a hand')}
ACTION={'notice':'recognizes','turn':'turns toward','look':'looks toward','approach':'approaches'}
SCALE={'wide':('全景','wide shot'),'close':('近景','close shot'),'group':('关系镜头','relationship shot')}


def prompts(plan,s):
    beat=s.get('beat',{})
    who=beat.get('actor',s['subjects'][0])
    first=camera_state_at(s,s['start'])
    last=camera_state_at(s,s['end'])
    delta=math.dist(first['position'],last['position'])
    frames=range(s['start'],s['end']+1)
    path=[camera_state_at(s,f) for f in frames]
    travel=sum(math.dist(x['position'],y['position']) for x,y in zip(path,path[1:]))
    if travel<.005:
        motion=('固定机位','locked position')
    elif travel-delta>.02:
        motion=('沿参考轨迹移动','follow the curved reference path')
    else:
        d0=math.dist(first['position'],first['aim'])
        d1=math.dist(last['position'],last['aim'])
        motion=('推进','push in') if d0-d1>.05 else ('后退','pull back') if d1-d0>.05 else ('平移跟随','track laterally')
    scale=SCALE.get(s.get('framing'),('参考构图','match the reference framing'))
    lens=f"{first['lens']:.1f}"
    if abs(first['lens']-last['lens'])>.05: lens+=f"–{last['lens']:.1f}"
    seconds=len(frames)/plan['fps']
    z=[f"{scale[0]}，{lens} mm，{seconds:.2f} 秒，{motion[0]}。",'画面人物为'+'、'.join(s['subjects'])+'。']
    e=[f"{scale[1].capitalize()}, {lens} mm, {seconds:.2f} seconds, {motion[1]}.",
       'On screen: '+', '.join(s['subjects'])+'.']
    target=beat.get('target')
    cast={a['id']:a for a in plan['actors']}
    if who in cast and any(s['start']<key['frame']<=s['end'] for key in cast[who].get('path',[])):
        z.append(who+'沿标记路线移动。')
        e.append(who+' moves along the marked path.')
    if beat.get('action') in ACTION:
        z.append(who+{'notice':'认出','turn':'转向','look':'看向','approach':'走近'}[beat['action']]+(target if isinstance(target,str) else '标记位置')+'。')
        e.append(who+' '+ACTION[beat['action']]+' '+(target if isinstance(target,str) else 'the indicated point')+'.')
    if beat.get('interaction'):
        z.append(who+{'support':'搀扶','embrace':'拥抱','handoff':'将'+beat.get('object','道具')+'递给'}[beat['interaction']]+beat['partner']+'。')
        e.append(who+' '+{'support':'steadies','embrace':'embraces','handoff':'hands the indicated object to'}[beat['interaction']]+' '+beat['partner']+'.')
    if beat.get('interrupt'):
        z.append('注意力转向'+who+'，保留'+beat['interrupt']+'的反应。')
        e.append('Attention shifts to '+who+' while '+beat['interrupt']+' reacts.')
    if beat.get('handshake'):
        z.append(who+'与'+beat['handshake']+'握手。')
        e.append(who+' shakes hands with '+beat['handshake']+'.')
    if beat.get('gesture'):
        g=GESTURE[beat['gesture']]
        z.append(who+g[0]+'。')
        e.append(who+' '+g[1]+'.')
    if beat.get('reaction'):
        r=REACTION[beat['reaction']]
        z.append(beat['listener']+r[0]+'。')
        line=beat['listener']+' '+r[1]+'.'
        if beat['reaction']=='hesitate' and beat.get('action')=='turn': e.insert(2,line)
        else: e.append(line)
    if 'timing' in s:
        t=s['timing']
        def sec(f): return format((f-s['start'])/plan['fps'],'.2f')
        if travel>=.005:
            times=sec(t['move_start'])+'–'+sec(t['move_end'])
            z.append('在第'+times+'秒运镜，其余时间稳住机位。')
            e.append('Move the camera only from '+times+' s.')
        labels=[('transfer','道具换手','object changes hands'),('touch','接触到位','contact begins'),('withdraw','解除接触','contact ends'),('contact','握手到位','hands meet'),('release_start','开始松手','hands disengage'),('look','视线开始转移','gaze shift begins'),('gesture','手势到位','gesture lands'),
                          ('reaction_start','反应开始','response begins'),('reaction_peak','反应峰值','response peaks'),
                          ('arrival','人物到位','actor arrives')]
        for key,cn,en in sorted(labels,key=lambda row:t['cues'].get(row[0],0)):
            if key in t['cues']:
                at=sec(t['cues'][key])
                z.append(at+'秒'+cn+'。')
                e.append('At '+at+' s, '+en+'.')
        if 'pause_end' in t['cues']:
            duration=sec(t['cues']['pause_end'])
            z.append('开头停顿'+duration+'秒。')
            e.append('Pause for '+duration+' s before acting.')
        if t.get('held_across_cut'):
            z.append('切镜时保持手势。')
            e.append('Keep the gesture through the cut.')
        if s.get('carry'):
            h=s['carry']
            z.append(h['actor']+'承接上镜手势，'+sec(h['until'])+'秒后收手。')
            e.append(h['actor']+' holds the previous gesture until '+sec(h['until'])+' s, then lowers the hand.')
        if t['tail_frames'] and not t.get('held_across_cut'):
            pause=format(t['tail_frames']/plan['fps'],'.2f')
            z.append('动作后留'+pause+'秒再切。')
            e.append('Allow '+pause+' s after the action before cutting.')
    z.append('保持参考中的人物距离、视线与动作顺序。')
    e.append('Preserve relative positions, eyelines and action order.')
    return s.get('prompt_zh',''.join(z)),s.get('prompt_en',' '.join(e))


def joints(plan,s,f):
    w,h=plan['resolution']
    cam=camera_at(s,f)
    result={}
    for n,p in state_at(plan,f)[0].items():
        data={}
        for j in JOINTS:
            v=project(p[j],cam,w/h)
            data[j]=None if v is None else [round(v[0]*w,2),round(v[1]*h,2),round(v[2],4)]
        result[n]=data
    return result


def draw_pose(path,plan,points):
    from PIL import Image,ImageDraw
    im=Image.new('RGB',tuple(plan['resolution']))
    draw=ImageDraw.Draw(im)
    width=max(2,im.height//145)
    for i,data in enumerate(points.values()):
        color=['#44d6ef','#ffb851','#96e47c','#ec75bb'][i%4]
        for a,b in BONES:
            if data[a] and data[b]: draw.line((*data[a][:2],*data[b][:2]),fill=color,width=width)
        for pt in data.values():
            if pt:
                x,y=pt[:2]
                draw.ellipse((x-width,y-width,x+width,y+width),fill='white')
    im.save(path)


def package(plan,render,out,level='standard',controls=None,ffmpeg='ffmpeg'):
    from PIL import Image
    require(level in LEVELS,'Unknown package level')
    rich=level in ('control','full')
    out.mkdir(exist_ok=True,parents=True)
    require(not any(out.iterdir()),'Choose an empty delivery directory')
    archive=out.parent/(out.name+'.zip')
    require(not archive.exists(),'Archive already exists')
    frame_dir=render/'frames'
    source=render/'storyboard.json'
    require(source.exists() and load(source)==plan,'Render and storyboard differ')
    count=plan['shots'][-1]['end']
    for f in range(1,count+1):
        with Image.open(frame_dir/f'{f:04d}.png') as im:
            require(list(im.size)==plan['resolution'],'Resolution mismatch')
    require(len({s['id'].lower() for s in plan['shots']})==len(plan['shots']),'Colliding directory names')
    index=dict(version=1,level=level,fps=plan['fps'],resolution=plan['resolution'],frames=count,shots=[])
    if rich:
        require(controls is not None,'Supply --controls pointing to the conditioning directory')
        ref=json.loads((controls/'manifest.json').read_text(encoding='utf8'))
        require(ref['resolution']==plan['resolution'] and ref['fps']==plan['fps'],'Control settings differ')
        require((controls/'storyboard.json').is_file() and load(controls/'storyboard.json')==plan,
                'Controls need a matching storyboard. Re-export with --mode controls.')
        items={v['id']:v for v in ref['shots']}
        index['depth']={k:ref[k] for k in ('near_m','far_m','encoding')}
        index['joints']='x,y in pixels from top left, z in camera metres. Null behind camera. Occluded joints included.'
    index['review']={'human_blind':'not_run','downstream_model':'not_run'}
    index['reference']={'audio':False,'lip_sync':False}
    boundaries=ledger(plan)
    index['continuity']='review' if any(row['issues'] for row in boundaries) else 'pass'
    for i,s in enumerate(plan['shots']):
        folder=out/s['id']
        folder.mkdir()
        frames=range(s['start'],s['end']+1)
        subprocess.run([ffmpeg,'-v','error','-n','-framerate',str(plan['fps']),'-start_number',str(s['start']),
            '-i',str(frame_dir/'%04d.png'),'-frames:v',str(len(frames)),'-an','-c:v','libx264','-crf','16',
            '-pix_fmt','yuv420p','-movflags','+faststart',str(folder/'preview.mp4')],check=True)
        for lang,txt in zip(('zh','en'),prompts(plan,s)):
            (folder/f'prompt_{lang}.txt').write_text(txt+'\n',encoding='utf8')
        row=dict(id=s['id'],first=s['start'],last=s['end'],references=[],issues=boundaries[i]['issues'])
        if 'timing' in s: row['timing']=s['timing']
        if level!='minimal':
            refs=reference_frames(s)
            mid=(s['start']+s['end'])//2
            if mid not in {f for _,f in refs}: refs.append(('middle',mid))
            for label,f in sorted(refs,key=lambda pair:pair[1]):
                shutil.copyfile(frame_dir/f'{f:04d}.png',folder/(label+'.png'))
                item=dict(frame=f,rgb=label+'.png')
                if rich:
                    draw_pose(folder/(label+'_pose.png'),plan,joints(plan,s,f))
                    item['pose']=label+'_pose.png'
                    if label!='middle':
                        entry=items[s['id']][label]
                        require(entry['frame']==f,'Wrong control frame')
                        item['masks']={}
                        for k,name in enumerate(a['id'] for a in plan['actors']):
                            src=controls/s['id']/f'{label}_actor{k+1:02}.png'
                            require(src.relative_to(controls).as_posix()==entry['masks'][name],'Unexpected mask path')
                            shutil.copyfile(src,folder/src.name)
                            item['masks'][name]=src.name
                        z=controls/s['id']/(label+'_depth.png')
                        require(z.read_bytes()[24]==16,'Expected PNG16')
                        shutil.copyfile(z,folder/z.name)
                        item['depth']=z.name
                row['references'].append(item)
        if rich:
            write(folder/'pose.json',dict(bones=BONES,frames=[dict(frame=f,people=joints(plan,s,f)) for f in frames]))
        if level=='full':
            write(folder/'camera.json',[dict(frame=f,**camera_state_at(s,f)) for f in frames])
            write(folder/'performance.json',dict(beat=s.get('beat'),actors=plan['actors'],checks=s.get('checks',[])))
            write(folder/'continuity.json',boundaries[i])
        row['files']=sorted(p.relative_to(out).as_posix() for p in folder.iterdir())
        index['shots'].append(row)
    if level=='full': write(out/'storyboard.json',plan)
    write(out/'manifest.json',index)
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.rglob('*')):
            if f.is_file(): z.write(f,f.relative_to(out).as_posix())
    return archive


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('plan',type=Path)
    cli.add_argument('render',type=Path)
    cli.add_argument('out',type=Path)
    cli.add_argument('--level',choices=LEVELS,default='standard')
    cli.add_argument('--controls',type=Path)
    cli.add_argument('--ffmpeg',default='ffmpeg')
    args=cli.parse_args()
    print(package(load(args.plan),args.render,args.out,args.level,args.controls,args.ffmpeg))

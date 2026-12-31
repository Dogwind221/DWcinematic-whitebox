"""Translate a photographic choice into Blender-ready numerical tracks."""
import math
from copy import deepcopy

from camera_motion import basis, camera_at, _segment_box, vec
from geometry_qa import in_frame, obstacles
from performance import state_at
from storyboard import validate
from styles import choose, PRESETS

# Wide / relationship / reaction lenses, angle, travel, offset, aperture, height
OPTICS = {
    'fanhua':   ((38,58,75), 24,.085,.082,2.0,1.22),
    'poetic':   ((35,44,58), 18,0,.15,4.8,1.46),
    'action':   ((24,32,42), 31,.16,.05,6.3,.96),
    'suspense': ((36,52,80), 28,.11,.11,2.6,1.67),
    'ensemble': ((30,38,50), 14,.03,.035,8.,1.77),
    'dialogue': ((35,45,60), 16,.04,.075,4.,1.53),
    'neutral':  ((32,40,50), 0,0,0,5.6,1.48),
}
# Key source position, key/fill/rim watts, warm/cool palette, exposure
RIGS = {
    'fanhua':   ((-3.88,1.20,2.73),675,132,320,(1,.69,.43),(.48,.72,1),.25),
    'poetic':   ((3.6,1.4,3.5),510,170,180,(.76,.88,1),(1,.86,.67),.32),
    'action':   ((-2.9,-2,4),710,145,500,(.86,.91,1),(1,.76,.55),0),
    'suspense': ((3.5,.8,2.45),490,82,230,(.54,.77,1),(1,.74,.46),.06),
    'ensemble': ((-3,-2,4),460,260,220,(1,.9,.8),(.82,.94,1),0),
    'dialogue': ((2,-2,3),420,232,200,(1,.88,.75),(.78,.86,1),0),
    'neutral':  ((-2,-2,4),460,250,180,(1,1,1),(1,1,1),0),
}
LOCKS={'camera','lens','motion','focus','lights'}
LIGHT_FIELDS=('lights','ambient','practical_color','exposure','look')
SHOT_FIELDS=('loc','aim','lens','move','focus','fstop')


def lighting(style, center):
    source,key,fill,rim,warm,cool,ev=RIGS[style]
    _,ambient,size,*_=PRESETS[style]
    def light(name,p,e,s,c):
        return dict(id=name,position=[round(p[i]+center[i],4) for i in range(3)],
                    target=[center[0],center[1],center[2]+1.25],energy=e,size=s,color=list(c))
    return dict(ambient=ambient,exposure=ev,practical_color=list(warm),
                look='AgX - Medium High Contrast' if style in ('suspense','fanhua') else 'None',
                lights=[light('Key',source,key,size*.65,warm),
                        light('Sky',[0,-4.3,4],fill,5,(1,.97,.94)),
                        light('Edge',[-source[0]*.84,1.87,2.56],rim,size*.52,cool)])


def apply_locks(plan, locks):
    by_id={s['id']:s for s in plan['shots']}
    for item in locks:
        name,_,key=item.rpartition('.')
        if key not in LOCKS or (name and (name not in by_id or key=='lights')):
            raise ValueError('Unknown lock '+item)
        dest=by_id[name] if name else plan
        dest['locks']=sorted(set(dest.get('locks',[]))|{key})
    for obj in [plan,*plan['shots']]:
        if set(obj.get('locks',[]))-LOCKS or (obj is not plan and 'lights' in obj.get('locks',[])):
            raise ValueError('Invalid storyboard locks')


def compose(plan, style, locks=()):
    out=validate(plan)
    style=choose(style,out.get('genre',''),out.get('script',''))
    out['style']=style
    apply_locks(out,locks)
    global_locks=set(out.get('locks',[]))
    if 'lights' not in global_locks:
        centers=list(state_at(out,1)[0].values())
        center=[sum(p['origin'][i] for p in centers)/len(centers) for i in range(3)]
        # Keep key and rim on the occupied side of the rear wall.
        if out.get('layout'):
            center[1]=min(center[1],1.85)
        out.update(lighting(style,center))
    boxes=obstacles(out)
    for index,shot in enumerate(out['shots']):
        locked=global_locks|set(shot.get('locks',[]))
        lens_set,angle,travel,shift,aperture,height=OPTICS[style]
        method=shot.get('method',{})
        travel*=method.get('travel',1.)
        shift=method.get('shift',shift)
        aperture=method.get('aperture',aperture)
        a,b=shot['start'],shot['end']
        frames=sorted({a,(a+b)//2,b,*shot.get('key_frames',[])})
        poses={f:state_at(out,f)[0] for f in frames}
        names=shot['subjects']
        lead=shot.get('focus_actor',shot.get('lead',names[0]))
        if lead not in names: lead=names[0]
        heads=[p[n]['head'] for p in poses.values() for n in names]
        x,y,z=[(min(v[i] for v in heads)+max(v[i] for v in heads))*.5 for i in range(3)]
        stage=shot.get('framing','wide' if not index else 'close' if len(names)==1 else 'group')
        k={'wide':0,'group':1,'close':2}[stage]
        if 'focus' not in locked:
            shot['fstop']=aperture
            cues=shot.get('timing',{}).get('cues',{})
            switch=cues.get('reaction_peak',b)
            other=method.get('focus_to',lead)
            if other not in names: raise ValueError('Focus transition outside subjects')
            shot['focus']={'keyframes':[dict(frame=f,position=list(p[other if f>=switch else lead]['head']))
                                        for f,p in poses.items()]}
        # Legacy paths and solver channels are coupled. Freeze both for motion locks.
        fixed=bool(locked & {'motion','camera'}) or ('lens' in locked and bool(shot.get('move')))
        if 'lens' not in locked and not (fixed and shot.get('move')):
            shot['lens']=lens_set[k]
        if fixed: continue
        shot.pop('move',None)
        span=max((p-q).length for p in heads for q in heads)
        width=max([9.35,4.65,2.22][k],span*1.76+.68)
        width*=method.get('width',1.)
        if 'include_point' in shot:
            anchor=shot['include_point']
            width=max(width,math.dist(anchor,[x,y,z])*2.6,6.1)
            z=min(z,anchor[2]+.52)
        sign=-1 if (k==0 or (k==2 and x>=0)) else 1
        # Move toward the speaking partner's side, leave space along the look.
        dx=shot.get('look_side',sign)
        aspect=out['resolution'][0]/out['resolution'][1]
        for step,(rotation,scale) in enumerate(((angle,1),(-angle,1),(angle*.45,1.14),(0,1.32))):
            r=math.radians(sign*rotation)
            w=width*scale
            dist=w*shot['lens']/36
            off=w*shift*dx if not step else 0
            aim=[x+off*math.cos(r),y+off*math.sin(r),z-[.03,.23,.092][k]]
            h=height if k!=2 else height*.42+z*.58
            def point(t):
                slide=(t-.5)*w*.13 if style=='action' else 0
                d=dist*(1-travel*t)
                return [x+math.sin(r)*d+slide,y-math.cos(r)*d,h]
            shot.update(loc=[point(0),point(1)],aim=[aim,aim[:]])
            if all(_safe(shot,f,p,names,aspect,boxes) for f,p in poses.items()): break
    return validate(out)


def _safe(shot,frame,poses,names,aspect,boxes):
    pos,aim,lens=camera_at(shot,frame)
    if 'include_point' in shot and not in_frame(
            vec(shot['include_point']),pos,basis(pos,aim),lens,aspect,.11):
        return False
    for check in shot.get('checks',[]):
        if check['type']=='gesture' and check['frame']==frame:
            hand=poses[check['actor']]['hand_'+check['hand']]
            if not in_frame(hand,pos,basis(pos,aim),lens,aspect,.075): return False
            if any(_segment_box(pos,hand,v['min'],v['max']) is not None for v in boxes): return False
    for name in names:
        head=poses[name]['head']
        if not in_frame(head,pos,basis(pos,aim),lens,aspect,.155): return False
        if any(_segment_box(pos,head,v['min'],v['max']) is not None for v in boxes): return False
    return True


def restyle(plan,style='auto',mode='preserve',locks=()):
    if mode not in ('preserve','suggest','recompose'): raise ValueError('Unknown edit mode')
    original=validate(deepcopy(plan))
    apply_locks(original,locks)
    if mode=='preserve': return original,None,[]
    proposed=compose(original,style,locks)
    changes=[]
    def compare(a,b,fields,scope):
        for key in fields:
            if a.get(key)!=b.get(key):
                changes.append(dict(scope=scope,field=key,before=a.get(key),after=b.get(key)))
    compare(original,proposed,LIGHT_FIELDS,'scene')
    for a,b in zip(original['shots'],proposed['shots']):
        compare(a,b,SHOT_FIELDS,a['id'])
    if mode=='suggest': return original,proposed,changes
    return proposed,None,changes

"""Lightweight planted steps and readable hand silhouettes."""
import math
from camera_motion import vec, mix, ease_apply

GESTURES=('raise','stop','offer','chest')


def reference_frames(shot):
    result=[('first',shot['start']),('last',shot['end'])]
    peaks=sorted({c['frame'] for c in shot.get('checks',[]) if c['type'] in ('gesture','hand_contact')
                  and shot['start']<c['frame']<shot['end']})
    if 'timing' in shot:
        cues=shot['timing']['cues']
        peaks=sorted(set(peaks)|{f for key,f in cues.items()
                     if key in ('reaction_peak','gaze_set','arrival','touch','transfer','withdraw') and shot['start']<f<shot['end']})
    elif shot.get('beat',{}).get('reaction'):
        mid=(shot['start']+shot['end'])//2
        if mid not in peaks and shot['start']<mid<shot['end']: peaks.append(mid)
    return result+[(f'peak_{i:02}',f) for i,f in enumerate(sorted(peaks),1)]


def gait(actor, frame, h, origin, forward, right, up, sit, scalar_track):
    """For each swing, the opposite foot stays at its last landing."""
    if sit: return None
    for a,b in zip(actor.get('path',[]),actor.get('path',[])[1:]):
        if not a['frame']<frame<b['frame']: continue
        start,end=vec(a['position']),vec(b['position'])
        delta=end-start
        length=math.hypot(delta[0],delta[1])
        if length<.015: continue
        count=max(2,math.ceil(length/(.165*h))+1)
        step=(frame-a['frame'])*count/(b['frame']-a['frame'])
        i=int(step)
        t=step-i
        swing=1 if i%2==0 else -1
        lift=math.sin(math.pi*t)**2
        def lateral(f):
            angle=math.radians(scalar_track(actor.get('facing'),f,'yaw',actor.get('yaw',0)))
            return vec([math.cos(angle),-math.sin(angle),0])
        def plant(j,side):
            # Land at the middle of the next support phase. Both feet close at the end.
            fraction=max(0.,min(1.,(j+1.5)/count))
            if j<0: fraction=0.
            if j>=count-2: fraction=1.
            anchor=mix(start,end,fraction)
            axis=lateral(a['frame']+fraction*(b['frame']-a['frame']))
            return anchor+axis*(side*h*.069)+up*(h*.031)
        feet={}
        for side in (-1,1):
            if side==swing:
                pos=mix(plant(i-2,side),plant(i,side),ease_apply('inout',t))
                pos=pos+up*(min(.046*h,length*.14)*lift)
            else:
                pos=plant(i-1,side)
            feet[side]=pos
        weight=-swing*math.sin(math.pi*t)
        lead=(feet[1]-feet[-1]-right*(.138*h)).dot(forward)
        return feet,weight,max(-.34,min(.34,lead)),lift
    return None


def gesture_weight(event,frame):
    if 'hold_until' in event:
        up=(frame-event['start'])/(event['peak']-event['start'])
        down=(event['end']-frame)/(event['end']-event['hold_until'])
        return ease_apply('inout',max(0,min(1,up,down)))
    t=(frame-event['start'])/max(1,event['end']-event['start'])
    return ease_apply('inout',max(0,min(1,t/.36,(1-t)/.29)))


def gesture_point(event,frame,shoulder,hand,forward,right,up,h,sign):
    kind=event['kind']
    strength=gesture_weight(event,frame)
    x,y,z={'stop':(.044,.30,.045),'raise':(.174,.061,.246),
           'offer':(.014,.305,-.094),'chest':(-.118,.126,-.032)}[kind]
    dst=shoulder+(forward*y+right*(sign*x)+up*z)*h
    return mix(hand,dst,strength)+right*(sign*h*.033*math.sin(strength*math.pi))


# (weight shift, forward lean, shoulder lift, head pitch, brow lift, breath)
# Linear distances are fractions of height. Positive pitch looks down.
REACTIONS={
    'hesitate':(-.011,-.018,.009,.094,.032,.43),
    'listen':(.009,.021,.002,.059,.044,.79),
    'tense':(-.006,.008,.021,.037,-.051,1.36),
    'release':(.009,-.012,-.012,.075,.012,1.42),
    'nod':(.002,.012,.001,.20,.011,.9),
    'guard':(-.018,-.024,.012,-.045,.039,.55),
}


def reaction(actor,frame):
    event=next((e for e in actor.get('reactions',[]) if e['start']<=frame<=e['end']),None)
    if not event or frame in (event['start'],event['end']): return (0.,0.,0.,0.,0.,1.)
    kind=event['kind']
    t=(frame-event['start'])/(event['end']-event['start'])
    def envelope(delay):
        return event.get('amount',1.)*ease_apply('inout',max(0,min(1,(t-delay)/.32,(1-t)/.31)))
    w,l,s,p,b,r=REACTIONS[kind]
    pitch=envelope(.04) if kind!='nod' else math.sin(t*math.pi)**4*event.get('amount',1.)
    return (w*envelope(.18),l*envelope(.13),s*envelope(.08),p*pitch,b*envelope(0),
            1+(r-1)*envelope(0))


def infer_reaction(source):
    import re
    for clause in re.split('[，。！？；]',source):
        if re.search('没|未|不|别|禁止|仿佛|好像',clause): continue
        for kind,pattern in [('nod','点头|点了点头'),('hesitate','迟疑|犹豫|迟了一拍'),
                             ('listen','倾听|侧耳|认真听'),('tense','紧张|绷紧'),
                             ('release','松了口气|松了一口气|放松下来'),('guard','警觉|警惕')]:
            if re.search(pattern,clause): return kind
    return None

"""Scripted blocking and pose solver, independent of Blender.

World axes are XYZ (metres). Actors face local +Y. Tracks use output frames.
A single actor pose includes explicit feet, knees, hips, shoulders, elbows,
hands, neck, head, eyes and gaze so the renderer and QA share one source.
"""
import math
from acting import gait, gesture_point, gesture_weight, reaction
from camera_motion import vec, Vector, path_at, mix, ease_apply

UP = Vector((0,0,1))


def norm(v, fallback):
    return v.normalized() if v.length > 1e-6 else fallback


def scalar_track(keys, frame, field, default):
    if not keys:
        return default
    keys=[k for k in keys if field in k]
    if not keys: return default
    if frame <= keys[0]['frame']:
        return keys[0][field]
    for a,b in zip(keys, keys[1:]):
        if frame <= b['frame']:
            t = (frame-a['frame'])/(b['frame']-a['frame'])
            return mix(a.get(field,default),b.get(field,default),ease_apply('inout',t))
    return keys[-1].get(field,default)


def point_track(keys, frame, default):
    return path_at(keys,frame) if keys else vec(default)


def actor_origin(actor, frame):
    return point_track(actor.get('path'),frame,actor['position'])


def active_event(events, frame):
    return next((e for e in reversed(events or []) if e['start'] <= frame <= e['end']), None)


def target_point(target, actors, frame):
    if isinstance(target,str):
        actor=actors[target]
        height=actor.get('height',1.72)
        seat=scalar_track(actor.get('posture'),frame,'sit',0)
        return actor_origin(actor,frame)+UP*(height*.92-seat*height*.18)
    return vec(target)


def bend_joint(a,b,l1,l2,hint):
    """Two-segment IK with reach clamping and user-defined bend plane."""
    delta=b-a
    direction=norm(delta,UP)
    d=max(abs(l1-l2)+.0001,min(l1+l2-.0001,delta.length))
    end=a+direction*d
    along=(l1*l1-l2*l2+d*d)/(2*d)
    fallback=UP.cross(direction)
    if fallback.length<1e-6: fallback=Vector((1,0,0)).cross(direction)
    perpendicular=norm(hint-direction*hint.dot(direction),fallback.normalized())
    return a+direction*along+perpendicular*math.sqrt(max(0,l1*l1-along*along)),end


def pose(actor, actors, frame, fps):
    h=actor.get('height',1.72)
    origin=actor_origin(actor,frame)
    before=actor_origin(actor,frame-.5)
    after=actor_origin(actor,frame+.5)
    velocity=(after-before)*fps
    speed=math.hypot(velocity[0],velocity[1])
    yaw=math.radians(scalar_track(actor.get('facing'),frame,'yaw',actor.get('yaw',0)))
    forward=Vector((math.sin(yaw),math.cos(yaw),0))
    if actor.get('face_path') and speed > .05:
        forward=norm(Vector((velocity[0],velocity[1],0)),forward)
    right=Vector((forward[1],-forward[0],0))
    sit=max(0.,min(1.,scalar_track(actor.get('posture'),frame,'sit',0)))
    lean=scalar_track(actor.get('posture'),frame,'lean',0)
    breathing=scalar_track(actor.get('posture'),frame,'breath',1)
    shift,anticipate,lift_shoulder,pitch,_,resp=effects=reaction(actor,frame)
    phase_time=frame/fps+actor.get('time_offset',0.)
    breath=.008*h*breathing*resp*math.sin(2*math.pi*phase_time*.28)
    natural=actor.get('performance')=='natural'
    gait_state=gait(actor,frame,h,origin,forward,right,UP,sit,scalar_track) if natural else None
    phase=2*math.pi*frame/fps*1.4
    stride=min(h*.16,speed*.16)*(1-sit)
    bob=abs(math.sin(phase))*stride*.10
    hip=origin+UP*(h*(.53-.18*sit)+bob)
    chest=hip+UP*(h*.235+breath)+forward*(lean*h*.12)
    torso=forward
    shoulder_axis=right
    if natural:
        delay=scalar_track(actor.get('facing'),frame-fps*.14,'yaw',actor.get('yaw',0))
        lag=math.radians(delay)-yaw
        rhythm=phase_time*1.91+actor.get('phase',0)
        weight=math.sin(rhythm)*.42
        lead=0.
        lift=0.
        if gait_state:
            feet,weight,lead,lift=gait_state
        weight+=scalar_track(actor.get('posture'),frame,'weight',0)
        twist=.42*lag+lead*.45+.024*math.cos(rhythm)
        torso=forward*math.cos(twist)+right*math.sin(twist)
        shoulder_axis=right*math.cos(twist)-forward*math.sin(twist)+UP*(weight*.045)
        hip=origin+right*(h*.024*weight)+UP*(h*(.514-.164*sit+.009*lift))
        if gait_state:
            ceiling=[]
            for sign,foot in feet.items():
                dx=hip+right*(sign*h*.069)-foot
                ceiling.append(foot[2]+math.sqrt(max(0.,(.499*h)**2-dx[0]**2-dx[1]**2)))
            hip=hip-UP*max(0,hip[2]-min(ceiling))
        chest=hip+UP*(h*.245+breath*.57)+torso*(lean*h*.12+min(speed,1.5)*.023)-right*(h*.012*weight)
    hip=hip+right*(shift*h)
    chest=chest+right*(shift*h*.64)+torso*(anticipate*h)+UP*(lift_shoulder*h*.48)
    neck=chest+UP*(h*.09)+torso*(anticipate*h*.42)
    head=neck+UP*(h*.07)
    event=active_event(actor.get('attention'),frame)
    target=target_point(event['target'],actors,frame) if event else head+forward*2
    desired=norm(target-head,forward)
    # Eyes lead the head, which settles with a short smooth turn.
    t=ease_apply('inout',min(1.,(frame-event['start'])/max(1,event.get('turn_frames',fps*.35)))) if event else 0.
    if event and 'from' in event:
        initial=norm(target_point(event['from'],actors,frame)-head,forward)
    else:
        earlier=[e for e in actor.get('attention',[]) if event and e['end']<event['start']]
        initial=norm(target_point(earlier[-1]['target'],actors,frame)-head,forward) if earlier else forward
    if event and event.get('turn_frames')==0: t=1.
    if natural and event:
        # Rotate along the shortest arc even when the gaze reverses.
        theta=math.atan2(initial[0],initial[1])
        delta=(math.atan2(desired[0],desired[1])-theta+math.pi)%(2*math.pi)-math.pi
        theta+=delta*t
        look=norm(Vector((math.sin(theta),math.cos(theta),mix(initial[2],desired[2],t))),forward)
    else:
        look=norm(mix(initial,desired,t),forward)
    # Limit head rotation relative to body and allow eyes an additional offset.
    lateral=look.dot(right)
    frontal=look.dot(forward)
    angle=max(-1.45,min(1.45,math.atan2(lateral,frontal)))
    head_forward=norm(forward*math.cos(angle)+right*math.sin(angle)+UP*max(-.55,min(.55,look[2])),forward)
    if pitch:
        head_forward=norm(head_forward-UP*pitch,forward)
        head=head+torso*(pitch*h*.038)
    head_right=norm(head_forward.cross(UP),right)
    eye_weight=.60
    if natural and event and event.get('lead_eyes'):
        # Ease the eye target in first. The head and shoulders catch up on separate clocks.
        eye_weight*=ease_apply('inout',min(1.,(frame-event['start'])/max(1,fps*.105)))
    eye_forward=norm(mix(head_forward,desired,eye_weight),head_forward)
    blink=1.0
    for blink_frame in actor.get('blinks',[]):
        blink=min(blink,max(.12,min(1.,abs(frame-blink_frame)/max(1.,fps*.08))))
    p={'expression':effects,'origin':origin,'hip':hip,'chest':chest,'neck':neck,'head':head,
       'body_forward':forward,'torso_forward':torso,'head_forward':head_forward,'eye_forward':eye_forward,
       'head_right':head_right,'blink':blink,'sit':sit,'attention':event['target'] if event else None}
    for side,sign in [('L',-1),('R',1)]:
        shoulder=chest+shoulder_axis*(sign*h*.135)+UP*(lift_shoulder*h*.52)
        p['shoulder_'+side]=shoulder
        swing=math.sin(phase)*stride*sign*.6
        hand=shoulder-UP*(h*.31)+forward*swing+right*(sign*h*.025)
        if natural:
            swing=-lead*sign*.36 if gait_state else math.sin(rhythm+.38*sign)*.012
            hand=shoulder-UP*(h*.325)+torso*(swing+.038)+right*(sign*h*.018)
        if sit:
            hand=mix(hand,hip+forward*h*.24+right*(sign*h*.11)+UP*h*.04,sit)
        gesture=active_event(actor.get('gestures',{}).get(side),frame)
        if gesture:
            hand=gesture_point(gesture,frame,shoulder,hand,torso,right,UP,h,sign)
        event=active_event(actor.get('hands',{}).get(side),frame)
        if event:
            hold=vec(event['target'])
            w=ease_apply('inout', min(1.,(frame-event['start'])/max(1,event.get('blend',fps*.25))))
            if event.get('release',False):
                w=min(w,ease_apply('inout',(event['end']-frame)/max(1,event.get('withdraw',event.get('blend',fps*.25)))))
            hand=mix(hand,hold,w)
            if 'grip' in event: p['grip_'+side]=event['grip']*w
        hint=forward*(-1)+right*sign*.25
        if natural:
            hint=hint-UP*.42
        if gesture and not event:
            w=gesture_weight(gesture,frame)
            hint=mix(hint,UP*(-1.4)+right*sign*.65+torso*.28,w)
            p['palm_'+side]=(gesture['kind'],w)
        elbow,hand=bend_joint(shoulder,hand,h*.176,h*.176,hint)
        p['elbow_'+side],p['hand_'+side]=elbow,hand
        hip_side=hip+right*(sign*h*.075)
        lift=max(0.,math.cos(phase+sign*math.pi/2))*stride*.45
        foot=origin+right*(sign*h*.08)+forward*(math.sin(phase)*stride*sign+sit*h*.23)+UP*(.055+lift)
        if natural and not sit:
            hip_side=hip+right*(sign*h*.069)
            foot=feet[sign] if gait_state else origin+right*(sign*h*.069)+UP*(h*.031)
        knee,foot=bend_joint(hip_side,foot,h*.25,h*.25,forward)
        p['hip_'+side],p['knee_'+side],p['foot_'+side]=hip_side,knee,foot
    return p


def prop_position(prop, poses, frame):
    owner=active_event(prop.get('ownership'),frame)
    if owner:
        return poses[owner['actor']]['hand_'+owner.get('hand','R')]+vec(owner.get('offset',[0,0,0]))
    return point_track(prop.get('path'),frame,prop['position'])


def state_at(plan,frame):
    actors={a['id']:a for a in plan['actors']}
    poses={name:pose(actor,actors,frame,plan['fps']) for name,actor in actors.items()}
    props={prop['id']:prop_position(prop,poses,frame) for prop in plan.get('props',[])}
    return poses,props

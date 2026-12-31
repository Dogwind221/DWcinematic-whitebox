"""Schedule performance, camera and cuts on one integer frame clock."""
from math import ceil, isfinite

from storyboard import require

MODES = ('auto', 'tight', 'linger', 'off')
CAMERAS = ('follow', 'still', 'continuous')
# Timing choices in seconds. These are directing defaults, not measured actor data.
REST = {'hesitate': .34, 'nod': .26, 'release': .48, 'tense': .19,
        'listen': .33, 'guard': .14}
REASONS = {'hesitate': '让迟疑先出现，再跟随回望', 'nod': '等点头回正再切',
           'tense': '留出身体绷紧的反应', 'listen': '停在听者身上',
           'release': '等肩膀放下，保留呼吸余韵', 'guard': '在警觉后短停'}


def seconds(v, key):
    require(type(v) in (int, float) and isfinite(v) and 0 <= v <= 30,
            'Expected 0–30 seconds for '+key)
    return v


def schedule(b, fps, style, default, mode, react, gesture, walk):
    """Return absolute length and relative frame offsets. Never change a locked duration."""
    require(mode in MODES, 'Unknown rhythm')
    duration = seconds(b.get('seconds', default), 'seconds')
    require(.5 <= duration <= 30, 'Beat length outside .5–30 seconds')
    gaze = b.get('target') is not None
    turn = b['action'] == 'turn' and gaze
    fixed = 'seconds' in b
    delay = seconds(b.get('delay', .34 if turn else .09), 'delay')
    if mode == 'off':
        require(not set(b).intersection(('tail','listener_lag','camera_timing','pause')),
                'Timing overrides require rhythm')
        return round(duration*fps), None
    require('delay' not in b or gaze, 'delay needs a gaze target')
    if 'pause' in b:
        pause=round(fps*seconds(b['pause'],'pause'))
        body=dict(b)
        body.pop('pause')
        body['_prepared']=True
        if gaze: body.setdefault('delay',0.)
        if fixed: body['seconds']=(round(duration*fps)-pause)/fps
        n,t=schedule(body,fps,style,default,mode,react,gesture,walk)
        require(n+pause<=fps*30,'Pause and action exceed 30 seconds')
        if gesture: t['cues']['gesture_start']=0
        if walk: t['cues']['walk_start']=0
        t['cues']={k:v+pause for k,v in t['cues'].items()}
        t['cues']['pause_end']=pause
        t['settle']+=pause
        if t['camera']=='follow':
            t['move_start']+=pause
            t['move_end']+=pause
        elif t['camera']=='continuous': t['move_end']+=pause
        t['reason']='先保留明示停顿，再执行动作'
        return n+pause,t
    camera = b.get('camera_timing', 'follow')
    require(camera in CAMERAS, 'Invalid camera_timing')
    partner = react and b.get('listener', b['actor']) != b['actor']
    require('listener_lag' not in b or partner, 'listener_lag requires another reacting actor')
    factor = {'tight': .62, 'linger': 1.55}.get(mode,
             {'action': .62, 'fanhua': 1.3, 'poetic': 1.48, 'suspense': 1.12}.get(style, 1.))
    rest = REST.get(react, .29 if gaze else .2 if walk or gesture else .35)
    tail = round(fps*seconds(b.get('tail', rest*factor), 'tail'))
    lag = round(fps*seconds(b.get('listener_lag', .10*factor), 'listener_lag'))
    if turn and 'delay' not in b:
        delay = (.42 if react == 'hesitate' else .24)*factor
    wait = round(delay*fps) if gaze else 0
    turn_time = max(1, round(.38*fps))
    # Include preparation, readable response, recovery, then a separate cut handle.
    prep = max(0, round(.1*fps*factor)) if react in ('nod','release','listen') else 0
    if b.get('_prepared'): prep=0
    active_sec = max(.6, default-.27)
    if react == 'nod' and not walk and not gesture and not gaze: active_sec = .70
    if react == 'release': active_sec = max(active_sec, 1.26)
    if gesture and partner: active_sec = max(active_sec, 1.44)
    need = max(2, wait+turn_time if gaze else 0, round(fps*active_sec)+prep)
    if partner:
        need = max(need, ceil((lag+max(2,round(.5*fps))+1)/(.64 if gesture else 1)))
    n = round(duration*fps) if fixed else 1+need+tail
    require(n <= 30*fps, 'Timing exceeds 30 seconds, split the beat')
    last = n-1
    # Keep explicit overrides strict. Scale automatic holds for very short shots.
    if fixed:
        must = max(2, (wait if 'delay' in b else 0)+1 if gaze else 0)
        if partner and 'listener_lag' in b:
            must = max(must, ceil((lag+2)/(.64 if gesture else 1)))
        if 'tail' not in b: tail = min(tail, last//3, max(0,last-must))
    done = last-tail
    require(done >= 2, 'Tail leaves too little time for action')
    if 'delay' not in b: wait = min(wait, max(0,done//2))
    require(wait < done, 'No time for gaze after delay')
    cues = {}
    if gaze:
        cues.update(look=wait, gaze_set=wait+min(turn_time,done-wait))
    if walk: cues['arrival'] = done
    if gesture:
        # A one-frame peak must land on the plateau, even at low frame rates.
        cues['gesture'] = ceil(.36*done)
    if react:
        start, finish = min(prep,done//3), done
        if partner:
            signal = cues.get('gesture', cues.get('look', 0))
            start = signal+lag
            if 'listener_lag' not in b: start = min(start,done-2)
            require(signal <= start <= done-2, 'Not enough frames for listener reaction')
        elif react == 'hesitate' and turn:
            finish = min(done, max(2,wait+round(fps*.14)))
        cues.update(reaction_start=start, reaction_peak=(start+finish)//2, reaction_end=finish)
    if gaze and not fixed and not (walk or gesture):
        # Without an authored length the next shot can follow the gaze settling.
        done = max(cues['gaze_set'], cues.get('reaction_end',0), round(.62*fps))
        last = done+tail
        n = last+1
    onset = (0 if walk else cues.get('look',0) if gaze else
             cues.get('reaction_start',0) if not gesture else 0)
    begin = min(done-1,onset+round(fps*.065))
    stop = done
    if camera == 'follow' and b['action']=='hold' and not (walk or gaze or gesture or react):
        camera = 'still'
    if camera == 'continuous': begin,stop = 0,last
    if camera == 'still': begin,stop = 0,0
    reason = REASONS.get(react, '等人物到位' if walk else '等视线落定' if gaze
                         else '读清手势再切' if gesture else '保持人物关系')
    return n, dict(mode=mode, fixed=fixed, camera=camera, move_start=begin, move_end=stop,
                   settle=done, tail_frames=tail, reason=reason, cues=cues)


def apply_timing(s, timing):
    """Persist shot-local decisions as global frame numbers, shared by all consumers."""
    if not timing: return
    base = s['start']
    t = dict(timing)
    t['cues'] = {k:base+v for k,v in timing['cues'].items()}
    for key in ('move_start','move_end','settle'): t[key] += base
    t['cut_after'] = s['end']
    s['timing'] = t
    s['key_frames'] = sorted({t['cues'][key] for key in ('gesture','reaction_peak','gaze_set','arrival')
                              if key in t['cues']})


def check(s):
    if 'timing' not in s: return
    t = s['timing']
    require(isinstance(t,dict) and isinstance(t.get('cues'),dict) and
            t.get('camera') in CAMERAS and t.get('mode') in MODES[:-1], 'Invalid timing')
    a,b = s['start'],s['end']
    cues = t['cues']
    require(all(type(f) is int and a <= f <= b for f in
                [t.get(k) for k in ('move_start','move_end','settle','cut_after')]+list(cues.values())),
            'Timing outside shot')
    require(t['cut_after']==b and t.get('tail_frames')==b-t['settle'] and
            all(f <= t['settle'] for f in cues.values()), 'Timing and cut disagree')
    m,n = t['move_start'],t['move_end']
    require((m==n==a if t['camera']=='still' else
             (m==a and n==b) if t['camera']=='continuous' else m<n<=t['settle']),
            'Invalid camera window')
    for keys in (('look','gaze_set'),('reaction_start','reaction_peak','reaction_end')):
        if any(k in cues for k in keys):
            require(all(k in cues for k in keys) and all(cues[k]<cues[j] for k,j in zip(keys,keys[1:])),
                    'Missing or unordered performance cues')
    beat=s.get('beat',{})
    if beat.get('listener') and beat.get('listener')!=beat.get('actor') and 'gesture' in cues:
        require(cues.get('reaction_start',-1)>=cues['gesture'], 'Listener anticipates gesture')
    require(not s.get('move'), 'Remove generated timing before adding a custom move')

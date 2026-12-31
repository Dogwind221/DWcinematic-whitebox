"""Small, conservative Chinese stage-direction reader. Preserve exact source spans."""
import re
from styles import affirmative

QUOTED = re.compile(r'“[^”]*”|「[^」]*」|『[^』]*』|‘[^’]*’|\x27[^\x27]*\x27|"[^"]*"')
HOLD = re.compile(r'(?:还没|尚未|仍未|没有|未曾)放下(?:左|右)?手|(?:仍然|依旧|还|仍)举着(?:左|右)?手')
PAUSE = re.compile(r'(?:沉默|停顿|静默|停住|停了|等了|停留)(?:了|约)?(\d+(?:\.\d+)?|[一二两三四五六七八九十]+|半)秒(半?)')
VERBS = r'回头|转头|转身|看向|望向|认出|抬手|举手|伸手|抬起|点头|松了|绷紧|走近|坐下|靠近'


def stage(s):
    return QUOTED.sub(' ',s)


def split_text(script):
    # A quote may include sentence terminators, commands or actor names.
    start=0
    for m in re.finditer(QUOTED.pattern+r'|[。！？!?；;\n]+',script):
        if QUOTED.fullmatch(m[0]):
            rest=script[m.end():]
            if re.match(r'[，。！？、；,.!?]|却|但又|但是',rest) or not (m[0][-2] in '。！？!?' or re.match(r'[^，。！？]{1,3}(?:说|问|回答|沉默|点头|转头|看向|抬手)',rest)):
                continue
        part=script[start:m.end()].strip()
        if part: yield part
        start=m.end()
    if script[start:].strip(): yield script[start:].strip()


def numeric(word):
    if word=='半': return .5
    if word[0].isdigit(): return float(word)
    if '十' in word:
        a,b=word.split('十',1)
        return 10*(numeric(a) if a else 1)+(numeric(b) if b else 0)
    if len(word)!=1: raise ValueError('Ambiguous written time, supply a brief')
    return '零一二三四五六七八九'.index(word.replace('两','二'))


def clean_cast_text(script):
    s=stage(script)
    # Keep the grammatical subject, discarding adverbs directly before verbs.
    s=re.sub(r'(?:才|就|便|又|马上|立即|终于|随即|缓缓|慢慢|忽然|突然|轻轻|随后|也|却|立刻)+(?='+VERBS+r')','',s)
    return re.sub(r'(^|[，。！？、；：,:\s])(?:回头|转头|转身)(?=看向|望向)',r'\1',s)


def units(script,cast):
    # Split an initiating gesture from another actor's turn, retaining source slices.
    for part in split_text(script):
        plain=QUOTED.sub(lambda m:' '*len(m[0]),part)
        begin=0
        for match in re.finditer('[，,；]',plain):
            a,b=plain[begin:match.start()],plain[match.end():]
            owner=next((n for n in cast if n in a),None)
            if owner and re.search('抬手|抬起|举手|伸手|举起',affirmative(a)) and any(
                    n!=owner and b.strip().startswith(n) for n in cast) and re.search('回头|转头|转身',affirmative(b)):
                yield part[begin:match.end()].strip(),False
                begin=match.end()
                break
        yield part[begin:].strip(),bool(begin)


def parse(source,cast,infer):
    raw=stage(source)
    text=affirmative(raw)
    b=infer(raw,cast)
    b['source']=source
    # Prefer a subject in the acting clause over a person in a subordinate clause.
    verb={'turn':'回头|转头|转身','notice':'认出|相认|重逢','approach':'靠近|走近'}
    if b['action'] in verb:
        m=re.search(verb[b['action']],text)
        clause=re.split('[，,:：]',text[:m.start()])[-1]
        owner=[n for n in cast if clause.strip().startswith(n)]
        if len(owner)==1:
            b['actor']=owner[0]
            if b['action'] in ('turn','notice'):
                others=[n for n in cast if n!=owner[0]]
                named=[n for n in others if n in text[m.end():]]
                if len(named)==1 or len(others)==1: b['target']=(named or others)[0]
                elif len(others)>1: b['target']=None
    if re.search('握手|握了握手',raw) and not re.search('没有|并未|不|没|未|想象|拒绝',raw):
        if len(cast)==2:
            b.update(action='hold',handshake=next(n for n in cast if n!=b['actor']),target=None,framing='group')
    if HOLD.search(raw):
        clause=re.split('[，,]',raw[:HOLD.search(raw).start()])[-1]
        n=next((n for n in cast if clause.strip().startswith(n)),None)
        b['hold_from']=n or (cast[0] if len(cast)==1 else '?')
    pause=PAUSE.search(raw)
    if pause and not re.search('没有|并未|不曾|并不|不要|没|未|不',raw[max(0,pause.start()-2):pause.start()]):
        duration=numeric(pause[1])+(.5 if pause[2] else 0.)
        if b.get('handshake'):
            raise ValueError('Split the pause and handshake into separate beats')
        if re.search(VERBS+'|迟疑|警觉|放松|倾听',raw[pause.end():]):
            b['pause']=duration
        elif not re.search(VERBS,raw[:pause.start()]):
            b.update(action='hold',seconds=duration,camera_timing='still')
    return b


def link_actions(plan,notes,beats):
    """Carry a planted gesture through an explicit next-shot overlap."""
    actors={a['id']:a for a in plan['actors']}
    shots=plan['shots']
    for i,(s,b,d) in enumerate(zip(shots,beats,notes['decisions'])):
        raw=stage(b['source'])
        d['dialogue']=[m[0][1:-1] for m in QUOTED.finditer(b['source'])]
        d['observed']=raw.strip()
        d['depends_on']=shots[i-1]['id'] if i and (b.get('hold_from') or b.get('pause') or
                       s['beat']['reaction'] or b['action']=='turn') else None
        if d['dialogue'] and re.search('没事|没关系|很好', ''.join(d['dialogue'])):
            d['interpretation']='可能在安抚或掩饰，需结合后续可见动作复核'
        if b.get('handshake'):
            plan_contact(plan,s,b['handshake'],b.get('hand','R'),b.get('other_hand','R'))
        if not b.get('interaction') and re.search('拥抱|搀扶|后退|递给|握住|追上|抢走',raw):
            notes['review'].append(s['id']+' 复杂走位或接触尚需核对，必要时手写动作轨迹')
        if not b.get('hold_from'): continue
        owner=b['hold_from']
        events=[(hand,e) for hand,items in actors.get(owner,{}).get('gestures',{}).items()
                for e in items if i and shots[i-1]['start']<=e['start']<=shots[i-1]['end']]
        if '左手' in raw or '右手' in raw:
            events=[v for v in events if v[0]==('L' if '左手' in raw else 'R')]
        if len(events)!=1:
            notes['review'].append(s['id']+' 未找到唯一可延续的上一镜手势，请补充动作与左右手')
            continue
        hand,e=events[0]
        if any(x['start']<=s['end'] and x['end']>=s['start']
               for x in actors[owner]['gestures'][hand]):
            raise ValueError('Held hand already has a new gesture')
        t=s.get('timing',{})
        cues=t.get('cues',{})
        until=cues.get('gaze_set',cues.get('reaction_peak',(s['start']+s['end'])//2))
        if until>=s['end']: raise ValueError('Leave recovery frames for the held gesture')
        original=next(c['frame'] for c in shots[i-1]['checks'] if c['type']=='gesture' and c['actor']==owner)
        e.update(peak=original,hold_until=until,end=min(s['end'],until+max(3,round(plan['fps']*.36))))
        prior=shots[i-1]
        prior['checks'].append(dict(type='gesture',actor=owner,hand=hand,kind=e['kind'],frame=prior['end']))
        if owner in s['subjects']:
            s['checks'].append(dict(type='gesture',actor=owner,hand=hand,kind=e['kind'],frame=s['start']))
        s['carry']=d['carry']=dict(actor=owner,hand=hand,until=until,release=e['end'],from_shot=prior['id'])
        d['cut']='保留上镜手势，等回应出现再收手'
        if 'timing' in prior:
            prior['timing']['reason']='手势保持到下一镜'
            prior['timing']['held_across_cut']=True
        if t:
            t['settle']=max(t['settle'],e['end'])
            t['tail_frames']=s['end']-t['settle']
            t['cues'].update(held_until=until,hand_release=e['end'])
            s['key_frames']=sorted(set(s.get('key_frames',[]))|{until,e['end']})


def plan_contact(plan, shot, other, side, other_side):
    """Solve a reachable palm meeting, retaining an air gap for the hand volumes."""
    import math
    from performance import state_at, actor_origin
    from camera_motion import vec
    from storyboard import require
    people={a['id']:a for a in plan['actors']}
    a,b=shot['lead'],other
    require(a!=b and {a,b}<=set(shot['subjects']), 'Show both participants for a handshake')
    require(side in ('L','R') and other_side in ('L','R'),'Unknown contact hand')
    first=shot['start']
    last=shot.get('timing',{}).get('settle',shot['end'])
    require(last-first>=7,'Handshake needs at least 8 active frames')
    peak=first+round((last-first)*.46)
    hold=first+round((last-first)*.64)
    xy=[actor_origin(people[n],first) for n in (a,b)]
    gap=math.dist(*xy)
    require(.62<=gap<=1.06,'Handshake requires reachable staging, set positions 0.62–1.06 m apart')
    axis=(xy[1]-xy[0]).normalized()
    center=(xy[0]+xy[1])*.5+vec([0,0,.58*min(people[n]['height'] for n in (a,b))])
    for n,m,sign,h in [(a,b,-1,side),(b,a,1,other_side)]:
        actor=people[n]
        require(all(math.dist(actor_origin(actor,f),actor_origin(actor,first))<.001 for f in (peak,last)),
                'Finish approach before contact')
        require(not any(e['start']<=last and e['end']>=first for e in actor['gestures'].get(h,[])),
                'Resolve conflicting gesture before contact')
        begin=first+(1 if sign==1 else 0)
        actor.setdefault('hands',{}).setdefault(h,[]).append(dict(start=begin,end=last,
                target=list(center+axis*(sign*.036)),blend=peak-begin,release=True,withdraw=last-hold))
    shot['key_frames']=sorted(set(shot.get('key_frames',[]))|{peak,hold})
    for f in range(peak,hold+1):
        pose=state_at(plan,f)[0]
        distance=math.dist(pose[a]['hand_'+side],pose[b]['hand_'+other_side])
        require(.04<=distance<=.095,'Hand contact out of reach. Bring the actors closer or reorient them')
    for f in (peak,hold):
        shot['checks'].append(dict(type='hand_contact',actor=a,other=b,hand=side,other_hand=other_side,
                                   frame=f,tolerance=.095))
    shot['beat']['handshake']=other
    if 'timing' in shot:
        shot['timing']['cues'].update(contact=peak,release_start=hold)
        shot['timing']['reason']='双方手掌接近并保持，松手后再切'

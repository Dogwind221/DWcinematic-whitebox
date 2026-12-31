"""Evidence-gated staging choices. Numbers are design parameters, not film measurements."""
import re
from shot_search import search
from styles import affirmative


def retrieve(source,shot,style,enabled):
    beat=shot['beat']
    text=affirmative(source)
    pair=beat['listener'] and beat['listener']!=beat['actor'] and beat['listener'] in shot['subjects']
    quiet=beat['reaction']=='hesitate' or re.search('迟了|迟疑|犹豫|停顿|沉默',text)
    query=text+(' 多人 反应 停顿' if pair else ' 迟疑 停顿' if quiet else '')
    kind=beat.get('interaction')
    if beat.get('interrupt'): query=text+' 打断 多人 群像 抢话'
    if kind: query=text+{'support':' 照顾 搀扶 照料','handoff':' 递交 交接','embrace':' 拥抱 亲密'}[kind]
    if '告别' in text: query+=' 离别'
    match=search(query or shot['intent'],style=style,limit=8 if enabled else 2)
    by_file={r['reference']:r for r in match['results']}
    def use(file,reason,**params):
        ref='references/'+file+'.md'
        hit=by_file.get(ref)
        if not hit or not hit['evidence'] or not hit['primary_matches']: return False
        shot['method']=dict(reference=ref,reason=reason,matched=hit['primary_matches'],
                            timecodes=hit['evidence'][0]['timecodes'],**params)
        return True
    if enabled and not re.search('仿佛|想象|假如|要是|没有重逢|未曾认出|没有沉默|没有停顿',text):
        if kind=='handoff':
            use('witnessed-handoff-and-first-duty','手与接收者同框，交接时稳住视点',width=.83,travel=0.,shift=.02,aperture=5.6)
        elif kind=='support':
            use('return-to-dust-labor-care','稳定同框看清支撑与回应',width=.88,travel=0.,shift=.025,aperture=4.5)
        elif kind=='embrace':
            use('journey-axis-and-intimate-distance','保持接触方向，保留两侧肩线',width=.82,travel=.28,shift=.02)
        elif beat.get('interrupt'):
            use('single-location-ensemble-blocking','同框保留被打断者，转折后交给回应者',width=1.07,travel=.3,focus_to=beat['listener'],aperture=4.5)
        elif '告别' in text and not re.search('没有|并未|不曾',text):
            use('departure-reaction-and-residual-space','为离场后留下的空间保留余量',width=1.18,travel=0.)
        elif pair:
            use('ensemble-depth-and-held-reactions','同框保留发起者与回应者，动作到位后换焦',
                width=1.09,travel=.32,aperture=4.5,focus_to=beat['listener'])
        elif len(shot['subjects'])>=2 and re.search('认出|故人|重逢|久别|多年未见|相认',text):
            use('asymmetric-recognition-and-return','先交代距离和双方目线，避免过早压缩关系空间',
                width=1.10,travel=.45,shift=.036,aperture=4.)
        elif quiet:
            use('grandmaster-action-memory','保留犹豫和等待，动作启动前留出视线方向',
                width=1.06,travel=.46,shift=.103)
        elif len(shot['subjects'])==1 and re.search('孤独|孤立|失落|疏离',text):
            use('camel-livelihood-care-night-space-and-isolation','降低人物占比，让周围空间可读',
                width=1.32,travel=0.,shift=.14)
        elif len(shot['subjects'])>=2 and re.search('群体压力|权力|席位|阵营',text):
            use('power-geometry-in-ensemble-conflict','保持多人基准构图，比较人物站位与朝向',
                width=1.12,travel=0.,aperture=5.6)
        if 'method' not in shot and style=='fanhua' and shot['framing']=='close' and text.strip():
            ref='references/fanhua-case.md'
            if ref in match['default_style']:
                shot['method']=dict(reference=ref,reason='偏轴留出目光方向，近景突出注意目标',
                                    shift=.112,aperture=2.4)
    if 'method' in shot:
        m=shot['method']
        if 'focus_actor' in shot: m.pop('focus_to',None)
        if m['reference'] in by_file:
            row=by_file[m['reference']]
            match['results']=[row]+[r for r in match['results'] if r is not row]
    match['results']=match['results'][:2]
    return match

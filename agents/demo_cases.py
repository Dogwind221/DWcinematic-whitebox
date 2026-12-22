"""Five original micro-scenes exercising a shared storyboard contract."""
import json
from pathlib import Path

FPS=12
END=36
def key(frame,value): return {'frame':frame,'position':value}
def event(start,end,target,**kw): return dict(start=start,end=end,target=target,**kw)
def actor(name,pos,yaw,gray,**kw):
    return dict(id=name,position=pos,yaw=yaw,gray=gray,**kw)
def block(name,p,size,material='concrete',**kw):
    return dict(id=name,position=p,size=size,material=material,**kw)
def shot(name,start,end,cam,aim,lens,subjects,intent,**kw):
    return dict(id=name,start=start,end=end,loc=[cam,cam],aim=[aim,aim],lens=lens,
                subjects=subjects,intent=intent,move={'type':'static'},**kw)
def lighting(intensity=650):
    return [
        dict(id='side',position=[-3,-3,4],target=[0,0,1.1],energy=intensity,size=3),
        dict(id='edge',position=[2,3,3.4],target=[0,0,1.1],energy=intensity*.8,size=2.2),
        dict(id='bounce',position=[3,-3,2.2],target=[0,0,1],energy=intensity*.25,size=3.5)]
def room():
    return [
       block('floor',[0,0,-.13],[16,16,.25],'floor'),
       block('back wall',[0,4.7,1.7],[13,.25,3.4],'plaster'),
       block('back base trim',[0,4.52,.12],[13,.12,.22],'wood'),
       block('pillar left',[-3.4,2.9,1.7],[.48,.48,3.4]),
       block('pillar right',[3.4,2.9,1.7],[.48,.48,3.4]),
       block('lintel',[0,2.9,3.25],[7.3,.5,.33]),
       block('wall panel left',[-2.6,4.52,1.8],[2.1,.1,1.65],'metal'),
       block('wall panel right',[2.6,4.52,1.8],[2.1,.1,1.65],'metal'),
    ]
def plan(title,script,actors,shots,assets=None,props=None,ambient=.3,energy=650):
    return dict(version=1,title=title,script=script,fps=FPS,resolution=[480,270],
                actors=actors,shots=shots,assets=room() if assets is None else assets,
                props=props or [],ambient=ambient,lights=lighting(energy))
def _generate():
    reunion=[
        actor('Lin',[-1.35,0,0],-95,.38,path=[key(1,[-1.35,0,0]),key(10,[-.95,0,0]),key(19,[-.95,0,0]),key(36,[-.95,0,0])],
              facing=[{'frame':1,'yaw':90},{'frame':10,'yaw':83}],
              attention=[event(1,8,[0,2,1.4]),event(9,36,'Yu',turn_frames=7)],blinks=[20]),
        actor('Yu',[1.1,.45,0],-100,.66,attention=[event(1,13,[0,2,1.3]),event(14,36,'Lin',turn_frames=6)],
              posture=[{'frame':1,'breath':.9},{'frame':24,'breath':.35}],blinks=[14,32]),
    ]
    a=[
        shot('R01',1,18,[.15,-5.3,1.45],[0,.2,1.1],43,['Lin','Yu'],'从入口发现故人'),
        shot('R02',19,36,[.1,-3.4,1.55],[.08,.15,1.38],52,['Lin','Yu'],'两人认出后，仍保持距离'),
    ]
    a[1]['move']={'type':'dolly','distance':.22,'framing':0}
    station=room()+[block('awning edge',[0,1.9,2.8],[8,.55,.15],'metal'),
                    block('bench',[0,3.3,.45],[2.7,.55,.16],'wood'),
                    block('bench foot L',[-1,3.3,.2],[.13,.4,.4],'metal'),
                    block('bench foot R',[1,3.3,.2],[.13,.4,.4],'metal')]
    yield '01_reunion',plan('檐下重逢','檐下，林从一侧走近，先认出余。余迟了一拍回望。两人停在原处，谁也没有进一步靠近。',reunion,a,station,ambient=.18,energy=470)

    suspense=[
        actor('Xu',[-.65,.1,0],65,.36,attention=[event(1,10,[1.4,1,1.1]),event(11,36,'Gate',turn_frames=4)],
              posture=[{'frame':1,'lean':0},{'frame':16,'lean':.25}],blinks=[16]),
        actor('Gate',[1.15,1.25,0],-128,.62,attention=[event(1,17,[-2,1,1.5]),event(18,36,'Xu',turn_frames=5)],
              path=[key(1,[1.15,1.25,0]),key(17,[1.15,1.25,0]),key(30,[.7,.85,0]),key(36,[.7,.85,0])])
    ]
    s=[shot('S01',1,18,[-1.9,-4.9,1.65],[0,.7,1.13],42,['Xu'],'从近处遮挡边缘发现对方'),
       shot('S02',19,36,[.4,-3.5,1.52],[.45,.7,1.35],49,['Xu','Gate'],'对方转头，疑虑成为双向')]
    s[0]['move']={'type':'truck','distance':.4,'framing':0}
    barriers=room()+[block('partial screen',[-1.95,.85,1.2],[.36,1.15,2.4],'metal'),
                     block('counter',[2.25,.9,.52],[1.1,1.4,1.04],'wood')]
    yield '02_suspense',plan('隔门','许在隔断边向内看，守门人开始没有注意他。守门人转头并走近半步，两人互相看清。',suspense,s,barriers,ambient=.12,energy=540)

    # Same handoff point, stable ownership switch on frame 22.
    group=[
        actor('A',[-.78,0,0],90,.35,attention=[event(1,12,'B'),event(13,36,'C',**{'from':'B'})],
              hands={'R':[event(10,36,[0,-.12,1.13],blend=8,release=True)]}),
        actor('B',[.78,0,0],-90,.62,attention=[event(1,17,'A'),event(18,36,'C',**{'from':'A'})],
              hands={'L':[event(14,36,[0,-.12,1.13],blend=8)]}),
        actor('C',[0,1.15,0],180,.49,attention=[event(1,16,'A'),event(17,36,'B',**{'from':'A'})],
              posture=[{'frame':1,'lean':0},{'frame':24,'lean':.4}],blinks=[19])]
    g=[shot('G01',1,18,[.05,-5.8,1.8],[0,.5,1.13],48,['A','B','C'],'第三人看着双方交涉'),
       shot('G02',19,36,[.1,-3.8,1.6],[0,.43,1.22],53,['A','B','C'],'递出文件，注意转向接收者')]
    g[1]['key_frames']=[22,28]
    card=block('document',[-.72,-.3,1.1],[.18,.025,.25],'paper',
               ownership=[dict(start=1,end=21,actor='A',hand='R'),dict(start=22,end=36,actor='B',hand='L')])
    yield '03_ensemble',plan('第三份意见','三人站在公共大厅。甲把文件递给乙，丙看着交接，甲乙再看向丙，等他的意见。',group,g,props=[card])

    action=[
        actor('Runner',[-1.8,.25,0],90,.4,face_path=True,
              path=[key(1,[-1.8,.25,0]),key(16,[.15,.25,0]),key(28,[1.64,.25,0]),key(36,[1.64,.25,0])],
              attention=[event(1,36,[2.8,.25,1.2])],
              hands={'R':[event(26,36,[2.13,.25,1.16],blend=6)]}),
        actor('Keeper',[2.45,.25,0],-90,.65,attention=[event(1,36,'Runner')],
              hands={'L':[event(24,36,[2.13,.25,1.16],blend=6)]})]
    path=[key(1,[-1.8,.25,0]),key(16,[.15,.25,0])]
    t=[shot('A01',1,16,[-1.65,-4.8,1.46],[-.55,.25,1.05],44,['Runner'],'侧跟追踪奔赴路线'),
       shot('A02',17,36,[1.15,-5.0,1.55],[1.15,.25,1.13],50,['Runner','Keeper'],'到达入口，伸手接触')]
    t[0]['move']={'type':'follow','target_path':path}
    t[1]['key_frames']=[29,33]
    corridor=room()+[block('gate post',[2.75,1.25,1.5],[.25,.35,3],'metal'),
                     block('gate header',[2,1.25,2.95],[1.8,.35,.18],'metal')]
    yield '04_action',plan('最后一程','跑者沿走廊赶到守门人身边，步伐逐渐停止，二人伸手在入口相接。',action,t,corridor,energy=850)

    literary=[
        actor('Waiter',[0,0,0],180,.42,attention=[event(1,12,[0,-3,1.45]),event(13,36,[2,3,1.6],turn_frames=10)],
              posture=[{'frame':1,'sit':0,'breath':.7},{'frame':15,'sit':1,'breath':.5},{'frame':36,'sit':1,'lean':.22,'breath':.3}],blinks=[8,23])]
    l=[shot('L01',1,18,[-2,-5.7,1.55],[0,.35,1.05],43,['Waiter'],'坐下，等待成为动作'),
       shot('L02',19,36,[.3,-3.2,1.25],[0,.05,1.08],52,['Waiter'],'视线从门口回到空处')]
    l[1]['move']={'type':'dolly_zoom','distance':.34,'framing':0}
    chair=[block('seat',[0,.13,.51],[.62,.58,.11],'wood'),
           block('chair back',[0,.4,.9],[.62,.08,.66],'wood')]
    for x in [-.24,.24]:
        for y in [-.08,.32]: chair.append(block(f'chair leg {x} {y}',[x,y,.24],[.07,.07,.48],'metal'))
    yield '05_poetic',plan('空位','候车者独自坐下，凝视门口片刻，随后看向另一边。空椅与重复的空间说明等待仍在继续。',literary,l,room()+chair+[block('empty seat',[1.45,1.15,.48],[.68,.6,.13],'wood'),block('empty seat pedestal',[1.45,1.15,.22],[.16,.16,.44],'metal')],ambient=.2,energy=450)


def generate():
    checks = {
        '01_reunion': [[{'type':'attention','actor':'Lin','target':'Yu','frame':18}], [{'type':'attention','actor':'Yu','target':'Lin','frame':30}]],
        '02_suspense': [[{'type':'attention','actor':'Xu','target':'Gate','frame':16}], [{'type':'attention','actor':'Gate','target':'Xu','frame':30}]],
        '03_ensemble': [[{'type':'attention','actor':'C','target':'A','frame':12}], [{'type':'hand_contact','actor':'A','hand':'R','other':'B','other_hand':'L','frame':22,'tolerance':.12,'allow_step':True}, {'type':'attention','actor':'B','target':'C','frame':28}]],
        '04_action': [[{'type':'at_position','actor':'Runner','target':[.15,.25,0],'frame':16}], [{'type':'hand_contact','actor':'Runner','hand':'R','other':'Keeper','other_hand':'L','frame':33,'tolerance':.1}]],
        '05_poetic': [[{'type':'seated','actor':'Waiter','frame':18}], [{'type':'attention','actor':'Waiter','target':[2,3,1.6],'frame':30}]],
    }
    for name, project in _generate():
        for shot, conditions in zip(project['shots'],checks[name]):
            shot['checks']=conditions
        yield name,project


if __name__=='__main__':
    import sys
    root=Path(sys.argv[1])
    root.mkdir(exist_ok=True,parents=True)
    for name,project in generate():
        out=root/name;out.mkdir(exist_ok=True)
        (out/'storyboard.json').write_text(json.dumps(project,ensure_ascii=False,indent=2),encoding='utf-8')
        (out/'script.md').write_text('# '+project['title']+'\n\n'+project['script']+'\n',encoding='utf-8')

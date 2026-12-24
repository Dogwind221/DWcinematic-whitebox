"""Make independent offline A/B packets. Never share key.json with a viewer."""
from pathlib import Path
import argparse
import json
import random
from zipfile import ZipFile

FORM = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<title>短片观看记录</title>
<style>
body{font:17px/1.65 system-ui;color:#eee;background:#191b1e;max-width:940px;margin:4vw auto;padding:1rem}
video{display:block;width:100%}h1{font-size:1.55rem}h2{font-size:1.1rem;color:#f2cf8a}
select,button,textarea{font:inherit;padding:.4em;border:0;border-radius:.25rem}
label{display:block;margin:1rem 0}textarea{display:block;width:95%}button{background:#f2cf8a;cursor:pointer}
</style>
<h1>短片观看记录 · CODE</h1>
<p>请独立看完 A、B，按第一印象作答。看不出来可以直接说明。页面离线使用，不收集姓名。</p>
<h2>A</h2><video controls playsinline src="A.mp4"></video>
<h2>B</h2><video controls playsinline src="B.mp4"></video>
<form>
<label>地点在哪里？两个人先后做了什么，最后距离如何？<textarea name="story" required></textarea></label>
<div id="questions"></div>
<label>哪一个瞬间让你改变判断？请写出版本和大致秒数。<textarea name="why" required></textarea></label>
<button>保存匿名反馈</button></form>
<script>
const q=['哪版更容易辨认地点？','哪版更能看出谁先注意到谁？','哪版人物与背景更容易分辨？','哪版的停顿更打动你？','总体偏好哪版？']
q.forEach((t,i)=>{const label=document.createElement('label');label.textContent=t
const s=document.createElement('select');s.required=true;s.name='q'+i
for(const a of ['','A','B','相当','无法判断'])s.add(new Option(a||'请选择',a))
label.append(s);document.querySelector('#questions').append(label)})
document.querySelector('form').onsubmit=e=>{e.preventDefault()
const response={id:'CODE',answers:Object.fromEntries(new FormData(e.target))}
const a=document.createElement('a')
a.href=URL.createObjectURL(new Blob([JSON.stringify(response,null,2)],{type:'application/json'}))
a.download='CODE.json';a.click()}
</script></html>"""


def prepare(control, skill, dest, count=4):
    if count < 2:
        raise ValueError('At least two packets required')
    dest.mkdir(parents=True,exist_ok=False)
    orders=[i%2 for i in range(count)]
    random.SystemRandom().shuffle(orders)
    key={}
    for i,reverse in enumerate(orders):
        code='R%02d'%(i+1)
        key[code]='A' if reverse else 'B'
        with ZipFile(dest/(code+'.zip'),'x') as packet:
            for name,path in [('A.mp4',skill if reverse else control),
                              ('B.mp4',control if reverse else skill)]:
                packet.writestr(name,path.read_bytes())
            packet.writestr('index.html',FORM.replace('CODE',code))
    (dest/'key.json').write_text(json.dumps(key,indent=2),encoding='utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('control',type=Path)
    parser.add_argument('skill',type=Path)
    parser.add_argument('dest',type=Path)
    parser.add_argument('--count',type=int,default=4)
    prepare(**vars(parser.parse_args()))

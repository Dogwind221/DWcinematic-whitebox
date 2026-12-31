from pathlib import Path
from copy import deepcopy
import json
import sys
import unittest
import tempfile
from unittest.mock import patch
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'agents'))
from audition import audition,options
from continuity import ledger,issues_between,project_report,resume
from acting import reaction,infer_reaction,REACTIONS
from performance import state_at
from director import direct
from storyboard import validate,load
from video_package import package,joints,prompts
from geometry_qa import inspect


def scene(name='street'):
    root=ROOT/'examples/audition'
    return direct((root/(name+'.txt')).read_text(encoding='utf8'),
                  json.loads((root/(name+'.json')).read_text(encoding='utf8')))[0]


class Camera(unittest.TestCase):
    def test_nine(self):
        p=scene()
        saved=deepcopy(p)
        selected,rows=audition(p)
        self.assertEqual(p,saved)
        self.assertFalse(inspect(selected)['issues'])
        self.assertEqual(len(rows),4)
        for r in rows:
            self.assertEqual(len(r['rejected'])+len(r['feasible']),9)
            self.assertEqual(len(r['shortlist']),3)
            self.assertEqual(len({str(c['shot']['loc']) for c in r['shortlist']}),3)
        self.assertEqual(rows[2]['shortlist'][0]['metrics']['hand_near_face'],0)
        self.assertEqual(selected['actors'],p['actors'])

    def test_protect(self):
        p=scene()
        s=p['shots'][0]
        s['locks']=['lens']
        self.assertEqual({c['lens'] for _,c in options(p,s)},{s['lens']})
        p['locks']=['camera']
        self.assertEqual(list(options(p,s)),[('original',s)])
        p['locks']=[]
        s['move']={'type':'static'}
        self.assertEqual(list(options(p,s)),[('original',s)])

    def test_no_view(self):
        p=scene()
        p['assets'].append(dict(id='wall',size=[80,.2,20],position=[0,-2,1]))
        with self.assertRaisesRegex(ValueError,'no safe candidate'): audition(p)


class Acting(unittest.TestCase):
    def test_envelope(self):
        for kind in REACTIONS:
            a={'reactions':[dict(kind=kind,start=3,end=19)]}
            self.assertEqual(reaction(a,3),reaction({},5))
            self.assertEqual(reaction(a,19),reaction({},5))
            self.assertNotEqual(reaction(a,11),reaction({},5))
        self.assertIsNone(infer_reaction('她没有点头。'))
        self.assertEqual(infer_reaction('他松了一口气。'),'release')

    def test_listener(self):
        p=scene()
        s=p['shots'][2]
        f=(s['start']+s['end'])//2
        poses=state_at(p,f)[0]
        self.assertGreater(poses['何澈']['expression'][2],.01)
        self.assertEqual(poses['苏宁']['palm_R'][0],'stop')
        self.assertNotIn('palm_R',poses['何澈'])

    def test_invalid(self):
        p=scene()
        p['actors'][1]['reactions'][0]['amount']=9
        with self.assertRaises(ValueError): validate(p)


class Match(unittest.TestCase):
    def test_cut_negatives(self):
        a=ledger(scene())[0]['end']
        b=deepcopy(a)
        b['side']*=-1
        b['actors']['苏宁']['position'][0]+=2
        b['actors']['苏宁']['hand_R'][2]+=1
        a['props']['p']=dict(owner='苏宁',hand='L',position=[0,0,1])
        b['props']['p']=dict(owner='苏宁',hand='R',position=[0,0,1])
        self.assertEqual({r['kind'] for r in issues_between(a,b)},
                         {'axis','position','hand_jump','ownership'})
        self.assertNotIn('axis',{r['kind'] for r in issues_between(a,b,True)})

    def test_resume(self):
        a,b=scene(),scene('next')
        before=deepcopy(b)
        a['set_state']={'door':'open'}
        a['props']=[dict(id='key',position=[0,0,1],size=[.02]*3,
                        ownership=[dict(actor='苏宁',hand='R',start=1,end=a['shots'][-1]['end'])])]
        c=resume(a,b)
        self.assertEqual(b,before)
        self.assertEqual(c['props'][0]['ownership'][0]['hand'],'R')
        self.assertEqual(c['set_state'],a['set_state'])
        self.assertEqual(c['lights'],a['lights'])
        self.assertFalse(issues_between(ledger(a)[-1]['end'],ledger(c)[0]['start']))

    def test_intentional(self):
        a,b=scene(),scene('next')
        r=project_report([(a,'match',''),(b,'carry','')])
        self.assertEqual([s['status'] for s in r],['pass','pass'])
        b['locks']=['lights']
        r=project_report([(a,'match',''),(b,'carry','')])
        self.assertIn('lights',[v['subject'] for v in r[1]['issues']])
        with self.assertRaises(ValueError): project_report([(a,'match',''),(b,'cut','')])
        self.assertEqual(project_report([(a,'match',''),(b,'cut','次日')])[1]['status'],'pass')


class Delivery(unittest.TestCase):
    def test_projection(self):
        p=scene()
        shot=p['shots'][2]
        data=joints(p,shot,shot['checks'][0]['frame'])
        for n in shot['subjects']:
            self.assertTrue(0<data[n]['head'][0]<p['resolution'][0])
            self.assertTrue(0<data[n]['head'][1]<p['resolution'][1])
        zh,en=prompts(p,shot)
        self.assertIn('示意',zh)
        self.assertIn('palm',en)

    def test_minimal_standard(self):
        p=direct('甲点头。',{'cast':['甲'],'fps':8})[0]
        p['resolution']=[100,100]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'frames').mkdir()
            (root/'storyboard.json').write_text(json.dumps(p),encoding='utf8')
            for f in range(1,p['shots'][-1]['end']+1):
                Image.new('RGB',(100,100)).save(root/'frames'/f'{f:04d}.png')
            with patch('video_package.subprocess.run',side_effect=lambda args,**kw:Path(args[-1]).write_bytes(b'stub')):
                for n in ['minimal','standard']:
                    target=root/n
                    self.assertTrue(package(p,root,target,n).is_file())
                    self.assertEqual((target/'R01/peak_01.png').exists(),n=='standard')
                    with self.assertRaises(ValueError): package(p,root,target,n)
                with self.assertRaises(ValueError): package(p,root,root/'other','control')

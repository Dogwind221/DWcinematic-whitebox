from copy import deepcopy
from pathlib import Path
import json
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
EXAMPLES=ROOT/'examples/director'
sys.path.insert(0,str(ROOT/'agents'))
from cinematography import restyle
from director import direct
from geometry_qa import inspect
from scene_assets import assemble
from shot_score import revise
from storyboard import load
from styles import choose, PRESETS


def sample(name='platform',**options):
    return direct((EXAMPLES/(name+'.txt')).read_text(encoding='utf8'),**options)


class Direction(unittest.TestCase):
    def test_three_scripts(self):
        for name,style,cast,component in [('platform','fanhua',2,'canopy'),
                    ('meeting','suspense',3,'conference'),('cafe','poetic',1,'counter')]:
            p,d=sample(name)
            self.assertEqual((p['layout'],d['style'],len(p['actors'])),(name,style,cast))
            self.assertFalse(inspect(p)['issues'])
            self.assertTrue(any(k.startswith(component) for k in d['assets']))
            self.assertFalse(d['uncovered'])
            for s,b in zip(p['shots'],d['decisions']):
                self.assertEqual(p['script'][slice(*b['span'])],b['source'])
                self.assertEqual(s['lens'],b['cinematography']['lens'])
                refs=b['style_references']+[x['reference'] for x in b['candidates']]
                for ref in refs: self.assertTrue((ROOT/ref).is_file(),ref)

    def test_attention_order(self):
        p,d=sample('meeting')
        self.assertEqual([(b['actor'],b['target']) for b in d['decisions'][1:]],
                         [('许南','周扬'),('程宁','许南')])
        self.assertEqual(len(p['shots'][-1]['subjects']),3)
        p,d=sample()
        self.assertGreater(p['actors'][1]['attention'][0]['start'],p['shots'][1]['start'])
        self.assertNotIn('path',p['actors'][1])

    def test_negations(self):
        self.assertEqual(choose('auto','','她没有逃跑，也没能重逢，仍在等待。'),'poetic')
        self.assertEqual(choose('auto','','慢动作，心跳放慢。'),'neutral')
        p,d=direct('林没有回头。她没有靠近。',dict(cast=['林']))
        self.assertFalse(p['actors'][0]['attention'])
        self.assertNotIn('path',p['actors'][0])

    def test_brief(self):
        data=json.loads((EXAMPLES/'platform.brief.json').read_text(encoding='utf8'))
        p,d=sample(brief=data)
        self.assertEqual(d['interpretation']['objective'],data['objective'])
        self.assertEqual(d['beat_source'],'brief')
        self.assertEqual(d['decisions'][1]['reveal'],data['beats'][1]['reveal'])
        data['beats'].pop()
        self.assertTrue(sample(brief=data)[1]['uncovered'])
        data['beats'].reverse()
        with self.assertRaises(ValueError): sample(brief=data)

    def test_composable(self):
        ext=[dict(type='rail',at=[1,2,0],priority='C')]
        self.assertEqual(assemble('hall',ext)[-1]['priority'],'C')
        with self.assertRaises(ValueError): assemble('hall',[dict(type='__init__',at=[0,0,0])])
        with self.assertRaises(ValueError): direct('站台。会议室。')
        with self.assertRaises(ValueError): direct('甲转头。',dict(cast=['甲'],beats=[
            dict(actor='甲',action='look',source='甲转头。',target='乙')]))

    def test_path_and_focus(self):
        text='两个人停下。甲走近。甲再走近。'
        p,d=direct(text,dict(cast=['甲','乙'],positions={'甲':[-2,0,0]},
            beats=[dict(source='两个人停下。',actor='甲',action='establish',focus='乙'),
                   dict(source='甲走近。',actor='甲',action='approach',destination=[-1.5,0,0]),
                   dict(source='甲再走近。',actor='甲',action='approach')]))
        self.assertEqual(d['decisions'][0]['cinematography']['focus'],'乙')
        path=p['actors'][0]['path']
        self.assertEqual(path[0]['position'],[-2,0,0])
        self.assertGreater(path[-1]['position'][0],-1.5)
        self.assertFalse(inspect(p)['issues'])

    def test_seat_in_frame(self):
        p,d=sample('cafe')
        self.assertEqual(d['decisions'][1]['target'],p['shots'][2]['include_point'])
        p['shots'][2]['include_point']=[100,0,0]
        self.assertGreater(inspect(p)['counts']['out_of_frame'],0)


class Styles(unittest.TestCase):
    def test_authored(self):
        p,_=sample()
        saved=deepcopy(p)
        self.assertEqual(restyle(p,'neutral'),(p,None,[]))
        q,preview,changes=restyle(p,'neutral','suggest')
        self.assertEqual(q,saved)
        self.assertEqual(p,saved)
        self.assertEqual(preview,restyle(p,'neutral','recompose')[0])
        self.assertEqual(preview['actors'],saved['actors'])
        self.assertEqual(preview['assets'],saved['assets'])
        for field in ['lights','loc','lens','aim','fstop']:
            self.assertTrue(any(c['field']==field for c in changes),field)

    def test_locks_and_revision(self):
        p,_=sample()
        q,_,_=restyle(p,'action','recompose',['R01.camera','R02.lens','lights','focus'])
        self.assertEqual(q['shots'][0]['loc'],p['shots'][0]['loc'])
        self.assertEqual(q['shots'][1]['lens'],p['shots'][1]['lens'])
        self.assertEqual(q['lights'],p['lights'])
        self.assertEqual(q['shots'][1]['fstop'],p['shots'][1]['fstop'])
        report=dict(shots=[dict(recommendations=[dict(type='widen',shot='R02',factor=.6),
                    dict(type='exposure',shot='R01',factor=.8)])])
        self.assertEqual(q,revise(q,report))
        with self.assertRaises(ValueError): restyle(p,locks=['R99.lens'])

    def test_profiles(self):
        p,_=sample()
        optics=set()
        rigs=set()
        for name in PRESETS:
            q,_,_=restyle(p,name,'recompose')
            optics.add(tuple(s['lens'] for s in q['shots']))
            rigs.add(json.dumps(q['lights']))
        self.assertEqual(len(optics),len(PRESETS))
        self.assertEqual(len(rigs),len(PRESETS))

    def test_five_previous_stories(self):
        for path in sorted((ROOT/'agents/fixtures').glob('*.json')):
            p=load(path)
            q,_,_=restyle(p,'fanhua','recompose')
            self.assertFalse(inspect(q)['issues'],path)
            for a,b in zip(q['shots'],p['shots']):
                for key in ('id','start','end','subjects','checks'):
                    self.assertEqual(a.get(key),b.get(key))

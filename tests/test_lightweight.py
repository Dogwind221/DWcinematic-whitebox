import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'agents'))
from acting import reference_frames
from director import direct
from geometry_qa import inspect
from performance import state_at
from resource_monitor import apply_budget, choose_budget, disk_guard, probe
from scene_assets import COMPONENTS, LAYOUTS, assemble
from set_pieces import CUES
from storyboard import validate
from shot_score import evaluate


def sample(n):
    return direct((ROOT/'examples/lightweight'/(n+'.txt')).read_text(encoding='utf8'))[0]


class Acting(unittest.TestCase):
    def test_support_foot(self):
        p=sample('street')
        poses=[state_at(p,i)[0]['苏宁'] for i in range(1,24)]
        for a,b in zip(poses,poses[1:]):
            moves=[(a['foot_'+s]-b['foot_'+s]).length for s in 'LR']
            # A change of support can happen between the two samples.
            self.assertLess(min(moves),.028)
        self.assertLess((poses[3]['foot_L']-poses[0]['foot_L']).length,1e-6)
        self.assertGreater(poses[2]['foot_R'][2]-poses[2]['foot_L'][2],.045)
        self.assertGreater(max(p['hip'][2] for p in poses)-min(p['hip'][2] for p in poses),.009)

    def test_counter_swing(self):
        p=sample('street')
        # Sample the right-foot lead at 60% of this walk, not a fixed output frame.
        a,b=p['actors'][0]['path'][:2]
        f=a['frame']+round((b['frame']-a['frame'])*.6)
        q=state_at(p,f)[0]['苏宁']
        axis=q['body_forward']
        self.assertGreater((q['foot_R']-q['foot_L']).dot(axis),.10)
        self.assertLess((q['hand_R']-q['hand_L']).dot(axis),-.05)
        self.assertGreater((axis-q['torso_forward']).length,.01)

    def test_gesture_peaks(self):
        for n,kind in [('street','stop'),('home','chest'),('office','raise'),('hotel','offer')]:
            p=sample(n)
            s=p['shots'][-1]
            check=next(c for c in s['checks'] if c['type']=='gesture')
            q=state_at(p,check['frame'])[0][check['actor']]
            self.assertEqual(q['palm_R'],(kind,1.))
            self.assertIn(('peak_01',check['frame']),reference_frames(s))
            release=s['timing']['settle']
            self.assertEqual(state_at(p,release)[0][check['actor']]['palm_R'][1],0.)
            for f in range(release+1,s['end']+1):
                self.assertNotIn('palm_R',state_at(p,f)[0][check['actor']])

    def test_negative_gesture(self):
        p,_=direct('阿林没有抬手。阿林没有伸手。')
        self.assertEqual(len(p['actors']),1)
        self.assertFalse(p['actors'][0]['gestures'])

    def test_manual_hand(self):
        p,_=direct('甲示意。',dict(cast=['甲'],beats=[dict(source='甲示意。',actor='甲',
                   action='hold',gesture='stop',hand='L')]))
        self.assertIn('L',p['actors'][0]['gestures'])
        p['actors'][0]['gestures']['L'][0]['kind']='invalid'
        with self.assertRaises(ValueError): validate(p)

    def test_hidden_hand_fails(self):
        p=sample('office')
        evidence={}
        for shot in p['shots']:
            lo,hi=shot['start'],shot['end']
            body={'head':dict(visible=True,inside=True,screen=[.4,.5]),'R':dict(inside=True,visible=False)}
            frames=[dict(frame=f,image='mock',people={'江齐':body}) for f in sorted({lo,(lo+hi)//2,hi,*shot.get('key_frames',[])})]
            evidence[shot['id']]=dict(samples=frames,motion=dict(collisions=dict(status='clear'),
                                                subject_in_frame=True,effective=True))
        with patch('shot_score.image_stats',return_value=dict(contrast=60,mean=100,clipped=0)):
            result=evaluate(p,evidence,Path('.'))
        self.assertEqual(result['status'],'fail')
        self.assertIn('Gesture hand is not readable at the peak',result['shots'][-1]['issues'])


class Sets(unittest.TestCase):
    def test_layouts(self):
        self.assertEqual(len(LAYOUTS),10)
        self.assertGreaterEqual(len(COMPONENTS),31)
        for n in CUES:
            p=sample(n)
            self.assertEqual(p['layout'],n)
            self.assertEqual(len(p['actors']),2 if n=='street' else 1)
            self.assertEqual(p['assets'][:len(assemble(n,batch=1))],assemble(n,batch=1))
            self.assertFalse(inspect(p)['issues'],n)

    def test_layout_ambiguity(self):
        p,_=direct('住宅里有餐桌。',dict(cast=['A']))
        self.assertEqual('home',p['layout'])
        with self.assertRaises(ValueError): direct('医院。酒店。')

    def test_shared_components(self):
        ext=[dict(type='standing',at=[2,3,0])]
        self.assertEqual(assemble('home',ext)[-1]['position'],assemble('office',ext)[-1]['position'])


class Budget(unittest.TestCase):
    stats=dict(ram_free=7000,vram_free=7100,disk_free=24000)

    def test_levels(self):
        self.assertEqual(choose_budget(self.stats,50)['level'],'reference')
        for key in self.stats:
            low=dict(self.stats)
            low[key]=120
            b=choose_budget(low,50)
            self.assertEqual(b['level'],'draft')
            self.assertEqual(b['disk_warning'],key=='disk_free')
            self.assertEqual(b['device'],'CPU' if key=='vram_free' else 'OPTIX')
        self.assertEqual(choose_budget(self.stats,50,'cinematic')['render_samples'],12)

    def test_unknown_gpu(self):
        with patch('resource_monitor.subprocess.check_output',side_effect=OSError):
            data=probe(ROOT)
        self.assertIsNone(data['vram_free'])
        self.assertEqual(choose_budget(data,72)['device'],'CPU')

    def test_preserve_motion(self):
        p=sample('street')
        original=json.dumps([p['actors'],p['shots']])
        for quality in ('draft','cinematic','auto'):
            apply_budget(p,self.stats,quality)
            self.assertEqual(original,json.dumps([p['actors'],p['shots']]))

    def test_no_disk(self):
        with patch('resource_monitor.shutil.disk_usage') as usage:
            usage.return_value.free=1024
            with self.assertRaises(OSError): disk_guard(sample('office'),ROOT)

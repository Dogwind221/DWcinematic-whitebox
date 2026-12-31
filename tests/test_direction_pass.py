from pathlib import Path
import json, sys, math, unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'agents'))
from director import direct
from performance import state_at
from camera_motion import camera_at
from geometry_qa import inspect
from storyboard import validate
from audition import audition

TEXT=(ROOT/'examples/direction/street.txt').read_text(encoding='utf8').strip()

class DirectionPass(unittest.TestCase):
    def test_turn_owner(self):
        p,d=direct('甲还没放下手，乙就回头了。')
        s=p['shots'][0]
        self.assertEqual((s['lead'],s['beat']['target']),('乙','甲'))
        self.assertTrue(any('手势' in v for v in d['review']))

    def test_silence(self):
        for fps in (8,15,24,60):
            p,d=direct('甲说：“我没事。”乙沉默了两秒，才点头。',dict(fps=fps))
            self.assertEqual([s['source'] for s in d['decisions']],['甲说：“我没事。”','乙沉默了两秒，才点头。'])
            s=p['shots'][1]
            self.assertEqual(s['timing']['cues']['reaction_start']-s['start'],2*fps)
            self.assertEqual(camera_at(s,s['start']),camera_at(s,s['start']+2*fps))
            self.assertEqual(s['beat']['listener'],'乙')
            self.assertFalse(d['uncovered'])

    def test_quoted_action(self):
        p,d=direct('甲说：“乙回头！不要抬手。”乙没有点头。',dict(cast=['甲','乙']))
        self.assertEqual(len(p['shots']),2)
        for s in p['shots']:
            self.assertIsNone(s['beat']['reaction'])
            self.assertIsNone(s['beat']['gesture'])
            self.assertNotEqual(s['beat']['action'],'turn')

    def test_hold(self):
        p,d=direct(TEXT)
        self.assertEqual(len(p['actors']),2)
        a,b=p['shots'][1:3]
        self.assertEqual(b['lead'],'何澈')
        f=a['end']
        for k in (f,f+1,b['timing']['cues']['look']):
            self.assertGreater(state_at(p,k)[0]['苏宁']['palm_R'][1],.95)
        x,y=[state_at(p,k)[0]['苏宁']['hand_R'] for k in (f,f+1)]
        self.assertLess(math.dist(x,y),.04)
        self.assertFalse(inspect(p)['issues'])

    def test_evidence(self):
        p,d=direct(TEXT)
        q,_=direct(TEXT,dict(methods=False))
        self.assertEqual(p['actors'],q['actors'])
        self.assertNotEqual(p['shots'][0]['loc'],q['shots'][0]['loc'])
        for s,r in zip(p['shots'],d['decisions']):
            if 'method' not in s: continue
            ref=s['method']['reference']
            self.assertTrue((ROOT/ref).is_file())
            self.assertIn(ref,r['style_references']+[a['reference'] for a in r['candidates']])
        self.assertNotIn('method',direct('甲没有认出乙。',dict(cast=['甲','乙']))[0]['shots'][0])

    def test_focus(self):
        p,d=direct('甲抬手示意停下，乙绷紧肩膀。',dict(cast=['甲','乙']))
        s=p['shots'][0]
        k=s['timing']['cues']['reaction_peak']
        self.assertEqual(s['method']['focus_to'],'乙')
        focus=next(r['position'] for r in s['focus']['keyframes'] if r['frame']==k)
        self.assertLess(math.dist(focus,state_at(p,k)[0]['乙']['head']),.001)

    def test_montage(self):
        p,d=direct(TEXT)
        q,rows=audition(p)
        self.assertFalse(inspect(q)['issues'])
        for row,s in zip(rows,q['shots']):
            self.assertEqual(row['evaluated_frames'],s['end']-s['start']+1)
            self.assertEqual(row['trial_frames'][0],s['start'])
            self.assertEqual(row['trial_frames'][-1],s['end'])
            self.assertIn(row['choice'],row['feasible'])

    def test_contact(self):
        p,d=direct('街口，林乔和许安握手。')
        s=p['shots'][0]
        cues=s['timing']['cues']
        for f in range(cues['contact'],cues['release_start']+1):
            a,b=state_at(p,f)[0].values()
            gap=math.dist(a['hand_R'],b['hand_R'])
            self.assertGreater(gap,.04)
            self.assertLess(gap,.095)
        with self.assertRaisesRegex(ValueError,'reachable'):
            direct('甲和乙握手。',dict(positions={'甲':[-3,0,0]}))
        neg,_=direct('林乔和许安没有握手。')
        self.assertEqual(len(neg['actors']),2)
        self.assertFalse(any(a.get('hands') for a in neg['actors']))

    def test_immediate(self):
        p,d=direct('林乔抬手，许安马上回头。')
        a,b=p['shots']
        self.assertLessEqual(b['timing']['cues']['look']-a['timing']['cues']['gesture'],2)
        self.assertEqual(b['carry']['actor'],'林乔')
        self.assertFalse(d['uncovered'])

    def test_quotes(self):
        for left,right in [('‘','’'),('“','”'),('「','」'),('"','"'),("'","'")]:
            p,d=direct('陈雨问：'+left+'你刚才为什么抬手？'+right+'陆舟沉默三秒，才抬手。')
            self.assertEqual(d['decisions'][0]['dialogue'],['你刚才为什么抬手？'])
            self.assertFalse(p['actors'][0]['gestures'])
            self.assertEqual(p['actors'][1]['gestures']['R'][0]['start'],p['shots'][1]['start']+45)

    def test_three(self):
        p,d=direct('甲看向乙，丙在身后点头。')
        self.assertEqual(d['cast'],['甲','乙','丙'])
        self.assertEqual(p['shots'][0]['beat']['listener'],'丙')
        self.assertEqual(p['shots'][0]['beat']['target'],'乙')

    def test_selection_handles_hidden_and_override(self):
        from audition import choose_sequence
        p,d=direct('林乔看向许安。许安回头。')
        plan,rows=audition(p)
        first=rows[0]['shortlist'][0]
        first['hidden']=[[1,'林乔']]
        self.assertNotEqual(choose_sequence(rows)[0],first['shot'])
        with self.assertRaises(ValueError):
            choose_sequence(rows,{'R01':first['name']})

    def test_time_and_name(self):
        p,d=direct('小夏停顿半秒，才回头看向小冬。')
        self.assertEqual(d['cast'],['小夏','小冬'])
        self.assertEqual(p['shots'][0]['timing']['cues']['look'],9)
        p,d=direct('林乔停了1.5秒，才点头。',dict(fps=24))
        self.assertEqual(p['shots'][0]['timing']['cues']['reaction_start'],37)

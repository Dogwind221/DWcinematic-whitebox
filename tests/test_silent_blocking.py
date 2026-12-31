from pathlib import Path
import math, sys, unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'agents'))
from director import direct
from performance import state_at
from video_package import prompts


class SilentBlocking(unittest.TestCase):
    def test_interrupt(self):
        plan,notes=direct('林乔说：“我没事。”却绷紧肩膀。许安打断林乔。苏宁插话。')
        a,b,c=plan['shots']
        self.assertEqual(a['beat']['reaction'],'tense')
        self.assertIn('我没事',a['beat']['source'])
        self.assertNotIn('我没事',prompts(plan,a)[0])
        for s,n in [(b,'林乔'),(c,'许安')]:
            self.assertEqual(s['beat']['listener'],n)
            self.assertIn(n,s['subjects'])
            self.assertIn('single-location',s['method']['reference'])

    def test_ambiguous(self):
        brief={'cast':['林乔','许安']}
        p,d=direct('她点头。',brief)
        self.assertIn('歧义',str(d['review']))
        self.assertIsNone(p['shots'][0]['beat']['reaction'])
        p,_=direct('她点头。',dict(brief,pronouns={'她':'许安'}))
        self.assertEqual(p['shots'][0]['beat']['listener'],'许安')

    def test_quote_only(self):
        p,_=direct('林乔说：“把信封递给许安。”',{'cast':['林乔','许安']})
        self.assertNotIn('contact',p['shots'][0])
        self.assertNotIn('信封',prompts(p,p['shots'][0])[0])

    def test_change_owner(self):
        p,_=direct('街口，林乔把信封递给许安。')
        s=p['shots'][0]
        f=s['timing']['cues']['transfer']
        self.assertIn('witnessed-handoff',s['method']['reference'])
        self.assertEqual([o['actor'] for o in p['props'][0]['ownership']],['林乔','许安'])
        self.assertLess(math.dist(*(state_at(p,i)[1]['信封'] for i in [f-1,f])),.01)

    def test_contact(self):
        for text,method in [('街口，林乔搀扶许安。','return-to-dust'),('街口，林乔和许安拥抱。','journey-axis')]:
            p,_=direct(text)
            s=p['shots'][0]
            self.assertIn(method,s['method']['reference'])
            c=s['contact']
            for f in range(c['start'],c['end']+1):
                poses,_=state_at(p,f)
                for t in c['targets']:
                    self.assertLessEqual(math.dist(poses[t['actor']]['hand_'+t['hand']],t['point']),.045)
            for check in s['checks']:
                if check['type']=='at_position':
                    self.assertEqual(check['target'],p['actors'][0]['position'])

    def test_reach(self):
        with self.assertRaisesRegex(ValueError,'within reach'):
            direct('林乔把信封递给许安。',{'positions':{'林乔':[-1,0,0],'许安':[1,0,0]}})

    def test_leave(self):
        p,_=direct('林乔和许安告别。')
        self.assertIn('departure-reaction',p['shots'][0]['method']['reference'])

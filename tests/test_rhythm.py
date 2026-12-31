from pathlib import Path
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'agents'))
from director import direct
from acting import reference_frames
from storyboard import validate
from camera_motion import camera_at
from video_package import prompts
from performance import state_at

SCRIPT = (ROOT/'examples/audition/street.txt').read_text(encoding='utf8')


def example(mode='auto', **kwargs):
    b = json.loads((ROOT/'examples/audition/street.json').read_text(encoding='utf8'))
    b['beats'][1].update(kwargs)
    return direct(SCRIPT, dict(b, rhythm=mode))[0]


class Rhythm(unittest.TestCase):
    def test_legacy(self):
        p = example('off')
        self.assertEqual([s['end'] for s in p['shots']], [30,54,81,102])
        self.assertTrue(all('timing' not in s for s in p['shots']))
        self.assertEqual(p['actors'][1]['attention'][0]['start'],36)

    def test_authored(self):
        s = example(delay=.4, tail=.2)['shots'][1]
        self.assertEqual(s['timing']['cues']['look'],37)
        self.assertEqual(s['timing']['tail_frames'],3)
        self.assertEqual(s['end'],54)

    def test_unlocked(self):
        plans = [direct(SCRIPT,dict(rhythm=m))[0] for m in ('tight','auto','linger')]
        lengths = [p['shots'][-1]['end'] for p in plans]
        self.assertLess(lengths[0], lengths[1])
        self.assertLess(lengths[1], lengths[2])
        for p in plans:
            self.assertEqual(p['shots'][2]['beat']['listener'],'何澈')
            self.assertEqual(p['shots'][2]['start'],p['shots'][1]['end']+1)

    def test_follow(self):
        s = example()['shots'][1]
        t = s['timing']
        self.assertLess(t['cues']['reaction_peak'],t['cues']['look'])
        self.assertLess(t['cues']['look'],t['move_start'])
        self.assertEqual(camera_at(s,s['start']),camera_at(s,t['move_start']))
        self.assertNotEqual(camera_at(s,t['move_start']),camera_at(s,t['move_end']))
        self.assertEqual(camera_at(s,t['move_end']),camera_at(s,s['end']))

    def test_modes(self):
        for mode in ('still','continuous'):
            s = example(camera_timing=mode)['shots'][1]
            self.assertEqual(camera_at(s,31)==camera_at(s,38),mode=='still')

    def test_response(self):
        p = example()
        s = p['shots'][2]
        c = s['timing']['cues']
        self.assertLess(c['gesture'],c['reaction_start'])
        self.assertEqual(state_at(p,c['gesture'])[0]['何澈']['expression'][2],0)
        self.assertGreater(state_at(p,c['reaction_peak'])[0]['何澈']['expression'][2],.01)
        self.assertTrue({c['gesture'],c['reaction_peak']} <= {f for _,f in reference_frames(s)})
        self.assertIn('反应峰值',prompts(p,s)[0])

    def test_conflicts(self):
        for bad in (dict(tail=2),dict(delay=2),dict(listener_lag=.1),dict(camera_timing='bad')):
            with self.assertRaises(ValueError): example(**bad)
        p = example()
        p['shots'][1]['timing']['move_end']=55
        with self.assertRaises(ValueError): validate(p)

    def test_rates(self):
        for fps in (8,24,60):
            p,_ = direct(SCRIPT,dict(fps=fps))
            for s in p['shots']:
                t = s['timing']
                self.assertEqual(t['cut_after']-t['settle'],t['tail_frames'])
                self.assertLessEqual(t['move_end'],t['settle'])

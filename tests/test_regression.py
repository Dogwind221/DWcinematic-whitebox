from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'agents'))
from geometry_qa import inspect
from regression import FIXTURES, suite
from storyboard import load, validate
from styles import choose, PRESETS
from shot_search import build_index, search


class Contract(unittest.TestCase):
    def setUp(self):
        self.plan = load(FIXTURES/'01_reunion.json')
        self.first, self.second = self.plan['shots']

    def count(self, key):
        return inspect(self.plan)['counts'][key]

    def test_suite(self):
        with tempfile.TemporaryDirectory() as folder:
            result = suite(Path(folder))
            self.assertTrue(result['passed'])
            self.assertEqual(result['frames'], 180)
            self.assertEqual([r['style'] for r in result['cases']],
                             ['dialogue','suspense','ensemble','action','poetic'])
            self.assertTrue(all(r['rework_count'] is None for r in result['cases']))
            self.assertEqual(result, json.loads((Path(folder)/'regression.json').read_text(encoding='utf8')))

    def test_wall_and_camera_duration(self):
        self.plan['assets'].append(dict(id='wall', position=self.first['loc'][0], size=[.1,.1,1]))
        hits = [i for i in inspect(self.plan)['issues'] if i['kind']=='camera_collision']
        self.assertEqual([(i['start'],i['end']) for i in hits], [(1,18)])
        self.plan['assets'][-1]['collision'] = False
        self.assertEqual(self.count('camera_collision'), 0)

    def test_body_through_wall(self):
        self.plan['assets'].append(dict(id='wall', position=[-1.15,0,1], size=[.3,.3,2]))
        self.assertGreater(self.count('penetration'), 0)

    def test_actor_overlap(self):
        self.plan['actors'][1]['position'] = [-.95,0,0]
        self.assertGreater(self.count('penetration'), 0)

    def test_framing(self):
        self.first['lens'] = 180
        self.assertGreater(self.count('out_of_frame'), 0)

    def test_axis(self):
        self.second['subjects'].reverse()
        self.assertEqual(self.count('axis_crossing'), 0)
        for point in self.second['loc']:
            point[1] *= -1
        self.assertEqual(self.count('axis_crossing'), 1)
        self.second['axis_reset'] = True
        self.assertEqual(self.count('axis_crossing'), 0)

    def test_bad_gaze(self):
        self.plan['actors'][0]['attention'] = [dict(start=1,end=36,target=[-10,0,1.6])]
        self.assertGreater(self.count('gaze'), 0)

    def test_blocked_gaze(self):
        self.plan['assets'].append(dict(id='wall', position=[0,0,1], size=[.1,2,2]))
        self.assertGreater(self.count('gaze'), 0)
        for actor in self.plan['actors']:
            for event in actor['attention']:
                event['allow_occlusion'] = True
        self.assertEqual(self.count('gaze'), 0)

    def test_invalid_axis_and_depth(self):
        for field, value in [('safe_margin', .5),('framing_points',['unknown']),
                             ('axis',['Yu','Yu']),('axis_reset','false')]:
            with self.assertRaises(ValueError):
                validate(dict(self.plan,shots=[dict(self.first,**{field:value}),self.second]))
        with self.assertRaises(ValueError):
            validate(dict(self.plan,depth_range=[10,1]))

    def test_style_priority_and_explicit_values(self):
        self.assertEqual(choose('《繁花》','悬疑','追逐'),'fanhua')
        self.assertEqual(choose('auto','悬疑','追逐'),'suspense')
        self.assertEqual(choose(script='没能重逢'),'neutral')
        self.assertEqual(choose(script='雨夜重逢'),'fanhua')
        self.assertEqual(choose(script='追逐'),'action')
        with self.assertRaises(ValueError):
            choose('missing')
        del self.first['lens'], self.plan['ambient'], self.plan['lights'][0]['size']
        p = validate(dict(self.plan,style='action'))
        self.assertEqual((p['shots'][0]['lens'],p['ambient'],p['lights'][0]['size']),PRESETS['action'][:3])
        self.assertEqual(p['shots'][1]['lens'],self.second['lens'])
        self.assertNotIn('lens',self.first)
        for name in PRESETS:
            for ref in search(style=name)['default_style']:
                self.assertTrue((ROOT/ref).is_file())

    def test_index_is_current(self):
        bundled = json.loads((ROOT/'agents/shot_index.json').read_text(encoding='utf8'))
        self.assertTrue(bundled == json.loads(json.dumps(build_index())), 'Regenerate with shot_search.py --reindex')

    def test_top_five_vs_5fddc88(self):
        expected = json.loads((ROOT/'tests/retrieval_baseline.json').read_text(encoding='utf8'))
        for query, refs in expected.items():
            with self.subTest(query=query):
                self.assertEqual([r['reference'] for r in search(query)['results']], refs)

    def test_lazy_reads(self):
        reads = []
        original = Path.read_text
        def track(file, *args, **kwargs):
            reads.append(file)
            return original(file, *args, **kwargs)
        with patch.object(Path, 'read_text', track):
            rows = search('雨夜重逢',limit=2)['results']
        self.assertEqual(len(rows),2)
        self.assertEqual(reads,[ROOT/'agents/shot_index.json']+[ROOT/r['reference'] for r in rows])


if __name__ == '__main__':
    unittest.main()

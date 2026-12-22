import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'agents'))
import camera_motion as cm
import shot_search as ss


def shot(move=None, **fields):
    result = dict(start=1, end=25, lens=50, loc=[(0,-5,1),(0,-5,1)],
                  aim=[(0,0,1),(0,0,1)])
    if move is not None:
        result['move'] = move
    result.update(fields)
    return result


class CameraMotionTests(unittest.TestCase):
    def test_arc_radius_direction_and_length(self):
        s = shot({'type':'arc','angle':90,'ease':'linear'})
        for f in range(1,26):
            p, a, _ = cm.camera_at(s, f)
            self.assertAlmostEqual((p-a).length, 5, places=5)
            self.assertAlmostEqual(p[2], 1)
        self.assertAlmostEqual(cm.camera_at(s,13)[0][0], 5/math.sqrt(2), places=5)
        self.assertAlmostEqual(cm.camera_at(s,25)[0][0], 5, places=5)
        self.assertAlmostEqual(cm.verify_motion(s)['path_m'], 5*math.pi/2, places=4)
        self.assertAlmostEqual(cm.resolve_move(s)[3]['path_m'], 5*math.pi/2, places=4)

    def test_full_orbit_not_static(self):
        s = shot({'type':'arc','angle':360})
        report = cm.verify_motion(s)
        self.assertAlmostEqual(report['path_m'], 10*math.pi, places=4)
        self.assertTrue(report['effective'])

    def test_zoom_scale(self):
        r = cm.verify_motion(shot({'type':'zoom','distance':50}))
        self.assertEqual(r['scale'], 2)
        self.assertEqual(r['lens_scale'], 2)
        self.assertEqual(r['path_m'], 0)
        self.assertFalse(r['frame_lock'])

    def test_previous_dolly_regression(self):
        s = shot({'type':'dolly','distance':.35,'framing':'auto'}, lens=90,
                 loc=[(.95,-1.70,1.48)]*2, aim=[(-.12,.05,1.06)]*2)
        r = cm.verify_motion(s)
        self.assertEqual(r['scale'], 1.201)
        self.assertEqual(r['path_m'], .35)
        self.assertTrue(r['approach_monotonic'])

    def test_follow_changes_direction(self):
        track = [{'frame':1,'position':[0,0,1]},
                 {'frame':13,'position':[3,0,1]},
                 {'frame':25,'position':[3,4,1]}]
        s = shot({'type':'follow','target_path':track})
        self.assertEqual(list(cm.camera_at(s,13)[0]), [3,-5,1])
        r = cm.verify_motion(s)
        self.assertEqual(r['path_m'], 7)
        self.assertEqual(r['scale'], 1)
        self.assertTrue(r['frame_lock'])

    def test_compound_with_independent_eases(self):
        s = shot({'type':'compound','moves':[
            {'type':'dolly','distance':2,'ease':'in'},
            {'type':'truck','distance':3,'ease':'linear'},
            {'type':'zoom','distance':10,'ease':'out'}]})
        p, _, lens = cm.camera_at(s,13)
        self.assertAlmostEqual(p[0],1.5)
        self.assertAlmostEqual(p[1],-4.5)
        self.assertAlmostEqual(lens,57.5)
        self.assertGreater(cm.verify_motion(s)['path_m'],math.sqrt(13))

    def test_dolly_zoom(self):
        for d in (2,-2):
            s = shot({'type':'dolly_zoom','distance':d,'framing':0})
            for f in range(1,26):
                p,a,lens = cm.camera_at(s,f)
                self.assertAlmostEqual(lens/(a-p).length,10,places=5)
            self.assertEqual(cm.verify_motion(s)['scale'],1)
            self.assertTrue(cm.verify_motion(s)['frame_lock'])

    def test_rack_focus_independent(self):
        s = shot({'type':'static'}, focus={'keyframes':[
            {'frame':1,'distance':2},{'frame':25,'distance':6}]})
        self.assertEqual(cm.camera_state_at(s,13)['focus_distance'],4)
        self.assertEqual(cm.verify_motion(s)['scale'],1)
        self.assertTrue(cm.verify_motion(s)['effective'])
        s['focus']={'target':[0,1,1]}
        self.assertAlmostEqual(cm.camera_state_at(s,13)['focus_distance'],6)

    def test_collision_between_samples(self):
        s = shot({'type':'dolly','distance':4,'ease':'linear'},end=2)
        boxes = [{'id':'thin','min':[-.1,-3.1,.9],'max':[.1,-3,1.1]}]
        self.assertEqual(cm.check_collisions(s)['status'],'not_checked')
        self.assertEqual(cm.check_collisions(s,[])['status'],'clear')
        r = cm.check_collisions(s,boxes,0)
        self.assertEqual(r['status'],'collision')
        self.assertEqual(r['hits'][0]['obstacle'],'thin')

    def test_arc_collision_off_chord(self):
        s = shot({'type':'arc','angle':90,'ease':'linear'},end=2)
        r = cm.check_collisions(s,[{'id':'arc','min':[3.45,-3.65,.9],
                                   'max':[3.65,-3.45,1.1]}],0)
        self.assertEqual(r['status'],'collision')

    def test_invalid_parameters(self):
        for s in [shot({'type':'zoom','distance':-51}),
                  shot({'type':'dolly_zoom','distance':6,'framing':0}),
                  shot({'type':'arc','angle':90,'pivot':[0,-5,1]}),
                  shot({'type':'compound','moves':[{'type':'arc'}]})]:
            with self.assertRaises(ValueError):
                cm.camera_at(s,25)

    def test_legacy(self):
        s = shot(loc=[(0,-5,1),(0,-3,1)])
        self.assertEqual(list(cm.camera_at(s,13)[0]),[0,-4,1])
        self.assertIsNone(cm.resolve_move(s)[3])


class ShotSearchTests(unittest.TestCase):
    def test_rain_reunion_sources(self):
        r = ss.search('雨夜重逢')
        self.assertGreaterEqual(r['indexed_count'],98)
        self.assertIn('references/fanhua-case.md',r['default_style'])
        titles = [x['title'] for x in r['results']]
        self.assertTrue(any('青蛇' in t for t in titles))
        self.assertTrue(any('南海十三郎' in t for t in titles))
        self.assertEqual(r['uncovered_facets'],[])
        self.assertTrue(any(e['timecodes'] for x in r['results'] for e in x['evidence']))

    def test_power_and_room(self):
        r = ss.search('两方群体对峙，第三方介入，入口与席位改变')
        self.assertIn('references/power-geometry-in-ensemble-conflict.md',
                      [x['reference'] for x in r['results']])
        self.assertIn('对峙',r['detected_facets']['relationship'])

    def test_explicit_facets_override_query(self):
        r = ss.search('雨夜重逢',space='狭小空间',relationship='离别')
        self.assertEqual(r['detected_facets']['space'],['狭小空间'])
        self.assertEqual(r['detected_facets']['relationship'],['离别'])
        self.assertEqual(ss.search('',space='雨、夜、风')['detected_facets']['space'],['夜','雨','风'])

    def test_basic_negation_and_unmatched(self):
        r = ss.search('没能重逢，她说心里像下雨')
        self.assertNotIn('重逢',r['detected_facets']['relationship'])
        self.assertNotIn('雨',r['detected_facets']['space'])
        self.assertEqual(ss.search('量子纠缠')['status'],'no_match')


if __name__ == '__main__':
    unittest.main()

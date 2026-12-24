import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'agents'))
from demo_cases import generate
from performance import state_at, bend_joint
from camera_motion import Vector
from storyboard import validate
from shot_score import revise, attach_notes


class PerformanceTests(unittest.TestCase):
    def setUp(self):
        self.plans = dict(generate())

    def test_all_five_plans(self):
        for plan in self.plans.values():
            validate(plan)
            for frame in range(1, 37):
                actors, _ = state_at(plan, frame)
                self.assertEqual(set(actors), {a['id'] for a in plan['actors']})
                for actor in actors.values():
                    self.assertGreater(actor['head'][2], .8)

    def test_gaze_handoff(self):
        plan = self.plans['01_reunion']
        before, _ = state_at(plan, 9)
        after, _ = state_at(plan, 18)
        self.assertEqual(before['Lin']['attention'], 'Yu')
        self.assertNotEqual(before['Yu']['attention'], 'Lin')
        self.assertEqual(after['Yu']['attention'], 'Lin')

    def test_seat_and_prop_ownership(self):
        plan = self.plans['05_poetic']
        before, _ = state_at(plan, 1)
        after, _ = state_at(plan, 18)
        self.assertLess(after['Waiter']['hip'][2], before['Waiter']['hip'][2])
        self.assertEqual(after['Waiter']['sit'], 1)
        plan = self.plans['03_ensemble']
        actors, props = state_at(plan, 21)
        self.assertLess((actors['A']['hand_R'] - props['document']).length, 1e-7)
        actors, props = state_at(plan, 22)
        self.assertLess((actors['B']['hand_L'] - props['document']).length, 1e-7)

    def test_ik_limits(self):
        a, b = Vector((0,0,0)), Vector((0,0,5))
        elbow, hand = bend_joint(a, b, 1, 1, Vector((0,0,1)))
        self.assertAlmostEqual((elbow-a).length, 1, places=4)
        self.assertAlmostEqual((hand-elbow).length, 1, places=4)

    def test_invalid_scene(self):
        plan = copy.deepcopy(self.plans['03_ensemble'])
        plan['shots'][1]['start'] = 17
        with self.assertRaises(ValueError):
            validate(plan)
        plan = copy.deepcopy(self.plans['03_ensemble'])
        plan['props'][0]['ownership'][1]['start'] = 20
        with self.assertRaises(ValueError):
            validate(plan)

    def test_scoring_and_revise(self):
        plan = self.plans['03_ensemble']
        rec = {'type':'contact', 'shot':'G02', 'frame':22, 'actors':['A','B'],
               'sides':['R','L'], 'target':[0,-.148,1.177], 'gap':.393, 'allow_step':True}
        report = {'shots':[{'recommendations':[rec]}]}
        result = revise(plan, report)
        poses, _ = state_at(result, 22)
        self.assertLess((poses['A']['hand_R']-poses['B']['hand_L']).length, .12)
        self.assertNotIn('path', plan['actors'][0])
        rec['allow_step'] = False
        self.assertNotIn('path', revise(plan, report)['actors'][0])

    def test_notes_do_not_override_technical_failure(self):
        report = {'shots':[{'id':'s','status':'fail'}]}
        review = {'shots':[{'id':'s','evidence':['rendered frame'], 'issues':[]}]}
        row = attach_notes(report, review)['shots'][0]
        self.assertEqual(row['status'], 'fail')
        self.assertIn('observations',row)
        self.assertNotIn('observations', report['shots'][0])


if __name__ == '__main__':
    unittest.main()

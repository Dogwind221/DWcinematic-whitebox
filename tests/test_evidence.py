import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'agents'))
sys.path.insert(0,str(ROOT/'scripts'))
from blind_review import prepare
from shot_score import evaluate
from storyboard import load


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


class Evidence(TestCase):
    def test_recheck_examples(self):
        cases=sorted((ROOT/'examples').glob('0*/storyboard.json'))
        self.assertEqual(len(cases),5)
        for f in cases:
            folder=f.parent
            report=evaluate(load(f),read(folder/'evidence.json'),folder)
            self.assertEqual(report,read(folder/'technical.json'))
            for data in (report, read(folder/'visual_review.json')):
                self.assertNotIn('score',json.dumps(data))
            self.assertFalse((folder/'score.json').exists())

    def test_missing_evidence_is_never_a_pass(self):
        folder=ROOT/'examples/01_reunion'
        plan=load(folder/'storyboard.json')
        data=read(folder/'evidence.json')
        data['R01']['samples'].pop()
        with self.assertRaises(ValueError):
            evaluate(plan,data,folder)

    def test_underexposure_and_missing_gestures(self):
        folder=ROOT/'examples/01_reunion'
        plan=load(folder/'storyboard.json')
        plan['shots'][0].pop('checks')
        with patch('shot_score.image_stats',return_value=dict(mean=3,contrast=1,clipped=.97)):
            report=evaluate(plan,read(folder/'evidence.json'),folder)
        self.assertEqual(report['status'],'fail')
        self.assertEqual(report['shots'][0]['action_status'],'not_checked')
        self.assertTrue(report['shots'][0]['recommendations'])

    def test_ab_controls(self):
        d=ROOT/'examples/under-eaves'
        a,b=[load(d/(v+'.json')) for v in ('control','skill')]
        for k in ('script','actors','resolution','fps','assets','render_samples'):
            self.assertEqual(a[k],b[k])
        self.assertEqual(a['shots'][-1]['end'],b['shots'][-1]['end'])
        self.assertEqual([len(t['shots']) for t in (a,b)],[1,3])

    def test_blind_packets(self):
        with TemporaryDirectory() as temp:
            folder=Path(temp)
            a,b=[folder/n for n in ('one','two')]
            a.write_bytes(b'one')
            b.write_bytes(b'two')
            out=folder/'packets'
            prepare(a,b,out)
            key=read(out/'key.json')
            self.assertEqual(sorted(key.values()),['A','A','B','B'])
            for code,answer in key.items():
                with ZipFile(out/(code+'.zip')) as z:
                    self.assertEqual(sorted(z.namelist()),['A.mp4','B.mp4','index.html'])
                    self.assertEqual(z.read(answer+'.mp4'),b'two')
                    self.assertNotIn(b'key.json',z.read('index.html'))

    def test_entry_budget(self):
        data=(ROOT/'SKILL.md').read_bytes()
        self.assertLess(len(data),12000)
        self.assertNotIn('后续长片研习',data.decode('utf8'))

    def test_ablation_routes(self):
        import shot_search
        rows=read(ROOT/'examples/ablation/results.json')
        selected=set()
        for f in sorted((ROOT/'agents/fixtures').glob('*.json')):
            p=read(f)
            r=shot_search.search(query=p['script'], genre=p['genre'])
            refs=list(dict.fromkeys(r['default_style']+[d['reference'] for d in r['results']]))
            self.assertEqual(refs,rows['candidates'][f.stem])
            selected.update(refs)
        self.assertEqual(len(selected),rows['unique_references'])
        self.assertNotIn('references/composition-elements.md',selected)

    def test_published_media_and_checks(self):
        folder=ROOT/'examples/under-eaves'
        for name in ['control','skill']:
            result=read(folder/(name+'-technical.json'))
            self.assertEqual(result['status'],'pass')
            self.assertEqual([s['id'] for s in result['shots']],
                             [s['id'] for s in read(folder/(name+'.json'))['shots']])
        for name in ('preview.mp4','control.mp4','comparison.mp4','scene.blend'):
            self.assertGreater((folder/name).stat().st_size,1000)

    def test_blind_totals_and_duplicate_rejection(self):
        from tally_reviews import summarize
        with TemporaryDirectory() as directory:
            root=Path(directory)
            key=root/'key.json'
            key.write_text(json.dumps({'R01':'A','R02':'B','R03':'A'}),encoding='utf8')
            inbox=root/'responses'
            inbox.mkdir()
            self.assertIsNone(summarize(key,inbox)['votes'])
            for code,choice in [('R01','A'),('R02','B')]:
                answers=dict(q0='A',q1='B',q2='相当',q3='无法判断',q4=choice,
                             story='fixture text',why='fixture reason')
                (inbox/(code+'.json')).write_text(json.dumps(dict(id=code,answers=answers)),encoding='utf8')
            result=summarize(key,inbox)
            self.assertEqual(result['pending'],1)
            self.assertEqual(result['votes']['总体偏好']['三镜版'],2)
            self.assertEqual(result['votes']['地点辨识']['固定机位'],1)
            self.assertEqual(result['votes']['停顿感染力']['无法判断'],2)
            self.assertNotIn('fixture',str(result))
            (inbox/'copy.json').write_bytes((inbox/'R01.json').read_bytes())
            with self.assertRaises(ValueError):
                summarize(key,inbox)

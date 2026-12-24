"""Run the five fixed storyboards, optionally rendering stills and actual revisions."""
import argparse
import json
from pathlib import Path
from geometry_qa import inspect, CATEGORIES
from storyboard import load

FIXTURES = Path(__file__).resolve().parent / 'fixtures'


def suite(output, render=False, blender='blender', revisions=2):
    fixtures = sorted(FIXTURES.glob('*.json'))
    if len(fixtures) != 5:
        raise ValueError('Expected exactly five regression fixtures')
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for path in fixtures:
        plan = load(path)
        original = inspect(plan)
        row = dict(case=path.stem, title=plan['title'], style=plan['resolved_style'],
                   baseline=original, rework_count=None, selected=None)
        if render and not original['counts']['camera_collision']:
            from run_storyboard import run
            result = run(path, output/path.stem, blender, 'ffmpeg', revisions, 'CYCLES', 8,
                         stills_only=True)
            row.update(status=result['status'], rework_count=result['rework_count'], selected=result['selected'],
                       selected_counts=result['geometry'], history=result['history'])
        rows.append(row)
        totals = {key:sum(r['baseline']['counts'][key] for r in rows) for key in CATEGORIES}
        report = dict(cases=rows, complete=len(rows)==len(fixtures), counts=totals,
                      frames=sum(r['baseline']['frames'] for r in rows),
                      render_requested=render,
                      passed=bool(len(rows)==len(fixtures) and not any(totals.values())
                                  and all(r.get('status')=='pass' for r in rows if render)))
        (output/'regression.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--render', action='store_true')
    parser.add_argument('--blender', default='blender')
    parser.add_argument('--revisions', type=int, choices=range(9), default=2)
    args = parser.parse_args()
    report = suite(args.output.resolve(), args.render, args.blender, args.revisions)
    print(json.dumps(report['counts']))
    raise SystemExit(int(not report['passed']))

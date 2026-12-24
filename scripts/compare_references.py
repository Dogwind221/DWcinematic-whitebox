"""Controlled frame comparisons. Run in Blender 5.2 from a fresh process."""
import sys
from pathlib import Path
from copy import deepcopy
import json

from unittest.mock import patch
import bpy
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'agents'))
import shot_search
from blender_execute import setup
from storyboard import load
from geometry_qa import inspect

# Camera decisions are explicit authored translations, not automatic script parsing.
# Recompute top-five routing with one document withheld before choosing a camera.
def route(plan, exclude=()):
    docs=shot_search.load_index()
    for doc in docs:
        if doc['reference']=='composition-elements.md':
            doc['metadata']=False  # compare with the pre-archive candidate pool
    docs=[d for d in docs if d['reference'] not in exclude]
    with patch.object(shot_search, 'load_index', return_value=docs):
        result=shot_search.search(plan['script'],genre=plan['genre'])
    refs=result['default_style']+[r['reference'] for r in result['results']]
    return [Path(r).name for r in refs if Path(r).name not in exclude]


def cases():
    for case, ref, frame, camera, aim, lens in [
        ('02_suspense','parasite-space',12,[-3.42,-2.61,1.59],[.12,.61,1.39],44),
        ('03_ensemble','ensemble-depth-and-held-reactions',12,[1.66,-4.33,1.83],[.02,.38,1.29],49),
        ('05_poetic','composition-hierarchy',18,[-1.14,-4.65,1.16],[.72,.08,1.02],52)]:
        plan=load(root/'agents'/'fixtures'/(case+'.json'))
        shot=plan['shots'][0]
        shot.update(move={'type':'static'},loc=[[0,-5,1.5]]*2,aim=[[0,.3,1.06]]*2,lens=39)
        designed=deepcopy(plan)
        designed['shots'][0].update(loc=[camera]*2,aim=[aim]*2,lens=lens)
        for variant,exclude in [('plain',[ref+'.md']),('directed',[]),
                                ('detail',['composition-elements.md'])]:
            refs=route(plan,exclude)
            current=deepcopy(designed if ref+'.md' in refs else plan)
            # Report unexpected changes in the candidate set for manual review.
            yield case,ref,frame,variant,current,refs


def main():
    out=Path(sys.argv[sys.argv.index('--')+1]).resolve()
    out.mkdir(exist_ok=True,parents=True)
    for case,ref,frame,variant,p,refs in cases():
        scene,actors,cameras,motion=setup(p,'CYCLES')
        scene.cycles.seed=42
        scene.cycles.samples=10
        scene.frame_set(frame)
        path=out/(case+'-'+variant+'.png')
        scene.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        path.with_suffix('.json').write_text(json.dumps(dict(reference=ref,frame=frame,routes=refs,
            shot=p['shots'][0],geometry=inspect(p)),ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':
    main()

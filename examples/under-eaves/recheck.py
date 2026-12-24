"""Blender --background scene.blend --python recheck.py -- skill (or control)."""
import sys, json
from pathlib import Path
import bpy
from mathutils import Vector
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'agents'))
from blender_execute import capture_evidence
from camera_motion import check_collisions
from storyboard import load
from geometry_qa import inspect

take=sys.argv[sys.argv.index('--')+1]
plan=load(here/(take+'.json'))
out=Path(bpy.data.filepath).parent
scene=bpy.context.scene
assert scene.frame_end==90 and scene.render.fps==18
cast={a['id']:{o.name:o for o in scene.objects if o.name.startswith(a['id']+' ')}
      for a in plan['actors']}
cams={m.camera.name:m.camera for m in scene.timeline_markers}
report=json.loads((out/'evidence.json').read_text(encoding='utf8'))
motion={s['id']:report[s['id']]['motion'] for s in plan['shots']}
# Set dressing is built in rebuild.py. Check the actual rendered set too.
for obj in scene.objects:
    if obj.type!='MESH' or obj.parent or any(obj.name in group for group in cast.values()):
        continue
    axes=list(zip(*(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)))
    plan['assets'].append(dict(id=obj.name,position=[(min(a)+max(a))/2 for a in axes],
                               size=[max(a)-min(a) for a in axes]))
from geometry_qa import obstacles
for s in plan['shots']:
    motion[s['id']]['collisions']=check_collisions(s,obstacles(plan))
evidence=capture_evidence(plan,scene,cast,cams,motion,out,False)
for shot in evidence.values():
    for row in shot['samples']:
        row['image']='frames/%04d.png'%row['frame']
        assert (out/row['image']).exists()
        print(row['frame'],[x['head']['visible'] for x in row['people'].values()])
for name,data in [('evidence',evidence),('geometry',inspect(plan)),('resolved',plan)]:
    (out/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
print('Verified',len(scene.objects),'objects',len(cams),'cameras')

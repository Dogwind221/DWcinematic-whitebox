"""Rebuild the same stage for both takes. Blender 5.2, factory-startup only."""
import bpy
from pathlib import Path
from mathutils import Vector
from math import sin, cos, pi, radians
import sys, json, argparse, random

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'agents'))
from blender_execute import setup, material, box, assign, sphere, capture_evidence
from storyboard import load
from geometry_qa import inspect

parser=argparse.ArgumentParser()
parser.add_argument('output', type=Path)
parser.add_argument('--take',choices=['skill','control'], default='skill')
parser.add_argument('--batch',type=int,choices=[1,2,3],default=3)
parser.add_argument('--frames',type=int,nargs='+')
parser.add_argument('--animation',action='store_true')
parser.add_argument('--gpu',action='store_true')
parser.add_argument('--draft',action='store_true')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
out=args.output.resolve()/args.take
out.mkdir(exist_ok=True,parents=True)
plan=load(HERE/(args.take+'.json'))
scene,cast,cams,motion=setup(plan,'CYCLES')
if args.gpu:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='OPTIX'
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use=d.type=='OPTIX'
    if any(d.use for d in prefs.devices):
        scene.cycles.device='GPU'
        scene.cycles.denoising_use_gpu=True
scene.cycles.samples=6 if args.draft else 18
scene.cycles.max_bounces=3
scene.cycles.use_adaptive_sampling=True
scene.render.use_file_extension=True
scene.cycles.seed=42
scene.render.resolution_percentage=60 if args.draft else 100
scene.render.use_persistent_data=True
scene.view_settings.look=plan.get('look','AgX - Medium High Contrast')
scene.view_settings.exposure=plan.get('exposure',0.)
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.32,.38,.49,1)
rng=random.Random(712)
for item in plan['lights']:
    bpy.data.objects['Light '+item['id']].data.color=item['color']

def finish(name,v,r=.5,metal=0,glow=0):
    m=material(name,v,r,False,metal)
    p=m.node_tree.nodes['Principled BSDF']
    if glow:
        p.inputs['Emission Color'].default_value=(1,.75,.45,1)
        p.inputs['Emission Strength'].default_value=glow
    return m

iron=finish('Blackened steel',.047,.27,.64)
brass=finish('Edge trim',.34,.25,.74)
plaster=material('Limewash',.26,.81,True)
stone=material('Rain stained stone',.13,.57,True)
wet=finish('Wet slate',.094,.19,.16)
wood=material('Oiled oak',.115,.43,True)
glass=finish('Opal glass',.52,.3,0,5)
panel=finish('Waiting room',.22,.37,0,.73)
dim=finish('Frosted glass',.12,.4,0,.24)
night=finish('Unlit pane',.042,.26,.3)
# Large ripples in reflections without displacing actors.
n=wet.node_tree.nodes
tex=n.new('ShaderNodeTexNoise')
tex.inputs['Scale'].default_value=12
tex.inputs['Detail'].default_value=5
bump=n.new('ShaderNodeBump')
bump.inputs['Strength'].default_value=.24
bump.inputs['Distance'].default_value=.029
wet.node_tree.links.new(tex.outputs['Fac'],bump.inputs['Height'])
wet.node_tree.links.new(bump.outputs['Normal'],n['Principled BSDF'].inputs['Normal'])

def rod(name,a,b,r,m):
    direction=Vector(b)-Vector(a)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=r,depth=direction.length,location=(Vector(a)+Vector(b))/2)
    obj=assign(bpy.context.object,name,m)
    obj.rotation_euler=direction.to_track_quat('Z','Y').to_euler()
    return obj

def stage():
    box('Road',(0,0,-.27),(46,32,.1),wet)
    box('Platform',(0,1.57,-.12),(32,5.57,.221),stone)
    for k in range(-9,10):
        box('Coping',(1.5*k,-1.19,-.085),(1.49,.28,.155),plaster,.012)
        box('Slate',(1.5*k,1.54,-.012),(1.493,5.17,.024),wet,.004)
    box('Soffit',(0,1.46,3.36),(30,5.9,.14),wood)
    box('Drip edge',(0,-1.47,3.23),(30,.14,.31),iron,.014)
    box('Edge glint',(0,-1.55,3.09),(30,.035,.025),brass,.005)
    for i in range(-6,7):
        x=2.4*i
        box('Joist',(x,1.45,3.21),(.12,5.74,.15),iron)
        if i%2==0: continue
        y=-.87
        rod('Cast column',(x,y,0),(x,y,3.17),.102,iron)
        for z,r,h in [(.19,.186,.38),(.41,.15,.08),(.48,.129,.04),(2.45,.13,.06),(2.95,.145,.13),(3.06,.21,.11)]:
            rod('Collar',(x,y,z-h/2),(x,y,z+h/2),r,brass if h<.1 else iron)
        for s in [-1,1]:
            rod('Brace',(x,y,2.48),(x+s*.94,y,3.12),.048,iron)
            for j in range(1,5):
                rod('Fan',(x+s*j*.16,y,2.48+.109*j),(x+s*j*.16,y,3.13),.012,brass)
    box('Fascia',(0,-.87,3.17),(30,.15,.17),iron)
    # Broken joints and recessed bays keep the wall legible in grey.
    box('Station',(0,4.61,1.75),(36,.42,4),plaster)
    box('Dado',(0,4.31,.37),(36,.22,.74),stone)
    for i in range(-6,7):
        x=i*2.55+.32
        box('Pier',(x-1.28,4.25,1.64),(.29,.43,3.3),stone)
        box('Recess',(x,4.35,1.83),(2.19,.16,2.31),wood)
        box('Glazing',(x,4.25,1.84),(2.02,.04,2.1),[dim,night,panel,dim][i%4])
        for j in [-.68,-.34,0,.34,.68]:
            box('Sash',(x+j,4.19,1.84),(.034,.075,2.16),iron,.005)
        for z in [.81,2.19,2.58,2.88]:
            box('Crossbar',(x,4.18,z),(2.07,.08,.052),iron,.005)
        box('Sill',(x,4.13,.73),(2.24,.39,.106),stone)
stage()

def details():
    for x in (-6.5,-3.65,-.06,3.5,6.65):
        rod('Pendant',(x,1.35,2.6),(x,1.35,3.3),.013,iron)
        rod('Socket',(x,1.35,2.53),(x,1.35,2.67),.067,brass)
        globe=sphere('Opal bulb',glass,(.133,.133,.158))
        globe.location=(x,1.35,2.425)
        bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.27,radius2=.076,depth=.119,location=(x,1.35,2.54))
        assign(bpy.context.object,'Shade',iron)
        rod('Reflector',(x,1.35,2.46),(x,1.35,2.49),.267,brass)
    for x in [-4.2,.04,4.6]:
        for j in range(4):
            box('Seat',(x,2.74+j*.126,.47),(2.12,.111,.066),wood,.012)
            box('Back',(x,3.22+j*.012,.635+j*.111),(2.12,.048,.092),wood,.009)
        for s in [-1,1]:
            for y in [2.77,3.12]:
                rod('Leg',(x+.81*s,y,0),(x+.81*s,y,.46),.044,iron)
            rod('Support',(x+.81*s,3.15,.44),(x+.81*s,3.26,1),.023,iron)
            box('Rail',(x+.81*s,2.94,.405),(.075,.52,.068),iron)
    for i in range(54):
        x=rng.uniform(-6,6)
        box('Chipped edge',(x,-1.333,-rng.uniform(.04,.14)),(rng.uniform(.02,.17),.006,.012),stone,.002)
    for k in range(-9,10):
        x=k*.52
        if abs(x)>=2.75:
            rod('Railing',(x,-3.02,.02),(x,-3.02,1.09),.018,iron)
    for side in (-1,1):
        for z in (.21,1.07):
            rod('Rail',(2.75*side,-3.02,z),(5*side,-3.02,z),.037,iron)
    # Lamp reflections on the slate come from the geometry itself.
    for x in [-2.4,2.4]:
        for z in [.75,1.09,1.42,1.76,2.1,2.44,2.78]:
            stud=sphere('Rivet',brass,(.014,.011,.014))
            stud.location=(x,-.97,z)
if args.batch>=2: details()

def tailored(name,second):
    parts=cast[name]
    head=parts['head']
    torso=parts['torso']
    skin=head.data.materials[0]
    cloth=torso.data.materials[0]
    hair=finish(name+' hair',.043 if second else .044,.49)
    scarf=finish(name+' collar',.145 if second else .36,.84)
    for part in ('eye_L','eye_R','pupil_L','pupil_R','nose','pelvis'):
        parts[part].hide_render=True
        parts[part].hide_set(True)
    def shell(label,parent,rings,mat):
        verts=[]
        faces=[]
        count=40
        for i,(z,w,d,offset) in enumerate(rings):
            for j in range(count):
                t=j*2*pi/count
                verts.append((w*sin(t),d*cos(t)+offset,z))
                if i:
                    a=count*(i-1)+j
                    b=count*(i-1)+(j+1)%count
                    faces.append((a,a+count,b+count,b))
        faces.extend([tuple(range(count)),tuple(reversed(range(len(verts)-count,len(verts))))])
        mesh=bpy.data.meshes.new(label)
        mesh.from_pydata(verts,[],faces)
        obj=bpy.data.objects.new(label,mesh)
        obj.parent=parent
        scene.collection.objects.link(obj)
        mesh.materials.append(mat)
        for face in mesh.polygons: face.use_smooth=True
        obj.modifiers.new('Tailor','SUBSURF').levels=2
        return obj
    def oval(label,parent,loc,scale,m,angle=0):
        obj=sphere(label,m,scale)
        obj.parent=parent
        obj.location=loc
        obj.rotation_euler.x=angle
        return obj
    # Local dimensions follow the keyed pose and clothing of each performer.
    head.hide_render=True
    head.hide_set(True)
    torso.hide_render=True
    torso.hide_set(True)
    shell('Profile',head,[(-.93,.12,.16,.45),(-.87,.43,.47,.32),(-.61,.68,.7,.16),
        (-.16,.91,.94,.036),(.21,.9,.99,0),(.68,.74,.79,0),(1,.22,.32,0)],skin)
    shell('Silhouette',head,[(-.58,.73,.41,-.5),(-.1,1.01,.69,-.38),
        (.36,1.03,.86,-.24),(.51,.98,1.17,-.05),(.95,.79,.94,-.08),(1.15,.28,.32,-.06),(1.15,.05,.1,0)],hair)
    if second:
        oval('Chignon',head,(0,-.95,-.23),(.52,.54,.44),hair)
    else:
        oval('Part',head,(-.23,.49,.72),(.77,.65,.31),hair,.14)
    for s in [-1,1]:
        oval('Temple',head,(s*.8,.14,.19),(.18,.49,.49),hair,-.21)
        oval('Ear',head,(s*.858,.03,-.164),(.108,.167,.203),skin)
        if second: oval('Drop',head,(s*.896,.08,-.394),(.058,.065,.072),brass)
        eye=oval('Lid',head,(s*.339,.873,.015),(.132,.045,.048),hair)
        for f in range(1,91):
            eye.scale.z=.009 if f in ([44,72] if second else [12,63]) else .026
            eye.keyframe_insert('scale',frame=f)
        oval('Brow',head,(s*.337,.889,.156),(.185,.067,.027),hair)
    oval('Bridge',head,(0,.957,-.082),(.101,.122,.266),skin,.48)
    oval('Lip',head,(0,.902,-.47),(.148,.021,.017),scarf)
    shell('Overcoat',torso,[(-1.83,1.022,1.26,0),(-1.79,1.04,1.28,0),
        (-.73,.867,1.09,0),(-.22,.75,.94,0),(.29,.89,1.01,0),
        (.63,1.12,.88,0),(.785,.89,.74,0),(.89,.41,.57,0)],cloth)
    shell('Fold',torso,[(.58,.39,.62,0),(.745,.61,.9,0),(.93,.465,.815,-.065),
        (1.02,.456,.81,-.04),(1.06,.39,.68,0)],scarf)
    for k in range(3):
        oval('Button',torso,(0,.993,-.04-.34*k),(.046,.069,.036),brass)
    for s in [-1,1]:
        obj=oval('Lapel',torso,(s*.275,.75,.438),(.148,.126,.385),scarf,.4)
        obj.rotation_euler.y=s*.45
        oval('Sleeve',torso,(s*.89,0,.512),(.278,.678,.267),cloth)
if args.batch>=3:
    tailored('Lin',False)
    tailored('Yu',True)

print('Scene objects',len(scene.objects),'Mesh vertices',sum(len(o.data.vertices) for o in scene.objects if o.type=='MESH'))
scene.frame_set(1)
scene.camera=cams[plan['shots'][0]['id']]
scene.render.filepath='//frames/'
if not args.draft:
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'scene.blend'))
if args.frames:
    for frame in args.frames:
        scene.frame_set(frame)
        scene.camera=cams[next(s['id'] for s in plan['shots'] if s['start']<=frame<=s['end'])]
        scene.render.filepath=str(out/('hero-%03d.png'%frame))
        bpy.ops.render.render(write_still=True)
if args.animation:
    folder=out/'frames'
    folder.mkdir(exist_ok=True)
    for frame in range(1,scene.frame_end+1):
        scene.frame_set(frame)
        scene.camera=cams[next(s['id'] for s in plan['shots'] if s['start']<=frame<=s['end'])]
        scene.render.filepath=str(folder/('%04d.png'%frame))
        bpy.ops.render.render(write_still=True)
    evidence=capture_evidence(plan,scene,cast,cams,motion,out,False)
    for shot in evidence.values():
        for row in shot['samples']:
            row['image']='frames/%04d.png'%row['frame']
    for name,data in [('geometry',inspect(plan)),('evidence',evidence)]:
        (out/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2), encoding='utf8')

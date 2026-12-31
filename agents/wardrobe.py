"""Optional stylized coat silhouette attached to the normal keyed pose."""
from math import cos, sin, pi
import bpy
from acting import reaction


def dress(scene,actor,parts,material,sphere,level=None):
    name=actor['id']
    second=actor.get('hair')=='bun'
    head=parts['head']
    torso=parts['torso']
    skin=head.data.materials[0]
    cloth=torso.data.materials[0]
    brass=material('Ear stud',.38,.27,False,.72)
    hair=material(name+' hair',.043 if second else .044,.49)
    scarf=material(name+' collar',.145 if second else .36,.84)
    for part in ('eye_L','eye_R','pupil_L','pupil_R','nose','pelvis'):
        parts[part].hide_render=True
        parts[part].hide_set(True)
    def shell(label,parent,rings,mat):
        verts=[]
        faces=[]
        count={'draft':12,'reference':18,'cinematic':28}.get(level,40)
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
        sub=obj.modifiers.new('Tailor','SUBSURF')
        sub.render_levels=sub.levels=1 if level in ('draft','reference') else 2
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
        for f in range(1,scene.frame_end+1):
            eye.scale.z=.009 if f in actor.get('blinks',[]) else .045
            eye.keyframe_insert('scale',frame=f)
        brow=oval('Brow',head,(s*.337,.889,.156),(.185,.067,.027),hair)
        if actor.get('reactions'):
            for f in range(1,scene.frame_end+1):
                brow.location.z=.156+reaction(actor,f)[4]
                brow.keyframe_insert('location',frame=f)
    oval('Bridge',head,(0,.957,-.082),(.101,.122,.266),skin,.48)
    oval('Lip',head,(0,.902,-.47),(.148,.021,.017),scarf)
    hem=-1.08 if actor.get('performance')=='natural' else -1.83
    shell('Overcoat',torso,[(hem,1.022,1.26,0),(hem+.04,1.04,1.28,0),
        (-.73,.867,1.09,0),(-.22,.75,.94,0),(.29,.89,1.01,0),
        (.63,1.12,.88,0),(.785,.89,.74,0),(.89,.41,.57,0)],cloth)
    shell('Fold',torso,[(.58,.39,.62,0),(.745,.61,.9,0),(.93,.465,.815,-.065),
        (1.02,.456,.81,-.04),(1.06,.39,.68,0)],scarf)
    if level in ('reference','cinematic'):
        # Small shapes tied to the moving torso, no cloth cache.
        oval('Belt',torso,(0,0,-.52),(.922,1.075,.072),scarf)
        for side in (-1,1):
            seam=oval('Pocket welt',torso,(side*.57,.866,-.86),(.217,.071,.039),scarf)
            seam.rotation_euler.y=side*.34
    for k in range(3):
        oval('Button',torso,(0,.993,-.04-.34*k),(.046,.069,.036),brass)
    for s in [-1,1]:
        obj=oval('Lapel',torso,(s*.275,.75,.438),(.148,.126,.385),scarf,.4)
        obj.rotation_euler.y=s*.45
        oval('Sleeve',torso,(s*.89,0,.512),(.278,.678,.267),cloth)

"""Blender execution engine. Run with blender -b --python ... -- plan.json output_dir.

Every asset is created separately and retained as an editable object.
Each frame is derived from the same storyboard data shared with the scorer.
"""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0,str(Path(__file__).resolve().parent))
from storyboard import load
from geometry_qa import inspect, obstacles
from performance import state_at
from camera_motion import bake_camera


def material(name, value, rough=.65, worn=False, metal=0):
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=(value,value,value,1)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    p=nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(value,value,value,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if worn:
        noise=nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value=8
        noise.inputs['Detail'].default_value=3
        ramp=nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color=(value*.57,)*3+(1,)
        ramp.color_ramp.elements[1].color=(min(value*1.18,1),)*3+(1,)
        mat.node_tree.links.new(noise.outputs['Fac'],ramp.inputs[0])
        mat.node_tree.links.new(ramp.outputs['Color'],p.inputs['Base Color'])
        bump=nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.16
        bump.inputs['Distance'].default_value=.035
        mat.node_tree.links.new(noise.outputs['Fac'],bump.inputs['Height'])
        mat.node_tree.links.new(bump.outputs['Normal'],p.inputs['Normal'])
    return mat


def assign(obj,name,mat):
    obj.name=name
    obj.data.materials.append(mat)
    return obj


def box(name,position,size,mat,bevel=.035):
    bpy.ops.mesh.primitive_cube_add(size=1,location=position)
    obj=assign(bpy.context.object,name,mat)
    obj.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        b=obj.modifiers.new('Edge wear','BEVEL')
        b.width=min(bevel,min(size)*.2)
        b.segments=3
        obj.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return obj


def sphere(name,mat,scale=(1,1,1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20,ring_count=12)
    obj=assign(bpy.context.object,name,mat)
    obj.scale=scale
    for f in obj.data.polygons: f.use_smooth=True
    return obj


def segment_visual(name,mat):
    return sphere(name,mat)


def place_segment(obj,a,b,radius):
    obj.location=(a+b)*.5
    obj.rotation_mode='QUATERNION'
    obj.rotation_quaternion=(b-a).to_track_quat('Z','Y')
    obj.scale=(radius,radius,max(radius,(b-a).length*.57))


def create_actor(actor):
    name=actor['id']
    gray=actor.get('gray',.48)
    skin=material(name+' head/hand',.63,.72)
    cloth=material(name+' clothing',gray,.82)
    dark=material(name+' shoes',.16,.78)
    eye=material(name+' pupils',.065,.48)
    white=material(name+' eyes',.8,.5)
    objects={}
    for part,mat in [('torso',cloth),('pelvis',cloth),('neck',skin),('head',skin)]:
        objects[part]=sphere(name+' '+part,mat)
    for side in ['L','R']:
        for part,mat in [('upper_arm',cloth),('forearm',cloth),('hand',skin),
                         ('thigh',cloth),('calf',cloth),('foot',dark),
                         ('eye',white),('pupil',eye)]:
            objects[part+'_'+side]=sphere(name+' '+part+' '+side,mat)
    objects['nose']=sphere(name+' nose',skin)
    return objects


def animate_actor(actor,objects,pose,frame):
    h=actor.get('height',1.72)
    f=pose['body_forward']
    r=Vector((f[1],-f[0],0))
    u=Vector((0,0,1))
    head=pose['head']
    hf=pose['head_forward']
    hr=pose['head_right']
    eye=pose['eye_forward']
    for part,center,scale in [
        ('torso',(pose['hip']+pose['chest'])*.5,(h*.145,h*.092,h*.18)),
        ('pelvis',pose['hip'],(h*.12,h*.085,h*.095)),
        ('head',head,(h*.081,h*.074,h*.104)),
        ('nose',head+hf*h*.075-u*h*.012,(h*.023,h*.027,h*.025))]:
        obj=objects[part]
        obj.location=center
        obj.rotation_mode='QUATERNION'
        orient=hf if part in ('head','nose') else f
        # Y forward and Z up using a horizontal/tilted aim.
        obj.rotation_quaternion=orient.to_track_quat('Y','Z')
        obj.scale=scale
    place_segment(objects['neck'],pose['chest'],pose['neck'],h*.041)
    for side,sign in [('L',-1),('R',1)]:
        for part,a,b,rad in [
            ('upper_arm','shoulder','elbow',.043),('forearm','elbow','hand',.035),
            ('thigh','hip','knee',.055),('calf','knee','foot',.043)]:
            place_segment(objects[part+'_'+side],pose[a+'_'+side],pose[b+'_'+side],h*rad)
        hand=objects['hand_'+side]
        hand.location=pose['hand_'+side]; hand.scale=(h*.031,h*.038,h*.035)
        foot=objects['foot_'+side]
        foot.location=pose['foot_'+side]+f*h*.035;foot.scale=(h*.043,h*.078,h*.031)
        foot.rotation_mode='QUATERNION'; foot.rotation_quaternion=f.to_track_quat('Y','Z')
        e=head+hf*h*.061+hr*(sign*h*.031)+u*h*.018
        obj=objects['eye_'+side];obj.location=e
        obj.scale=(h*.011,h*.011,h*.011*pose['blink'])
        obj=objects['pupil_'+side];obj.location=e+eye*h*.009
        obj.scale=(h*.006,h*.006,h*.007*pose['blink'])
    for obj in objects.values():
        for channel in ['location','scale']:
            obj.keyframe_insert(channel,frame=frame)
        if obj.rotation_mode=='QUATERNION':
            obj.keyframe_insert('rotation_quaternion',frame=frame)


def asset_mat(asset,materials):
    return materials.get(asset.get('material','concrete'),materials['concrete'])


def create_asset(a,materials):
    mat=asset_mat(a,materials)
    return box(a['id'],a['position'],a['size'],mat,a.get('bevel',.025))


def add_lights(plan):
    for i,item in enumerate(plan['lights']):
        data=bpy.data.lights.new('Area %02d'%i,'AREA')
        data.energy=item['energy'];data.shape='DISK';data.size=item.get('size',3)
        obj=bpy.data.objects.new('Light '+item.get('id',str(i)),data)
        bpy.context.scene.collection.objects.link(obj)
        obj.location=item['position']
        obj.rotation_euler=(Vector(item['target'])-obj.location).to_track_quat('-Z','Y').to_euler()


def setup(plan,engine):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.engine=engine
    scene.render.resolution_x,scene.render.resolution_y=plan['resolution']
    scene.render.resolution_percentage=100
    scene.render.fps=plan['fps']
    scene.frame_start=1;scene.frame_end=plan['shots'][-1]['end']
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.film_transparent=False
    scene.world=bpy.data.worlds.new('Atmosphere')
    scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.18,.18,.18,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=plan.get('ambient',.25)
    scene.view_settings.view_transform='AgX'
    if engine=='CYCLES':
        scene.cycles.samples=plan.get('render_samples',8)
        scene.cycles.use_denoising=True
        scene.cycles.max_bounces=4
    materials={
        'concrete':material('Worn concrete',.42,.8,True),
        'plaster':material('Aged plaster',.58,.82,True),
        'wood':material('Weathered timber',.28,.7,True),
        'metal':material('Brushed metal',.30,.37,True,.5),
        'floor':material('Polished stone',.26,.48,True),
        'glass':material('Muted glazing',.19,.23,False,.35),
        'paper':material('Paper',.82,.75),
    }
    for asset in plan.get('assets',[]): create_asset(asset,materials)
    actors={a['id']:create_actor(a) for a in plan['actors']}
    props={p['id']:create_asset(p,materials) for p in plan.get('props',[])}
    for frame in range(scene.frame_start,scene.frame_end+1):
        poses,positions=state_at(plan,frame)
        for actor in plan['actors']:
            animate_actor(actor,actors[actor['id']],poses[actor['id']],frame)
        for name,position in positions.items():
            obj=props[name];obj.location=position;obj.keyframe_insert('location',frame=frame)
    add_lights(plan)
    cameras={}
    boxes = obstacles(plan)
    motion={}
    for shot in plan['shots']:
        spec=dict(shot)
        spec['obstacles']=boxes
        spec['sensor_size']=[36,36*plan['resolution'][1]/plan['resolution'][0]]
        data=bpy.data.cameras.new(shot['id']);data.sensor_width=36;data.sensor_fit='HORIZONTAL'
        data.clip_start=.04
        cam=bpy.data.objects.new(shot['id'],data);scene.collection.objects.link(cam)
        if 'focus' in spec: data.dof.aperture_fstop=shot.get('fstop',4.5)
        motion[shot['id']]=bake_camera(cam,spec)
        cameras[shot['id']]=cam
        marker=scene.timeline_markers.new(shot['id'],frame=shot['start']);marker.camera=cam
    scene.camera=cameras[plan['shots'][0]['id']]
    return scene,actors,cameras,motion


def samples_for(shot):
    return sorted({shot['start'],(shot['start']+shot['end'])//2,shot['end'],
                   *shot.get('key_frames',[]), *(c['frame'] for c in shot.get('checks',[]))})


def visible(scene,camera,point,objects):
    coord=world_to_camera_view(scene,camera,point)
    inside=coord.z>0 and .03<=coord.x<=.97 and .03<=coord.y<=.97
    if not inside:
        return {'visible':False,'screen':[round(coord.x,3),round(coord.y,3)],'inside':False}
    direction=point-camera.location
    dg=bpy.context.evaluated_depsgraph_get()
    hit,loc,normal,index,obj,matrix=scene.ray_cast(dg,camera.location,direction.normalized(),distance=max(0,direction.length-.015))
    seen=(not hit) or obj.name in objects
    return {'visible':bool(seen),'screen':[round(coord.x,3),round(coord.y,3)],'inside':True}


def capture_evidence(plan,scene,actors,cameras,motion,out,render):
    evidence={}
    for shot in plan['shots']:
        camera=cameras[shot['id']]
        samples=[]
        for frame in samples_for(shot):
            scene.frame_set(frame);scene.camera=camera
            poses,props=state_at(plan,frame)
            people={}
            for name in shot['subjects']:
                p=poses[name]
                own={child.name for part in actors[name].values()
                     for child in (part, *part.children_recursive)}
                people[name]={'head':visible(scene,camera,p['head'],own),
                              'L':visible(scene,camera,p['hand_L'],own),
                              'R':visible(scene,camera,p['hand_R'],own),
                              'attention':p['attention'],'sit':p['sit'],
                              'origin':list(p['origin'])}
            path=out/'stills'/f"{shot['id']}_{frame:04d}.png"
            if render:
                scene.render.filepath=str(path)
                bpy.ops.render.render(write_still=True)
            samples.append({'frame':frame,'image':path.relative_to(out).as_posix(),
                            'people':people,'prop_positions':{k:list(v) for k,v in props.items()}})
        evidence[shot['id']]={'motion':motion[shot['id']],'samples':samples}
    return evidence


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('plan');parser.add_argument('output')
    parser.add_argument('--engine',default='CYCLES',choices=['CYCLES','BLENDER_EEVEE'])
    parser.add_argument('--mode',choices=['stills','animation','both','build','conditioning'],default='both')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    plan=load(args.plan)
    out=Path(args.output).resolve();out.mkdir(exist_ok=True,parents=True)
    (out/'stills').mkdir(exist_ok=True)
    qa = inspect(plan)
    (out/'geometry.json').write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding='utf8')
    scene,actors,cameras,motion=setup(plan,args.engine)
    scene.frame_set(1)
    scene.camera=cameras[plan['shots'][0]['id']]
    scene.render.filepath='//frames/'
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'scene.blend'))
    if args.mode == 'conditioning':
        from conditioning import export
        export(scene, cameras, plan, out/'conditioning')
        return
    evidence=capture_evidence(plan,scene,actors,cameras,motion,out,args.mode in ('stills','both'))
    (out/'evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    if args.mode in ('animation','both'):
        folder=out/'frames';folder.mkdir(exist_ok=True)
        scene.render.filepath=str(folder)+'/'
        scene.frame_set(1)
        bpy.ops.render.render(animation=True)
    print('WHITEBOX_COMPLETE',str(out),flush=True)


if __name__=='__main__':
    main()

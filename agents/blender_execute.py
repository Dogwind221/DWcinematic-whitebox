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
from resource_monitor import TIERS, disk_guard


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
    for side in set(actor.get('finger_sides',[])):
        for i in range(5):
            key='digit_'+side+str(i)
            objects[key]=sphere(name+' '+key,skin)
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
        orient=hf if part in ('head','nose') else pose['torso_forward'] if part=='torso' else f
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
        if actor.get('performance')=='natural':
            hand.rotation_mode='QUATERNION'
            direction=(hand.location-pose['elbow_'+side]).normalized()
            kind,w=pose.get('palm_'+side,('',0.))
            if kind in ('stop','raise'):
                direction=direction.lerp(u,w*.97).normalized()
            hand.rotation_quaternion=direction.to_track_quat('Z','Y')
            hand.scale=(h*(.028+.006*w),h*.021,h*(.048+.009*w))
        if side in actor.get('finger_sides',[]):
            curl=pose.get('grip_'+side,0.)
            hand.scale.z=h*.032
            lateral=hand.rotation_quaternion @ Vector((1,0,0))
            normal=hand.rotation_quaternion @ Vector((0,1,0))
            for i in range(5):
                base=hand.location+lateral*h*((i-1.5)*.012 if i<4 else sign*.024)
                base+=direction*h*(.024 if i<4 else .006)
                tip=base+direction*h*(.032-.018*curl)+normal*h*(.026*curl if i<4 else .028)
                place_segment(objects['digit_'+side+str(i)],base,tip,h*.0057)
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


def create_asset(a,materials,cache=None,segments=32,edges=3):
    mat=asset_mat(a,materials)
    kind=a.get('shape','box')
    key=(kind,tuple(a['size']),mat.name,a.get('bevel',.025),segments,edges)
    if cache is not None and key in cache:
        obj=cache[key].copy()
        obj.name=a['id']
        obj.location=a['position']
        bpy.context.scene.collection.objects.link(obj)
    elif kind=='box':
        obj=box(a['id'],a['position'],a['size'],mat,a.get('bevel',.025))
    elif kind=='sphere':
        obj=sphere(a['id'],mat,tuple(v/2 for v in a['size']))
        obj.location=a['position']
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=segments,radius1=.5,
            radius2=.14 if kind=='shade' else .5,depth=1,location=a['position'])
        obj=assign(bpy.context.object,a['id'],mat)
        obj.dimensions=a['size']
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        bevel=obj.modifiers.new('Edge wear','BEVEL')
        bevel.width=min(.012,min(a['size'])*.1)
        bevel.segments=2
        obj.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    if cache is not None and key not in cache:
        for mod in obj.modifiers:
            if mod.type=='BEVEL': mod.segments=edges
        cache[key]=obj
    if 'group' in a:
        obj['component']=a['group']
        obj['priority']=a.get('priority','B')
    return obj


def add_lights(plan):
    for i,item in enumerate(plan['lights']):
        data=bpy.data.lights.new('Area %02d'%i,'AREA')
        data.color=item.get('color',[1,1,1])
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
    scene.view_settings.exposure=plan.get('exposure',0.)
    if 'look' in plan: scene.view_settings.look=plan['look']
    if engine=='CYCLES':
        if plan.get('device')=='OPTIX':
            prefs=bpy.context.preferences.addons['cycles'].preferences
            if 'OPTIX' in {item[0] for item in prefs.get_device_types(bpy.context)}:
                prefs.compute_device_type='OPTIX'
                prefs.refresh_devices()
                for device in prefs.devices: device.use=device.type=='OPTIX'
                if any(d.use for d in prefs.devices):
                    scene.cycles.device='GPU'
                    scene.cycles.denoising_use_gpu=True
        scene.cycles.samples=plan.get('render_samples',8)
        scene.cycles.use_denoising=True
        scene.cycles.max_bounces=TIERS[plan['quality']][4] if 'quality' in plan else 4
        scene.render.use_persistent_data=plan.get('quality') in ('reference','cinematic')
    materials={
        'concrete':material('Worn concrete',.42,.8,True),
        'plaster':material('Aged plaster',.58,.82,True),
        'wood':material('Weathered timber',.28,.7,True),
        'metal':material('Brushed metal',.30,.37,True,.5),
        'floor':material('Polished stone',.26,.48,True),
        'glass':material('Muted glazing',.19,.23,False,.35),
        'paper':material('Paper',.82,.75),
        'fabric':material('Woven cloth',.215,.87,True),
        'marble':material('Honed stone',.52,.29,True),
    }
    if any(a.get('material') in ('iron','slate','brass','milkglass','opal') for a in plan.get('assets',[])+plan.get('props',[])):
        materials.update(iron=material('Dark steel',.048,.31,True,.56),
                         brass=material('Trim',.27,.27,True,.73),
                         slate=material('Stone paving',.135,.24,True,.13))
        for name,power in [('milkglass',.53),('opal',5)]:
            mat=materials[name]=material(name,.22,.43)
            shader=mat.node_tree.nodes.get('Principled BSDF')
            shader.inputs['Emission Color'].default_value=(*plan.get('practical_color',[1,.82,.64]),1)
            shader.inputs['Emission Strength'].default_value=power
    cache={}
    level=plan.get('quality')
    for asset in plan.get('assets',[]):
        if level:
            _,_,_,segments,_,edges=TIERS[level]
            # Keep silhouettes. Spend bevel and radial detail on readable objects.
            if asset.get('priority')=='C' or max(asset['size'])<.18:
                edges,segments=1,min(segments,12)
            create_asset(asset,materials,cache,segments,edges)
        else:
            create_asset(asset,materials)
    actors={a['id']:create_actor(a) for a in plan['actors']}
    props={p['id']:create_asset(p,materials) for p in plan.get('props',[])}
    for frame in range(scene.frame_start,scene.frame_end+1):
        poses,positions=state_at(plan,frame)
        for actor in plan['actors']:
            animate_actor(actor,actors[actor['id']],poses[actor['id']],frame)
        for name,position in positions.items():
            obj=props[name];obj.location=position;obj.keyframe_insert('location',frame=frame)
    for actor in plan['actors']:
        if actor.get('wardrobe')=='coat':
            from wardrobe import dress
            dress(scene,actor,actors[actor['id']],material,sphere,level)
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
                for side in ('L','R'):
                    if 'palm_'+side in p:
                        obj=actors[name]['hand_'+side]
                        people[name][side]=visible(scene,camera,p['hand_'+side],{obj.name})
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
    parser.add_argument('--mode',choices=['stills','animation','both','build','conditioning','controls'],default='both')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    plan=load(args.plan)
    out=Path(args.output).resolve();out.mkdir(exist_ok=True,parents=True)
    if args.mode in ('animation','both'): disk_guard(plan,out)
    (out/'stills').mkdir(exist_ok=True)
    qa = inspect(plan)
    (out/'geometry.json').write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding='utf8')
    snapshot=out/'storyboard.json'
    if not snapshot.exists(): snapshot.write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf8')
    elif load(snapshot)!=plan: raise ValueError('Render folder contains a different storyboard')
    scene,actors,cameras,motion=setup(plan,args.engine)
    scene.frame_set(1)
    scene.camera=cameras[plan['shots'][0]['id']]
    scene.render.filepath='//frames/'
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'scene.blend'))
    if args.mode in ('conditioning','controls'):
        from conditioning import export
        export(scene,cameras,plan,out/'conditioning',actors if args.mode=='controls' else None)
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

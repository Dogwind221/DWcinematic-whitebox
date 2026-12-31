"""Blender 5.2 compositor: paired RGB and linear inverted Z for video conditioning."""
import json
from pathlib import Path
import bpy
from acting import reference_frames


def export(scene, cameras, plan, out, actors=None):
    out.mkdir(exist_ok=True,parents=True)
    (out/'storyboard.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf8')
    near, far = plan.get('depth_range', [.1, 15.])
    tree = bpy.data.node_groups.new('Video depth', 'CompositorNodeTree')
    scene.compositing_node_group = tree
    scene.view_layers[0].use_pass_z = True
    if actors: scene.view_layers[0].use_pass_object_index=True
    layer = tree.nodes.new('CompositorNodeRLayers')
    tree.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    tree.links.new(layer.outputs['Image'], tree.nodes.new('NodeGroupOutput').inputs[0])
    mapping = tree.nodes.new('ShaderNodeMapRange')
    mapping.clamp = True
    for socket, value in zip(list(mapping.inputs)[1:5], (near, far, 1., 0.)):
        socket.default_value = value
    tree.links.new(layer.outputs['Depth'], mapping.inputs[0])
    writer = tree.nodes.new('CompositorNodeOutputFile')
    writer.format.media_type = 'IMAGE'
    writer.format.file_format = 'PNG'
    writer.format.color_mode = 'BW'
    writer.format.color_depth = '16'
    writer.save_as_render = False
    writer.file_output_items.new('FLOAT', 'depth')
    tree.links.new(mapping.outputs[0], writer.inputs[0])
    manifest = {'near_m': near, 'far_m': far, 'encoding': 'PNG16, near=65535 far=0, linear clipped Z',
                'resolution': plan['resolution'], 'fps': plan['fps'], 'shots': []}
    mask_writers=[]
    if actors:
        for number,(name,parts) in enumerate(actors.items(),1):
            for part in parts.values():
                for obj in (part,*part.children_recursive): obj.pass_index=number
            mask=tree.nodes.new('CompositorNodeIDMask')
            if mask.inputs.get('Index'): mask.inputs['Index'].default_value=number
            else: mask.index=number
            tree.links.new(layer.outputs['Object Index'],mask.inputs[0])
            mw=tree.nodes.new('CompositorNodeOutputFile')
            mw.format.media_type='IMAGE'
            mw.format.file_format='PNG'
            mw.format.color_mode='BW'
            mw.format.color_depth='8'
            mw.save_as_render=False
            mw.file_output_items.new('FLOAT',f'actor{number:02}')
            tree.links.new(mask.outputs[0],mw.inputs[0])
            mask_writers.append((name,number,mw))
    for shot in plan['shots']:
        folder = out / shot['id']
        folder.mkdir(parents=True, exist_ok=True)
        writer.directory = str(folder)
        entry = {'id': shot['id'], 'intent': shot['intent']}
        for label, frame in reference_frames(shot):
            scene.frame_set(frame)
            scene.camera = cameras[shot['id']]
            writer.file_name = label + '_'
            rgb = folder / (label+'.png')
            depth = folder / (label+'_depth.png')
            for _,_,mw in mask_writers:
                mw.directory=str(folder)
                mw.file_name=label+'_'
            scene.render.filepath = str(rgb)
            bpy.ops.render.render(write_still=True)
            if not depth.is_file() or not rgb.is_file():
                raise RuntimeError(f'Incomplete conditioning output at {frame}')
            entry[label] = dict(frame=frame, rgb=rgb.relative_to(out).as_posix(),
                                depth=depth.relative_to(out).as_posix())
            if mask_writers:
                entry[label]['masks']={}
                for name,number,_ in mask_writers:
                    path=folder/f'{label}_actor{number:02}.png'
                    if not path.is_file(): raise RuntimeError(f'Missing mask {path}')
                    entry[label]['masks'][name]=path.relative_to(out).as_posix()
        manifest['shots'].append(entry)
    (out/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf8')

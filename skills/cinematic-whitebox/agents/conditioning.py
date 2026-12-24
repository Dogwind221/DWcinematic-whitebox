"""Blender 5.2 compositor: paired RGB and linear inverted Z for video conditioning."""
import json
from pathlib import Path
import bpy


def export(scene, cameras, plan, out):
    near, far = plan.get('depth_range', [.1, 15.])
    tree = bpy.data.node_groups.new('Video depth', 'CompositorNodeTree')
    scene.compositing_node_group = tree
    scene.view_layers[0].use_pass_z = True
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
    for shot in plan['shots']:
        folder = out / shot['id']
        folder.mkdir(parents=True, exist_ok=True)
        writer.directory = str(folder)
        entry = {'id': shot['id'], 'intent': shot['intent']}
        for label, frame in [('first', shot['start']), ('last', shot['end'])]:
            scene.frame_set(frame)
            scene.camera = cameras[shot['id']]
            writer.file_name = label + '_'
            rgb = folder / (label+'.png')
            depth = folder / (label+'_depth.png')
            scene.render.filepath = str(rgb)
            bpy.ops.render.render(write_still=True)
            if not depth.is_file() or not rgb.is_file():
                raise RuntimeError(f'Incomplete conditioning output at {frame}')
            entry[label] = dict(frame=frame, rgb=rgb.relative_to(out).as_posix(),
                                depth=depth.relative_to(out).as_posix())
        manifest['shots'].append(entry)
    (out/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf8')

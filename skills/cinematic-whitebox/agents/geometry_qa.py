"""Inspect camera sweeps and animated blocking in world and camera space."""
import argparse
import json
import math
from itertools import combinations
from pathlib import Path
from camera_motion import basis, camera_at, check_collisions, _segment_box, vec
from performance import state_at, target_point, active_event
from storyboard import load

CATEGORIES = ('penetration', 'out_of_frame', 'camera_collision', 'gaze', 'axis_crossing')


def obstacles(plan):
    return [{'id': a['id'],
             'min': [p-s/2 for p,s in zip(a['position'], a['size'])],
             'max': [p+s/2 for p,s in zip(a['position'], a['size'])]}
            for a in plan.get('assets', []) if a.get('collision', True)]


def in_frame(point, position, axis, lens, aspect, margin):
    forward, right, up = axis
    delta = point-position
    depth = delta.dot(forward)
    if depth < .04:
        return False
    half_width = 18 * (1-2*margin) * depth / lens
    return abs(delta.dot(right)) <= half_width and abs(delta.dot(up)) <= half_width/aspect


def inspect(plan):
    actors = {a['id']: a for a in plan['actors']}
    boxes = obstacles(plan)
    aspect = plan['resolution'][0] / plan['resolution'][1]
    issues = []
    last_side = None
    previous = {}
    seen = {}

    def record(kind, subject, frame, end=None, **details):
        end = frame if end is None else end
        # Count contiguous problem intervals, not bad pixels or bad frames.
        key = (shot['id'], kind, subject)
        old = seen.get(key)
        if old and frame <= old['end'] + 1:
            old['end'] = max(end, old['end'])
            return
        entry = dict(shot=shot['id'], kind=kind, subject=subject,
                     start=frame, end=end, **details)
        issues.append(entry)
        seen[key] = entry

    for shot in plan['shots']:
        pair = shot.get('axis', shot['subjects'] if len(shot['subjects']) == 2 else [])
        pair = tuple(sorted(pair))
        if not pair or shot.get('axis_reset'):
            last_side = None
        collisions = check_collisions(shot, boxes, shot.get('camera_radius', .1), all_segments=True)
        for hit in collisions['hits']:
            record('camera_collision', hit['obstacle'], *hit['frame_interval'])
        for frame in range(shot['start'], shot['end']+1):
            position, aim, lens = camera_at(shot, frame)
            camera_axes = basis(position, aim)
            if 'include_point' in shot and not in_frame(vec(shot['include_point']),position,
                    camera_axes,lens,aspect,shot.get('safe_margin',0)):
                record('out_of_frame','include_point',frame)
            poses, _ = state_at(plan, frame)
            for check in shot.get('checks',[]):
                if check['type']=='gesture' and frame==check['frame']:
                    hand='hand_'+check['hand']
                    if not in_frame(poses[check['actor']][hand],position,camera_axes,lens,aspect,.075):
                        record('out_of_frame',check['actor']+'.'+hand,frame)
            for name in shot['subjects']:
                pose = poses[name]
                for part in shot.get('framing_points', ['head']):
                    if not in_frame(pose[part], position, camera_axes, lens, aspect,
                                    shot.get('safe_margin', 0)):
                        record('out_of_frame', name+'.'+part, frame)
            for name, pose in poses.items():
                event = active_event(actors[name].get('attention'), frame)
                if event and frame >= event['start']+event.get('turn_frames', plan['fps']*.35):
                    target = target_point(event['target'], actors, frame)
                    delta = target-pose['head']
                    dot = pose['eye_forward'].dot(delta.normalized()) if delta.length else -1
                    angle = math.degrees(math.acos(max(-1, min(1, dot))))
                    if angle > event.get('max_angle', 20):
                        record('gaze', name, frame, angle_deg=round(angle, 2))
                    if isinstance(event['target'], str) and not event.get('allow_occlusion'):
                        for box in boxes:
                            if _segment_box(pose['head'], target, box['min'], box['max']) is not None:
                                record('gaze', name+'/'+box['id'], frame, reason='blocked')
                # Conservative tests of landmark centres against solid interiors.
                for part in ('head', 'chest', 'hip', 'knee_L', 'knee_R',
                             'foot_L', 'foot_R', 'hand_L', 'hand_R'):
                    point = pose[part]
                    start = previous.get((name, part), point)
                    for box in boxes:
                        if _segment_box(start, point, box['min'], box['max']) is not None:
                            record('penetration', name+'.'+part+'/'+box['id'], frame)
                    previous[name, part] = point
            # Torso/head overlap only. Hands are free to touch and transfer props.
            for a, b in combinations(poses, 2):
                for part, radius in [('head', .06), ('chest', .075), ('hip', .065)]:
                    distance = (poses[a][part]-poses[b][part]).length
                    threshold = radius * sum(actors[n].get('height', 1.72) for n in (a, b))
                    if distance < threshold:
                        record('penetration', a+'/'+b+'.'+part, frame, distance_m=round(distance, 3))
            if pair:
                a, b = [poses[name]['origin'] for name in pair]
                signed = (b-a).cross(position-a)[2]
                if abs(signed) > 1e-5:
                    if last_side and last_side[0] == pair and last_side[1]*signed < 0:
                        record('axis_crossing', '/'.join(pair), frame, previous_shot=last_side[2])
                    last_side = (pair, signed, shot['id'])
    return {'frames': plan['shots'][-1]['end'],
            'counts': {k: sum(i['kind'] == k for i in issues) for k in CATEGORIES},
            'issues': issues}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('plan', type=Path)
    result = inspect(load(parser.parse_args().plan))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(int(bool(result['issues'])))

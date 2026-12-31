# -*- coding: utf-8 -*-
"""Cinematic camera paths and checks. Units: metres, degrees, millimetres."""
import math
try:
    from mathutils import Vector
except ImportError:
    class Vector(tuple):
        def __new__(cls, v):
            return super().__new__(cls, map(float, v))
        def __add__(self, other):
            return Vector(a + b for a, b in zip(self, other))
        def __sub__(self, other):
            return Vector(a - b for a, b in zip(self, other))
        def __mul__(self, k):
            return Vector(a * k for a in self)
        __rmul__ = __mul__
        @property
        def length(self):
            return math.sqrt(self.dot(self))
        def normalized(self):
            return self * (1 / self.length) if self.length else self
        def dot(self, other):
            return sum(a * b for a, b in zip(self, other))
        def cross(self, other):
            x, y, z = self
            a, b, c = other
            return Vector((y*c-z*b, z*a-x*c, x*b-y*a))

MOVE_LABEL = {
    'static': '固定机位', 'dolly': '推进/拉远', 'truck': '横移',
    'pedestal': '升降', 'arc': '环绕', 'zoom': '变焦',
    'follow': '跟拍', 'compound': '复合运镜', 'dolly_zoom': '滑动变焦',
}
MOVE_TYPES = tuple(MOVE_LABEL)
STATIC_EPS = 0.06
AUTO_FRAMING_CEIL = 0.8
EPS = 1e-8


def number(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError('Expected finite number')
    return value


def vec(value):
    value = tuple(number(v) for v in value)
    if len(value) != 3:
        raise ValueError('Expected XYZ point')
    return Vector(value)


def ease_apply(kind, t):
    t = max(0.0, min(1.0, t))
    if kind == 'linear':
        return t
    if kind == 'in':
        return t * t
    if kind == 'out':
        return 1 - (1-t)**2
    if kind != 'inout':
        raise ValueError(f'Unknown ease {kind}')
    return (1 - math.cos(math.pi*t)) / 2


def smoothstep(t):
    return t * t * (3 - 2*t)


def mix(a, b, t):
    return a + (b-a)*t


def basis(p, aim):
    forward = aim-p
    if forward.length < EPS:
        raise ValueError('Camera and aim must differ')
    forward = forward.normalized()
    right = forward.cross(Vector((0, 0, 1)))
    if right.length < EPS:
        right = Vector((1, 0, 0))
    right = right.normalized()
    return forward, right, right.cross(forward).normalized()


def auto_framing(p, a, p_d):
    view = vec(a)-vec(p)
    if view.length < EPS or p_d.length < EPS:
        return 0.0
    return max(0., min(1., view.normalized().dot(p_d.normalized()))) * AUTO_FRAMING_CEIL


def arc_position(move, p, aim, t):
    pivot = vec(move.get('pivot', aim))
    x, y, z = p-pivot
    if math.hypot(x, y) < EPS:
        raise ValueError('Arc needs a nonzero horizontal orbit radius')
    angle = math.radians(number(move.get('angle', 0))) * t
    c, s = math.cos(angle), math.sin(angle)
    return pivot + Vector((x*c-y*s, x*s+y*c, z))


def move_vectors(move, p, aim):
    p, aim = vec(p), vec(aim)
    forward, right, _ = basis(p, aim)
    kind = move.get('type', 'static')
    d = number(move.get('distance', 0))
    if kind in ('dolly', 'dolly_zoom'):
        return forward*d, forward
    if kind == 'truck':
        return right*d, forward
    if kind == 'pedestal':
        return Vector((0, 0, d)), forward
    if kind == 'arc':
        return arc_position(move, p, aim, 1)-p, forward
    return Vector((0, 0, 0)), forward


def path_at(points, frame, field='position'):
    """Piecewise linear path in output-frame coordinates."""
    if not points:
        raise ValueError('Path requires keyframes')
    times = [number(key['frame']) for key in points]
    if any(a >= b for a, b in zip(times, times[1:])):
        raise ValueError('Path keyframes must be in strictly increasing order')
    convert = number if field == 'distance' else vec
    if frame <= times[0]:
        return convert(points[0][field])
    for i in range(1, len(points)):
        if frame <= times[i]:
            t = (frame-times[i-1])/(times[i]-times[i-1])
            return mix(convert(points[i-1][field]), convert(points[i][field]), t)
    return convert(points[-1][field])


def _framing(move, p, a, d):
    if move.get('sync_aim'):
        return 1.
    raw = move.get('framing', 'auto')
    if raw == 'auto':
        return auto_framing(p, a, d)
    return max(0., min(1., number(raw)))


def _depth(subject, p, aim):
    return (subject-p).dot(basis(p, aim)[0])


def _subject_at(sub, frame, subject=None):
    move = sub.get('move') or {}
    if subject is not None:
        return vec(subject)
    track = sub.get('subject_path') or move.get('target_path')
    if track:
        return path_at(track, frame)
    return vec(sub.get('subject', move.get('subject', sub['aim'][0])))


def _sample(sub, frame):
    start, end = number(sub['start']), number(sub['end'])
    if end < start:
        raise ValueError('end must be >= start')
    frame = max(start, min(end, number(frame)))
    u = (frame-start)/(end-start) if end > start else 0.
    p0, p1 = map(vec, sub['loc'])
    a0, a1 = map(vec, sub.get('aim') or ((0,0,0), (0,0,0)))
    lens0 = number(sub.get('lens', 50.))
    if lens0 <= 0:
        raise ValueError('Focal length must be positive')
    move = sub.get('move')
    if not move:
        if 'timing' in sub:
            timing = sub['timing']
            lo, hi = timing['move_start'], timing['move_end']
            u = min(1.,max(0.,(frame-lo)/(hi-lo))) if hi > lo else 0.
        t = ease_apply('inout', u)
        return mix(p0, p1, t), mix(a0, a1, t), lens0, 0.
    kind = move.get('type', 'static')
    if kind not in MOVE_TYPES:
        raise ValueError(f'Unknown movement {kind}')
    t = ease_apply(move.get('ease', 'inout'), u)
    aim = mix(a0, a1, t)
    p, lens, framing = p0, lens0, 0.
    if kind == 'arc':
        p = arc_position(move, p0, a0, t)
        aim = mix(a0, vec(move.get('pivot', a0)), t) if 'pivot' in move else a0
    elif kind == 'follow':
        track = move['target_path']
        delta = path_at(track, frame)-path_at(track, start)
        p, aim, framing = p0+delta, a0+delta, 1.
    elif kind == 'compound':
        moves = move.get('moves', [])
        allowed = {'dolly', 'truck', 'pedestal', 'zoom'}
        kinds = [m.get('type') for m in moves]
        if not kinds or len(kinds) != len(set(kinds)) or not set(kinds) <= allowed:
            raise ValueError('Compound requires distinct dolly/truck/pedestal/zoom channels')
        total = Vector((0, 0, 0))
        delta = Vector((0, 0, 0))
        for m in moves:
            progress = ease_apply(m.get('ease', move.get('ease', 'inout')), u)
            if m['type'] == 'zoom':
                lens += number(m.get('distance', 0))*progress
            else:
                d, _ = move_vectors(m, p0, a0)
                total = total+d
                delta = delta+d*progress
        framing = _framing(move, p0, a0, total)
        p, aim = p0+delta, aim+delta*framing
    elif kind == 'zoom':
        lens += number(move.get('distance', 0))*t
    elif kind in ('dolly', 'truck', 'pedestal', 'dolly_zoom'):
        delta, _ = move_vectors(move, p0, a0)
        framing = _framing(move, p0, a0, delta)
        p, aim = p0+delta*t, aim+delta*t*framing
        if kind == 'dolly_zoom':
            depth0 = _depth(_subject_at(sub, start), p0, a0)
            depth = _depth(_subject_at(sub, frame), p, aim)
            if min(depth, depth0, (_subject_at(sub, frame)-p).dot(basis(p0, a0)[0])) <= EPS:
                raise ValueError('Dolly zoom target must remain in front of camera')
            lens = lens0*depth/depth0
    if lens <= 0:
        raise ValueError('Focal length must remain positive')
    basis(p, aim)
    return p, aim, lens, framing


def camera_at(sub, out_frame):
    """Return position, aim, focal length; supports fractional output frames."""
    return _sample(sub, out_frame)[:3]


def camera_state_at(sub, out_frame):
    """Include optional independent rack-focus channel, in world units."""
    p, aim, lens = camera_at(sub, out_frame)
    out_frame = max(sub['start'], min(sub['end'], out_frame))
    spec = sub.get('focus')
    focus = None
    if spec:
        if 'keyframes' in spec:
            keys = spec['keyframes']
            if not keys:
                raise ValueError('Focus needs nonempty keyframes')
            if all('distance' in key for key in keys):
                focus = path_at(keys, out_frame, 'distance')
            elif all('position' in key for key in keys):
                focus = _depth(path_at(keys, out_frame), p, aim)
            else:
                raise ValueError('Focus keyframes must all use distance or position')
        elif 'distance' in spec:
            focus = number(spec['distance'])
        elif 'target' in spec:
            focus = _depth(vec(spec['target']), p, aim)
        else:
            raise ValueError('Focus needs distance, target or keyframes')
        if focus <= EPS:
            raise ValueError('Focus must be in front of camera')
    return {'position': list(p), 'aim': list(aim), 'lens': lens, 'focus_distance': focus}


def _frames(sub):
    start, end = number(sub['start']), number(sub['end'])
    if end < start:
        raise ValueError('end must be >= start')
    steps = max(1, math.ceil(end-start))
    move = sub.get('move') or {}
    if move.get('type') == 'arc':
        steps = max(steps, math.ceil(abs(number(move.get('angle', 0)))/2))
    elif move.get('type') == 'compound':
        steps = max(steps*4, 4)
    frames = {start+(end-start)*i/steps for i in range(steps+1)}
    tracks = [move.get('target_path'), sub.get('subject_path'),
              (sub.get('focus') or {}).get('keyframes')]
    for track in tracks:
        frames.update(number(k['frame']) for k in track or [] if start <= number(k['frame']) <= end)
    return sorted(frames)


def _path_length(sub, frames, positions):
    move = sub.get('move') or {}
    if move.get('type') == 'arc' and sub['end'] > sub['start']:
        p = vec(sub['loc'][0])
        pivot = vec(move.get('pivot', sub['aim'][0]))
        t0, t1 = [(f-sub['start'])/(sub['end']-sub['start']) for f in (frames[0], frames[-1])]
        ease = move.get('ease', 'inout')
        return math.hypot(p[0]-pivot[0], p[1]-pivot[1])*abs(
            math.radians(number(move.get('angle', 0)))*(ease_apply(ease, t1)-ease_apply(ease, t0)))
    return sum((b-a).length for a, b in zip(positions, positions[1:]))


def resolve_move(sub):
    """Legacy endpoint adapter. Use camera_at to bake the full trajectory."""
    p0, _, lens0 = camera_at(sub, sub['start'])
    p1, _, lens1, framing = _sample(sub, sub['end'])
    move = sub.get('move')
    if not move:
        return p0, p1, 1., None
    kind = move.get('type', 'static')
    frames = _frames(sub)
    path = _path_length(sub, frames, [camera_at(sub, f)[0] for f in frames])
    delta = p1-p0
    return p0, p1, lens1/lens0, {
        'type': kind, 'label': MOVE_LABEL[kind], 'path_m': round(path, 4),
        'dir': list(delta.normalized()), 'ease': move.get('ease', 'inout'),
        'sync_aim': bool(move.get('sync_aim')), 'framing': round(framing, 4),
        'framing_mode': 'auto' if move.get('framing', 'auto') == 'auto' else 'fixed',
        'lens_zoom': round(lens1/lens0, 4),
    }


def aim_endpoints(sub, p_a, p_b, info):
    return camera_at(sub, sub['start'])[1], camera_at(sub, sub['end'])[1]


def _segment_box(a, b, low, high):
    enter, leave = 0., 1.
    for i in range(3):
        delta = b[i]-a[i]
        if abs(delta) < EPS:
            if not low[i] <= a[i] <= high[i]:
                return None
            continue
        t0, t1 = sorted(((low[i]-a[i])/delta, (high[i]-a[i])/delta))
        enter, leave = max(enter, t0), min(leave, t1)
        if enter > leave:
            return None
    return enter


def check_collisions(sub, obstacles=None, radius=0.1, all_segments=False):
    """Swept camera-centre vs padded world AABBs (conservative approximation)."""
    if obstacles is None:
        obstacles = sub.get('obstacles')
    if obstacles is None:
        return {'status': 'not_checked', 'hits': []}
    radius = number(radius)
    if radius < 0:
        raise ValueError('Camera radius cannot be negative')
    frames = _frames(sub)
    positions = [camera_at(sub, f)[0] for f in frames]
    segments = list(zip(frames, frames[1:], positions, positions[1:]))
    if not segments:
        segments = [(frames[0], frames[0], positions[0], positions[0])]
    hits = []
    # Expand by the maximum sagitta of each sampled arc segment.
    # Independent compound eases can bend the path. Each component is monotone,
    # so its per-interval summed displacement bounds deviation from the chord.
    move = sub.get('move') or {}
    for obstacle in obstacles:
        low, high = vec(obstacle['min']), vec(obstacle['max'])
        if any(a > b for a, b in zip(low, high)):
            raise ValueError('Invalid obstacle bounds')
        for f0, f1, a, b in segments:
            pad = radius
            if move.get('type') == 'arc' and sub['end'] > sub['start']:
                pivot = vec(move.get('pivot', sub['aim'][0]))
                r = math.hypot(a[0]-pivot[0], a[1]-pivot[1])
                progress = [ease_apply(move.get('ease', 'inout'), (f-sub['start'])/(sub['end']-sub['start'])) for f in (f0, f1)]
                angle = abs(math.radians(number(move.get('angle', 0)))*(progress[1]-progress[0]))
                pad += r*(1-math.cos(angle/2))
            if move.get('type') == 'compound' and sub['end'] > sub['start']:
                u0, u1 = [(f-sub['start'])/(sub['end']-sub['start']) for f in (f0, f1)]
                for channel in move['moves']:
                    if channel['type'] != 'zoom':
                        ease = channel.get('ease', move.get('ease', 'inout'))
                        pad += abs(number(channel.get('distance', 0))*(ease_apply(ease, u1)-ease_apply(ease, u0)))
            padding = Vector((pad, pad, pad))
            hit = _segment_box(a, b, low-padding, high+padding)
            if hit is not None:
                hits.append({'obstacle': obstacle.get('id'), 'frame_interval': [f0, f1]})
                if not all_segments:
                    break
    return {'status': 'collision' if hits else 'clear', 'hits': hits,
            'method': 'swept_padded_aabb', 'radius_m': radius}


def verify_motion(sub, frames=None, static_eps=STATIC_EPS, subject=None):
    """Measure projected scale from lens / axial depth and screen displacement."""
    frames = _frames(sub) if frames is None else sorted(set(frames))
    if not frames:
        raise ValueError('Verification requires frames')
    samples = [camera_at(sub, f) for f in frames]
    points = [_subject_at(sub, f, subject) for f in frames]
    distances, depths, projected, xy = [], [], [], []
    for (p, aim, lens), point in zip(samples, points):
        v = point-p
        forward, right, up = basis(p, aim)
        depth = v.dot(forward)
        distances.append(v.length)
        depths.append(depth)
        projected.append(lens/depth if depth > EPS else None)
        xy.append([lens*v.dot(right)/depth, lens*v.dot(up)/depth] if depth > EPS else None)
    valid = all(s is not None for s in projected)
    scale = projected[-1]/projected[0] if valid else None
    path = _path_length(sub, frames, [s[0] for s in samples])
    shift = max((math.hypot(v[0]-xy[0][0], v[1]-xy[0][1]) for v in xy), default=0.) if valid else None
    lens_changes = [s[2] for s in samples]
    _, _, _, framing = _sample(sub, frames[-1])
    move = sub.get('move') or {}
    sensors = sub.get('sensor_size', (36., 20.25))
    width, height = map(number, sensors)
    if min(width, height) <= 0:
        raise ValueError('Sensor dimensions must be positive')
    in_frame = valid and all(abs(x) <= width/2 and abs(y) <= height/2 for x, y in xy)
    focus = [camera_state_at(sub, f)['focus_distance'] for f in frames] if sub.get('focus') else []
    return {
        'type': move.get('type', 'static') if move else 'legacy',
        'path_m': round(path, 4), 'aim_shift_m': round((samples[-1][1]-samples[0][1]).length, 4),
        'framing': round(framing, 4), 'subject_used': list(points[0]),
        'dists': [round(d, 4) for d in distances], 'scale': round(scale, 3) if valid else None,
        'lens_scale': round(samples[-1][2]/samples[0][2], 4),
        'distance_scale': round(distances[0]/distances[-1], 4) if distances[-1] > EPS else None,
        'frame_lock': bool(valid and shift <= 0.01 and max(abs(s/projected[0]-1) for s in projected) <= 0.01),
        'screen_shift_mm': round(shift, 4) if valid else None, 'subject_in_frame': in_frame,
        'approach_monotonic': all(a >= b-1e-6 for a, b in zip(distances, distances[1:])),
        'effective': (path >= static_eps or max(lens_changes)-min(lens_changes) > 1e-6
                      or any((s[1]-samples[0][1]).length > EPS for s in samples)
                      or bool(focus and max(focus)-min(focus) > EPS)),
        'focus_distance': focus, 'collisions': check_collisions(sub, radius=sub.get('camera_radius', 0.1)),
    }


def bake_camera(camera, sub):
    """Write per-output-frame Blender camera keys using the full resolved path.

    Accepts an existing bpy camera object. Project sensor settings and aperture
    remain under caller control. Reject a colliding declared path before baking.
    """
    report = verify_motion(sub)
    if report['collisions']['status'] == 'collision':
        raise ValueError(f"Camera path intersects declared obstacles: {report['collisions']['hits']}")
    start, end = sub['start'], sub['end']
    if int(start) != start or int(end) != end:
        raise ValueError('Blender baking requires integer start/end frames')
    camera.rotation_mode = 'QUATERNION'
    previous = None
    for frame in range(int(start), int(end)+1):
        state = camera_state_at(sub, frame)
        p, a = vec(state['position']), vec(state['aim'])
        rotation = (a-p).to_track_quat('-Z', 'Y')
        if previous is not None:
            rotation.make_compatible(previous)
        previous = rotation.copy()
        camera.location = p
        camera.rotation_quaternion = rotation
        camera.data.lens = state['lens']
        if state['focus_distance'] is not None:
            camera.data.dof.use_dof = True
            camera.data.dof.focus_distance = state['focus_distance']
            camera.data.keyframe_insert(data_path='dof.focus_distance', frame=frame)
        camera.keyframe_insert(data_path='location', frame=frame)
        camera.keyframe_insert(data_path='rotation_quaternion', frame=frame)
        camera.data.keyframe_insert(data_path='lens', frame=frame)
    return report


if __name__ == '__main__':
    shot = {'start': 1, 'end': 25, 'lens': 50, 'loc': [(0,-5,1), (0,-5,1)],
            'aim': [(0,0,1), (0,0,1)], 'move': {'type':'zoom','distance':50}}
    print(verify_motion(shot))

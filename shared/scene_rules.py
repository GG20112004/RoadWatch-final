"""Numeric scene rules. Neither overlap nor proximity establishes a collision."""
import math

PERSON = 'person'
VEHICLES = {'bicycle', 'car', 'motorcycle', 'bus', 'truck'}


def validate_zone(zone):
    if zone is None:
        return None
    if not isinstance(zone, dict):
        raise ValueError('A zone must have a rectangle and allowed object classes.')
    rectangle = zone.get('rectangle', [])
    if len(rectangle) != 4 or any(type(v) not in (float, int) or not math.isfinite(v) or not 0 <= v <= 1 for v in rectangle):
        raise ValueError('Zone coordinates must be finite values between 0 and 1.')
    left, top, right, bottom = rectangle
    if right-left < .03 or bottom-top < .03:
        raise ValueError('The zone needs a width and height of at least 0.03.')
    classes = zone.get('classes', [])
    if not classes or any(c not in VEHICLES | {PERSON} for c in classes):
        raise ValueError('Choose people and/or road vehicle classes for the zone.')
    return {'rectangle': list(rectangle), 'classes': sorted(set(classes))}


def box_iou(a, b):
    intersection = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1])-intersection
    return intersection/union if union > 0 else 0.


def scene_context(objects):
    pairs = [{'tracks': [a['track_id'], b['track_id']], 'iou': box_iou(a['box'], b['box'])}
             for i, a in enumerate(objects) for b in objects[i+1:] if box_iou(a['box'], b['box']) > .05]
    return {'people': sum(o['class_name'] == PERSON for o in objects),
            'vehicles': sum(o['class_name'] in VEHICLES for o in objects),
            'overlap_pairs': pairs, 'collision_established': False,
            'explanation': '2D overlap is displayed as context only; it is never a collision trigger.'}


class SceneRules:
    """One instance per camera; bounded track state, two usable observations."""
    def __init__(self, zone=None, fall_enabled=False):
        self.zone = validate_zone(zone)
        self.fall_enabled = fall_enabled
        self.tracks = {}
        self.last_time = None

    def update(self, timestamp, objects, source_size):
        if not math.isfinite(timestamp) or timestamp < 0 or self.last_time is not None and timestamp <= self.last_time:
            raise ValueError('Scene timestamps must increase.')
        if self.last_time is not None and timestamp-self.last_time > .7:
            self.tracks.clear()
        self.last_time = timestamp
        self.tracks = {key: state for key, state in self.tracks.items() if timestamp-state['seen'] <= 10}
        visible = {obj['track_id'] for obj in objects}
        for key, state in self.tracks.items():
            if key not in visible:
                state.update(inside=0, outside=0, fall_run=0, upright=None)
        if len(self.tracks) > 256:
            self.tracks.clear()
        events = []
        width, height = source_size
        if width <= 0 or height <= 0:
            raise ValueError('Source dimensions must be positive.')
        for obj in objects:
            key = obj['track_id']
            state = self.tracks.setdefault(key, {'seen': timestamp, 'inside': 0, 'outside': 0,
                'intrusion_sent': False, 'fall_run': 0, 'fall_sent': False, 'upright': None})
            continuous = timestamp-state['seen'] <= .7
            state['seen'] = timestamp
            if not continuous:
                state.update(inside=0, outside=0, fall_run=0, upright=None)
            x1, y1, x2, y2 = obj['box']
            if self.zone and obj['class_name'] in self.zone['classes']:
                left, top, right, bottom = self.zone['rectangle']
                inside = left <= (x1+x2)/2 <= right and top <= y2 <= bottom
                if inside:
                    if not state['inside']:
                        state['entry_started'] = timestamp
                    state['inside'] += 1
                    state['outside'] = 0
                    if state['inside'] >= 2 and not state['intrusion_sent']:
                        state['intrusion_sent'] = True
                        events.append({'kind': 'intrusion', 'track_id': key, 'start': state['entry_started'],
                            'end': timestamp, 'object': obj, 'reason': 'Tracked bottom-center point inside configured zone for two consecutive observations.'})
                else:
                    state['outside'] += 1
                    state['inside'] = 0
                    if state['outside'] >= 2:
                        state['intrusion_sent'] = False
            if not self.fall_enabled or obj['class_name'] != PERSON:
                continue
            pose = obj.get('keypoints')
            if not pose or len(pose) != 17 or sum(p[2] >= .3 for p in pose[5:]) < 8 or any(pose[i][2] < .3 for i in (5,6,11,12)):
                state.update(fall_run=0, upright=None)
                continue
            shoulder = [(pose[5][j]+pose[6][j])/2 for j in (0,1)]
            hip = [(pose[11][j]+pose[12][j])/2 for j in (0,1)]
            dx, dy = abs(hip[0]-shoulder[0])*width, abs(hip[1]-shoulder[1])*height
            angle = math.degrees(math.atan2(dx, dy))
            if angle < 35 and y2-y1 >= .15:
                state.update(upright=(timestamp, hip[1], y2-y1), fall_run=0, fall_sent=False)
            upright = state['upright']
            horizontal = angle > 60
            recent_drop = upright and timestamp-upright[0] <= 1.5 and (hip[1]-upright[1])/upright[2] >= .35
            if horizontal and recent_drop:
                if not state['fall_run']:
                    state['fall_started'] = timestamp
                state['fall_run'] += 1
                if state['fall_run'] >= 2 and not state['fall_sent']:
                    state['fall_sent'] = True
                    events.append({'kind':'fall', 'track_id':key, 'start':state['fall_started'], 'end':timestamp,
                        'object':obj, 'reason':'Experimental pose rule: recent hip drop and horizontal torso in two usable observations.'})
            else:
                state['fall_run'] = 0
        return events

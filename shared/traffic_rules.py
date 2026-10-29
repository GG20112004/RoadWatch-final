"""Fixed-camera, coordinate-only prototype rules. Indices are not probabilities."""
from collections import deque
import math

from shared.scene_rules import VEHICLES, validate_zone

POLICY = 'traffic-rules-v2'
DIRECTIONS = {'Up': (0, -1), 'Down': (0, 1), 'Left': (-1, 0), 'Right': (1, 0)}
TYPES = {'stalled': 'Possible stalled vehicle', 'wrong_way': 'Possible wrong-way vehicle',
         'crowd': 'Elevated crowd risk'}
DEFAULT = {'stalled_enabled': False, 'wrong_way_enabled': False, 'crowd_enabled': False,
           'fixed_camera': False, 'lane': [.1, .1, .9, .95], 'crowd_zone': [.1, .1, .9, .95],
           'direction': 'Down', 'stalled_seconds': 10., 'stationary_tolerance': .012,
           'wrong_way_distance': .06, 'crowd_count': 8, 'crowd_alert_index': 70.}


def validate_traffic_config(config=None):
    value = {**DEFAULT, **(config or {})}
    for name in ('stalled_enabled', 'wrong_way_enabled', 'crowd_enabled', 'fixed_camera'):
        if type(value[name]) is not bool:
            raise ValueError('Monitoring options must be enabled or disabled explicitly.')
    if any(value[name] for name in ('stalled_enabled', 'wrong_way_enabled', 'crowd_enabled')) and not value['fixed_camera']:
        raise ValueError('Confirm a fixed camera before enabling movement or crowd rules.')
    for name in ('lane', 'crowd_zone'):
        value[name] = validate_zone({'rectangle': value[name], 'classes': ['person']})['rectangle']
    if value['direction'] not in DIRECTIONS:
        raise ValueError('Choose an expected traffic direction.')
    for name, low, high in (('stalled_seconds', 5, 120), ('stationary_tolerance', .002, .05),
                            ('wrong_way_distance', .02, .3), ('crowd_count', 3, 80),
                            ('crowd_alert_index', 60, 95)):
        number = value[name]
        if type(number) not in (int, float) or not math.isfinite(number) or not low <= number <= high:
            raise ValueError(f'{name.replace("_", " ")} must be between {low} and {high}.')
    if type(value['crowd_count']) is not int:
        raise ValueError('Crowd reference count must be an integer.')
    return {key: value[key] for key in DEFAULT}


def in_area(point, rectangle):
    x, y = point
    left, top, right, bottom = rectangle
    return left <= x <= right and top <= y <= bottom


def foot(obj):
    x1, _, x2, y2 = obj['box']
    return ((x1+x2)/2, y2)


class TrafficRules:
    """Independent state per camera. Missing samples reset continuity; gaps > .7s reset all."""
    def __init__(self, config=None):
        self.config = validate_traffic_config(config)
        self.tracks = {}
        self.last_time = None
        self.counts = deque(maxlen=32)
        self.crowd_start = None
        self.crowd_samples = 0
        self.crowd_sent = False
        self.crowd_clear = None
        self.crowd_epoch = 0

    def update(self, timestamp, objects, source_size):
        if not math.isfinite(timestamp) or timestamp < 0 or self.last_time is not None and timestamp <= self.last_time:
            raise ValueError('Traffic timestamps must increase.')
        width, height = source_size
        if width <= 0 or height <= 0:
            raise ValueError('Source dimensions must be positive.')
        # Pixel displacement divided by image diagonal handles non-square images.
        diagonal = math.hypot(width, height)
        point = lambda obj: (foot(obj)[0]*width/diagonal, foot(obj)[1]*height/diagonal)
        if self.last_time is not None and timestamp-self.last_time > .7:
            self.tracks.clear()
            self.counts.clear()
            self.crowd_start = self.crowd_clear = None
            self.crowd_samples = 0
        self.last_time = timestamp
        current = {obj['track_id']: obj for obj in objects[:100] if obj.get('track_id')}
        self.tracks = {key: state for key, state in self.tracks.items() if key in current}
        candidates, stopped, reverse = [], [], []
        reverse_warming = False
        people, velocities = [], []
        cfg = self.config
        for key, obj in current.items():
            p = point(obj)
            state = self.tracks.setdefault(key, {'first': timestamp, 'anchor': p, 'samples': 0,
                'path': deque(maxlen=8), 'stalled_sent': False, 'reverse_sent': False,
                'reverse_anchor':p, 'reverse_first':timestamp, 'reverse_samples':1,
                'reverse_confirmation':None})
            state['samples'] += 1
            state['path'].append((timestamp, p))
            if obj['class_name'] == 'person' and in_area(foot(obj), cfg['crowd_zone']):
                people.append(obj)
                first, anchor = state['path'][0]
                if timestamp-first >= 1. and len(state['path']) >= 4:
                    velocities.append(((p[0]-anchor[0])/(timestamp-first), (p[1]-anchor[1])/(timestamp-first)))
            if obj['class_name'] not in VEHICLES or not in_area(foot(obj), cfg['lane']):
                state.update(first=timestamp, anchor=p, samples=0, stalled_sent=False, reverse_sent=False)
                state.update(reverse_anchor=p, reverse_first=timestamp, reverse_samples=1,
                             reverse_confirmation=None)
                if obj['class_name'] in VEHICLES:
                    state['path'].clear()
                continue
            distance = math.dist(p, state['anchor'])
            if cfg['stalled_enabled']:
                if distance > cfg['stationary_tolerance']:
                    state.update(first=timestamp, anchor=p, samples=1, stalled_sent=False)
                progress = min(100., 100*(timestamp-state['first'])/cfg['stalled_seconds'])
                stopped.append(progress)
                if progress >= 100 and state['samples'] >= 3 and not state['stalled_sent']:
                    candidates.append(self._candidate('stalled', key, state['first'], timestamp, [obj], state['samples'], progress,
                        f"Track stayed within {cfg['stationary_tolerance']:.3f} image diagonals for {timestamp-state['first']:.1f}s in the configured moving lane. A queue or parked vehicle can satisfy this rule."))
                    state['stalled_sent'] = True
            if cfg['wrong_way_enabled']:
                # Keep the most recent expected-direction extremum throughout
                # a continuous in-lane track. An eight-observation sliding
                # anchor silently imposed a minimum speed and missed slow cars.
                first, anchor = state['reverse_first'], state['reverse_anchor']
                delta = (p[0]-anchor[0], p[1]-anchor[1])
                expected = DIRECTIONS[cfg['direction']]
                projection = delta[0]*expected[0]+delta[1]*expected[1]
                if projection >= 0:
                    state.update(reverse_anchor=p, reverse_first=timestamp, reverse_samples=1)
                    first, projection = timestamp, 0.
                else:
                    state['reverse_samples'] += 1
                reverse_distance = max(0., -projection)
                progress = min(100., 100*reverse_distance/cfg['wrong_way_distance'])
                ready = timestamp-first >= 1 and state['reverse_samples'] >= 4
                normal_ready = (reverse_distance == 0 and len(state['path']) >= 4
                                and timestamp-state['path'][0][0] >= 1)
                if ready or normal_ready:
                    reverse.append(progress)
                else:
                    reverse_warming = True
                if progress >= 100 and ready and not state['reverse_sent']:
                    candidates.append(self._candidate('wrong_way', key, first, timestamp, [obj], state['reverse_samples'], progress,
                        f"Track moved {reverse_distance:.3f} image diagonals opposite expected {cfg['direction']} over {timestamp-first:.1f}s. Turning, reversing and track switches need review."))
                    state['reverse_sent'] = True
                    state['reverse_confirmation'] = p
                confirmed = state['reverse_confirmation']
                if confirmed is not None and sum((p[i]-confirmed[i])*expected[i] for i in (0,1)) >= cfg['wrong_way_distance']:
                    state['reverse_sent'] = False
                    state['reverse_confirmation'] = None
        report = {
            'stalled': {'index': max(stopped, default=0.) if cfg['stalled_enabled'] else None,
                        'reason': 'Stationary timer progress in the configured lane; not breakdown probability.'},
            'wrong_way': {'index': (max(reverse) if reverse else None if reverse_warming else 0.) if cfg['wrong_way_enabled'] else None,
                          'reason': f"Opposite movement from the last expected-direction maximum; expected image direction {cfg['direction']}. Needs four continuous in-lane observations spanning at least 1s; missing observations reset progress. Maximum over usable tracks."},
            'crowd': self._crowd(timestamp, people, velocities, candidates, len(current) >= 100),
            'policy': POLICY, 'score_meaning': 'Prototype indices from 0 to 100; not calibrated probabilities or measured accuracy.'}
        return candidates, report

    def _crowd(self, timestamp, people, velocities, candidates, truncated):
        cfg = self.config
        if not cfg['crowd_enabled']:
            return {'index': None, 'status': 'Disabled', 'reason': 'Enable crowd monitoring for a configured area.'}
        count = len(people)
        self.counts.append((timestamp, count))
        while self.counts and timestamp-self.counts[0][0] > 5:
            self.counts.popleft()
        coverage = len(velocities)/count if count else 1.
        ready = timestamp-self.counts[0][0] >= 1. and (count == 0 or coverage >= .6)
        if truncated or not ready:
            self.crowd_start = None
            self.crowd_samples = 0
            self.crowd_clear = None
            return {'index': None, 'status': 'Insufficient data', 'count': count, 'motion_coverage': coverage,
                    'reason': 'Detection capacity reached.' if truncated else 'Need continuous tracks for at least 60% of the people; warming up or identities changed.'}
        moving = [v for v in velocities if math.hypot(*v) >= .002]
        disorder = self._direction_disagreement(moving)
        crowding = min(1., count/cfg['crowd_count'])
        baseline = self.counts[0][1]
        growth = min(1., max(0, count-baseline)/cfg['crowd_count'])
        index = round(max(0., min(100., 45*crowding+40*disorder+15*growth)), 1)
        high = count >= cfg['crowd_count'] and index >= cfg['crowd_alert_index']
        reason = (f"{count} tracked people; count load {crowding:.0%}, motion disagreement {disorder:.0%}, "
                  f"5s count growth {growth:.0%}, motion coverage {coverage:.0%}. "
                  'Index = 45 × count load + 40 × motion disagreement + 15 × growth. Not people/m² or stampede probability.')
        if high:
            self.crowd_clear = None
            if self.crowd_start is None:
                self.crowd_start, self.crowd_samples = timestamp, 0
            self.crowd_samples += 1
            if timestamp-self.crowd_start >= 2 and self.crowd_samples >= 3 and not self.crowd_sent:
                self.crowd_epoch += 1
                candidates.append(self._candidate('crowd', f'crowd-{self.crowd_epoch}', self.crowd_start,
                    timestamp, people, self.crowd_samples, index, reason+' Sustained above the alert index for 2s.'))
                self.crowd_sent = True
        else:
            self.crowd_start = None
            self.crowd_samples = 0
            if index < cfg['crowd_alert_index']-15 or count < cfg['crowd_count']:
                if self.crowd_clear is None:
                    self.crowd_clear = timestamp
                if timestamp-self.crowd_clear >= 3:
                    self.crowd_sent = False
            else:
                self.crowd_clear = None
        return {'index': index, 'status': 'Elevated — needs review' if high else 'Below prototype alert index',
                'count': count, 'motion_coverage': coverage, 'reason': reason}

    @staticmethod
    def _direction_disagreement(moving):
        total = sum(math.hypot(*v) for v in moving)
        return 1-math.hypot(sum(v[0] for v in moving), sum(v[1] for v in moving))/total if len(moving) >= 3 and total else 0.

    @staticmethod
    def _candidate(kind, key, start, end, objects, samples, index, reason):
        return {'kind': kind, 'track_id': key, 'start': start, 'end': end, 'object': objects[0],
                'objects': objects, 'sample_count': samples, 'risk_index': index, 'reason': reason, 'policy': POLICY}

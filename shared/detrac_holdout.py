"""Frozen held-out sample policy and local matched-track continuity diagnostic."""
from copy import deepcopy

TEST_SEQUENCES = {
    'MVI_39031': 'sunny', 'MVI_39051': 'sunny',
    'MVI_39501': 'cloudy', 'MVI_39511': 'cloudy',
    'MVI_40742': 'night', 'MVI_40743': 'night',
    'MVI_40863': 'rainy', 'MVI_40864': 'rainy',
}
PARAMETERS = {'detection_frames_per_sequence': 40, 'tracking_frames_per_sequence': 40,
              'tracking_source_frame_stride': 8, 'nominal_source_fps': 25.,
              'prediction_floor': .1, 'nms_iou': .7, 'input_size': 640,
              'max_detections': 100, 'matching_iou': .5,
              'tracker_high_threshold': .25, 'tracker_low_threshold': .1,
              'tracker_new_threshold': .25, 'tracker_buffer': 6,
              'tracker_match_threshold': .8, 'tracker_fuse_score': True,
              'tracker_reset_gap_seconds': .7}


def select_frame_roles(available, parameters=None):
    import numpy as np
    p = parameters or PARAMETERS
    frames = sorted(set(available))
    count, stride = p['tracking_frames_per_sequence'], p['tracking_source_frame_stride']
    span = (count - 1) * stride + 1
    if len(frames) < max(span, p['detection_frames_per_sequence']):
        raise ValueError('Recording cannot supply the fixed detection/tracking sample.')
    start = (len(frames) - span) // 2
    tracking = {frames[start + index * stride] for index in range(count)}
    indices = np.linspace(0, len(frames) - 1, p['detection_frames_per_sequence'], dtype=int)
    detection = {frames[index] for index in indices}
    return {number: {'detection': number in detection, 'tracking': number in tracking}
            for number in sorted(detection | tracking)}


def validate_holdout_manifest(manifest, development, parameters=None):
    p = parameters or PARAMETERS
    if manifest.get('original_split') != 'UA-DETRAC-test' or manifest.get('sequences') != TEST_SEQUENCES:
        raise ValueError('Expected the fixed original-test recording sample.')
    if set(manifest['sequences']) & set(development['sequences']):
        raise ValueError('Held-out recording overlaps development recordings.')
    fingerprints = {row['sha256'] for row in development['frames']}
    identities = set()
    counts = {seq: {'detection': 0, 'tracking': 0} for seq in TEST_SEQUENCES}
    for row in manifest['frames']:
        identity = row['sequence'], row['frame']
        if identity in identities or row['sequence'] not in counts:
            raise ValueError('Duplicate or unexpected held-out source frame.')
        identities.add(identity)
        if row['sha256'] in fingerprints:
            raise ValueError('Identical image bytes occur in development and held-out data.')
        if row.get('original_split') != 'UA-DETRAC-test':
            raise ValueError('Held-out frame has an incorrect original split.')
        for role in counts[row['sequence']]:
            counts[row['sequence']][role] += bool(row[role])
    for seq, values in counts.items():
        if values != {'detection': p['detection_frames_per_sequence'], 'tracking': p['tracking_frames_per_sequence']}:
            raise ValueError(f'Incorrect fixed sample size for {seq}.')
    return counts


class TrackContinuity:
    """Only compares GT-matched IDs on adjacent scored sample frames.

    A missed/absent GT or sampling gap breaks the comparison. This deliberately
    does not claim official ID switches, MOTA, IDF1 or overall tracking accuracy.
    """
    def __init__(self):
        self.previous = {}
        self.last_frame = None
        self.adjacent_pairs = self.same_id_pairs = self.id_changes = 0
        self.visible_missing_returns = 0
        self.missed_since_match = set()
        self.ever_matched = set()

    def update(self, frame, visible_ids, matches, stride=8):
        if self.last_frame is not None and frame <= self.last_frame:
            raise ValueError('Tracking frame numbers must increase.')
        continuous = self.last_frame is not None and frame - self.last_frame == stride
        if not continuous:
            self.previous = {}
            self.missed_since_match.clear()
            self.ever_matched.clear()
        visible = set(visible_ids)
        self.ever_matched &= visible
        self.missed_since_match &= visible
        for gt_id, track_id in matches.items():
            if gt_id not in visible:
                raise ValueError('Track match refers to an excluded/absent ground truth.')
            if gt_id in self.previous:
                self.adjacent_pairs += 1
                if self.previous[gt_id] == track_id:
                    self.same_id_pairs += 1
                else:
                    self.id_changes += 1
            if gt_id in self.missed_since_match:
                self.visible_missing_returns += 1
                self.missed_since_match.remove(gt_id)
        self.missed_since_match |= (visible & self.ever_matched) - set(matches)
        self.ever_matched |= set(matches)
        self.previous = deepcopy(matches)
        self.last_frame = frame

    def summary(self):
        return {'adjacent_matched_pairs': self.adjacent_pairs, 'same_id_pairs': self.same_id_pairs,
                'adjacent_id_changes': self.id_changes,
                'adjacent_pair_stability': self.same_id_pairs / self.adjacent_pairs if self.adjacent_pairs else None,
                'visible_missing_returns': self.visible_missing_returns}

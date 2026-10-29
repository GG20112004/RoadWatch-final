"""Paired identity diagnostics on adjacent GT-matched vehicle observations."""
from shared.detrac_data import iou

COMPARISON_CODE = ('edge/compare_tracker_overlap.py','edge/offline_scene_tracker.py',
                  'edge/scene_tracker.py','shared/tracker_comparison.py',
                  'shared/detrac_data.py','shared/detrac_holdout.py')


def difficult_targets(targets, overlap_iou=.1):
    overlapping = set()
    for index, target in enumerate(targets):
        for other in targets[index+1:]:
            if iou(target['box'],other['box']) >= overlap_iou:
                overlapping.update((target['track_id'],other['track_id']))
    occluded = {t['track_id'] for t in targets if t['annotated_occlusion']}
    return overlapping, occluded


class PairedIdentityCheck:
    """Compare only pairs matched by both branches; missing data stays excluded."""
    def __init__(self, stride=8):
        self.stride = stride
        self.previous_frame = None
        self.previous = None
        self.previous_difficult = set()
        self.rows = []

    def update(self, frame, targets, matches):
        if self.previous_frame is not None and frame <= self.previous_frame:
            raise ValueError('Paired tracking frames must increase.')
        if set(matches) != {'baseline','iou_matching'}:
            raise ValueError('Both tracker branches are required.')
        visible = {t['track_id'] for t in targets}
        if any(set(m)-visible for m in matches.values()):
            raise ValueError('A paired match refers to an absent target.')
        if any(len(set(m.values())) != len(m) for m in matches.values()):
            raise ValueError('A tracker output cannot match multiple ground-truth vehicles.')
        overlap, occluded = difficult_targets(targets)
        difficult = overlap | occluded
        if self.previous is not None and frame-self.previous_frame == self.stride:
            common = (set(matches['baseline']) & set(matches['iou_matching']) &
                      set(self.previous['baseline']) & set(self.previous['iou_matching']))
            for target in sorted(common):
                self.rows.append({'previous_frame':self.previous_frame,'frame':frame,'gt_track_id':target,
                                  'overlap_or_occluded':target in difficult or target in self.previous_difficult,
                                  **{name:values[target] != self.previous[name][target] for name,values in matches.items()}})
        self.previous_frame = frame
        self.previous = {name:dict(values) for name,values in matches.items()}
        self.previous_difficult = difficult

    def summary(self):
        result = {}
        for name, rows in (('all',self.rows),('overlap_or_occluded',[r for r in self.rows if r['overlap_or_occluded']])):
            result[name] = {'common_adjacent_pairs':len(rows),
                            'baseline_id_changes':sum(r['baseline'] for r in rows),
                            'iou_matching_id_changes':sum(r['iou_matching'] for r in rows)}
        return result

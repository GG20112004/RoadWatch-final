"""Check a candidate's object and time against a publisher vehicle track."""
from bisect import bisect_left
import math

from shared.scene_rules import VEHICLES


def box_iou(left, right):
    for box in (left, right):
        if (len(box) != 4 or any(not math.isfinite(v) or not 0 <= v <= 1 for v in box)
                or box[0] >= box[2] or box[1] >= box[3]):
            raise ValueError('Vehicle boxes must be finite normalised rectangles.')
    intersection = (max(0., min(left[2], right[2])-max(left[0], right[0])) *
                    max(0., min(left[3], right[3])-max(left[1], right[1])))
    union = ((left[2]-left[0])*(left[3]-left[1]) +
             (right[2]-right[0])*(right[3]-right[1]) - intersection)
    return intersection/union


def audit_target(samples, events, source_frames, clock_start_ms, object_id, annotation):
    times = [r['timestamp'] for r in source_frames]
    if not times or any(a >= b for a, b in zip(times, times[1:])):
        raise ValueError('Publisher capture records must be nonempty and ordered.')
    start, end = int(annotation['start_timestamp']), int(annotation['end_timestamp'])
    observations = []
    for sample in samples:
        relative = sample['time_seconds']
        if not math.isfinite(relative) or relative < 0:
            raise ValueError('Replay time must be finite and nonnegative.')
        capture_ms = clock_start_ms + round(relative*1000)
        position = bisect_left(times, capture_ms)
        candidates = [i for i in (position-1, position) if 0 <= i < len(times)]
        nearest = min(candidates, key=lambda i: abs(times[i]-capture_ms))
        if abs(times[nearest]-capture_ms) > 25:
            raise ValueError('Publisher capture records do not align with the replay clock.')
        targets = [d for d in source_frames[nearest]['detections'] if d['object_id'] == object_id]
        if len(targets) > 1:
            raise ValueError('Publisher target is duplicated at one timestamp.')
        objects = [o for o in sample['objects'] if o['class_name'] in VEHICLES]
        overlap = {o['track_id']: box_iou(o['box'], targets[0]['boundingbox']) for o in objects} if targets else {}
        best = max(overlap, key=overlap.get) if overlap else None
        observations.append({'time_seconds': relative, 'capture_ms': capture_ms,
                             'target_present_in_source': bool(targets),
                             'target_box': targets[0]['boundingbox'] if targets else None,
                             'target_iou_by_track': overlap,
                             'matched_track_id': best if best and overlap[best] >= .5 else None,
                             'best_iou': overlap.get(best) if best else None})
    checked_events = []
    for event in events:
        window = [o for o in observations if event['start'] <= o['time_seconds'] <= event['confirmed_at']]
        confirmations = [o for o in window if abs(o['time_seconds']-event['confirmed_at']) < 1e-6]
        if len(confirmations) != 1:
            raise ValueError('Every candidate needs its exact confirmation observation.')
        current = confirmations[0]
        key = event['track_id']
        available = [o for o in window if key in o['target_iou_by_track']]
        matched = [o for o in available if o['target_iou_by_track'][key] >= .5]
        fraction = len(matched)/len(available) if available else 0.
        confirmation_iou = current['target_iou_by_track'].get(key)
        inside_annotation = start <= current['capture_ms'] <= end
        supported = (confirmation_iou is not None and confirmation_iou >= .5 and
                     len(matched) >= 3 and fraction >= .6 and inside_annotation)
        checked_events.append({**event, 'target_supported': supported,
                               'target_matches_in_confirmation_window': len(matched),
                               'available_target_comparisons': len(available), 'target_match_fraction': fraction,
                               'confirmation_target_iou': confirmation_iou,
                               'inside_publisher_annotation': inside_annotation})
    matched = [o for o in observations if o['matched_track_id']]
    counts = {}
    for item in matched:
        key = item['matched_track_id']
        counts[key] = counts.get(key, 0)+1
    return {'source_object_id': object_id, 'observations': observations, 'events': checked_events,
            'summary': {'source_target_visible_samples': sum(o['target_present_in_source'] for o in observations),
                        'target_matched_samples': len(matched), 'matched_tracks': counts,
                        'candidate_events': len(events),
                        'target_supported_events': sum(e['target_supported'] for e in checked_events)},
            'criteria': {'box_iou': .5, 'minimum_window_matches': 3,
                         'minimum_match_fraction': .6, 'maximum_clock_alignment_ms': 25},
            'meaning': 'Source-object and confirmation-time association; not mechanical-breakdown certainty or tracking accuracy.'}

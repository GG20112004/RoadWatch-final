"""UA-DETRAC pilot annotations and pooled-vehicle detection measurements.

This is a local diagnostic, not the official UA-DETRAC detection/MOT protocol.
"""
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

VEHICLE_TYPES = {'car', 'bus', 'van', 'others', 'other'}
MAX_XML_BYTES = 32_000_000  # Dense original-test sequences exceed the first pilot's 10 MB.
COCO_VEHICLES = [2, 3, 5, 7]  # car, motorcycle, bus, truck; no people/bicycles


def xml_box(node):
    if node is None:
        raise ValueError('Missing annotation box.')
    left, top, width, height = [float(node.attrib[k]) for k in ('left', 'top', 'width', 'height')]
    if not all(math.isfinite(v) for v in (left, top, width, height)) or min(width, height) <= 0:
        raise ValueError('Invalid annotation box.')
    return [left, top, left + width, top + height]


def read_sequence(path, expected_name=None):
    path = Path(path)
    if path.stat().st_size > MAX_XML_BYTES:
        raise ValueError('Unexpected XML size or entity declarations.')
    content = path.read_bytes()
    if len(content) > MAX_XML_BYTES or b'<!DOCTYPE' in content.upper() or b'<!ENTITY' in content.upper():
        raise ValueError('Unexpected XML size or entity declarations.')
    root = ET.fromstring(content)
    name = root.get('name')
    if root.tag != 'sequence' or not name or expected_name and name != expected_name:
        raise ValueError('Annotation sequence name does not match the requested sequence.')
    ignored = [xml_box(box) for box in root.findall('./ignored_region/box')]
    frames = {}
    for frame in root.findall('frame'):
        number = int(frame.attrib['num'])
        if number <= 0 or number in frames:
            raise ValueError('Invalid or duplicate frame number.')
        targets, identifiers = [], set()
        for target in frame.findall('./target_list/target'):
            identifier = int(target.attrib['id'])
            attribute = target.find('attribute')
            if identifier <= 0 or identifier in identifiers or attribute is None:
                raise ValueError('Invalid target identity or missing vehicle attributes.')
            identifiers.add(identifier)
            kind = attribute.get('vehicle_type', '').lower()
            truncation = float(attribute.get('truncation_ratio', '0'))
            if kind not in VEHICLE_TYPES or not math.isfinite(truncation) or not 0 <= truncation <= 1:
                raise ValueError('Unknown vehicle type or invalid truncation ratio.')
            targets.append({'track_id': identifier, 'vehicle_type': kind,
                            'box': xml_box(target.find('box')), 'truncation': truncation,
                            'annotated_occlusion': bool(target.findall('./occlusion/region_overlap'))})
        frames[number] = targets
    if not frames:
        raise ValueError('No labelled frames found.')
    return {'name': name, 'attributes': dict(root.find('sequence_attribute').attrib)
            if root.find('sequence_attribute') is not None else {},
            'ignored_regions': ignored, 'frames': frames}


def clip_box(box, width, height):
    x1, y1, x2, y2 = box
    return [max(0., min(width, x1)), max(0., min(height, y1)),
            max(0., min(width, x2)), max(0., min(height, y2))]


def frame_labels(sequence, number, width, height):
    targets, ignored = [], [clip_box(b, width, height) for b in sequence['ignored_regions']]
    for original in sequence['frames'][number]:
        box = clip_box(original['box'], width, height)
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        if original['truncation'] > .5:
            ignored.append(box)
        else:
            targets.append({**original, 'box': box})
    return targets, ignored


def training_image(image, targets, ignored):
    """Mask excluded areas, protecting every retained target's clipped box."""
    mask = np.zeros(image.shape[:2], dtype=bool)
    for value, boxes in ((True, ignored), (False, [t['box'] for t in targets])):
        for x1, y1, x2, y2 in boxes:
            mask[math.floor(y1):math.ceil(y2), math.floor(x1):math.ceil(x2)] = value
    output = image.copy()
    output[mask] = 0
    return output


def intersection(a, b):
    return max(0., min(a[2], b[2]) - max(a[0], b[0])) * max(0., min(a[3], b[3]) - max(a[1], b[1]))


def area(box):
    return max(0., box[2] - box[0]) * max(0., box[3] - box[1])


def iou(a, b):
    overlap = intersection(a, b)
    union = area(a) + area(b) - overlap
    return overlap / union if union > 0 else 0.


def ignored_fraction(box, regions):
    """Union of intersecting rectangles, without double-counting overlaps."""
    clipped = [[max(box[0], r[0]), max(box[1], r[1]), min(box[2], r[2]), min(box[3], r[3])]
               for r in regions if intersection(box, r) > 0]
    if not clipped or area(box) <= 0:
        return 0.
    xs = sorted({x for r in clipped for x in (r[0], r[2])})
    union = 0.
    for left, right in zip(xs, xs[1:]):
        intervals = sorted((r[1], r[3]) for r in clipped if r[0] < right and r[2] > left)
        length, start, end = 0., None, None
        for low, high in intervals:
            if start is None:
                start, end = low, high
            elif low <= end:
                end = max(end, high)
            else:
                length += end - start
                start, end = low, high
        if start is not None:
            length += end - start
        union += (right - left) * length
    return union / area(box)


def score_frame(targets, predictions, ignored, iou_threshold=.5):
    matched, pairs, false_positives, excluded = set(), [], 0, 0
    for prediction in sorted(predictions, key=lambda p: p['score'], reverse=True):
        options = [(iou(prediction['box'], target['box']), index)
                   for index, target in enumerate(targets) if index not in matched]
        overlap, index = max(options, default=(0., -1))
        if index >= 0 and overlap >= iou_threshold:
            matched.add(index)
            pairs.append({'target_index': index, 'track_id': targets[index]['track_id'],
                          'prediction': prediction, 'iou': overlap})
        elif ignored_fraction(prediction['box'], ignored) > .5:
            excluded += 1
        else:
            false_positives += 1
    occluded = {i for i, t in enumerate(targets) if t['annotated_occlusion']}
    return {'tp': len(matched), 'fp': false_positives, 'fn': len(targets) - len(matched),
            'ignored_predictions': excluded, 'ground_truth_boxes': len(targets),
            'occluded_boxes': len(occluded), 'matched_occluded_boxes': len(matched & occluded),
            'pairs': pairs}


def summarize(rows):
    keys = ('tp', 'fp', 'fn', 'ignored_predictions', 'ground_truth_boxes', 'occluded_boxes',
            'matched_occluded_boxes')
    result = {key: sum(row[key] for row in rows) for key in keys}
    tp, fp, fn = [result[key] for key in ('tp', 'fp', 'fn')]
    result.update(frames=len(rows), precision=tp / (tp + fp) if tp + fp else None,
                  recall=tp / (tp + fn) if tp + fn else None,
                  f1=2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
                  occluded_recall=result['matched_occluded_boxes'] / result['occluded_boxes']
                  if result['occluded_boxes'] else None)
    return result

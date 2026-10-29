"""Offline pose-crop geometry in the original padded training coordinates."""
import math

import numpy as np


def padded_transform(width, height):
    if type(width) is not int or type(height) is not int or min(width, height) < 1:
        raise ValueError('Positive integer image dimensions are required.')
    ratio = max(width/256, height/256)
    return {'left': int((256-width/ratio)//2), 'top': int((256-height/ratio)//2),
            'resized_width': int(width/ratio), 'resized_height': int(height/ratio)}


def person_crop_rectangle(box, source_size):
    """A square with 20% context per side, clipped to the source; no frame pixels."""
    width, height = source_size
    values = np.asarray(box, dtype=float)
    if values.shape != (4,) or not np.isfinite(values).all() or min(width, height) <= 0:
        raise ValueError('Finite person boxes and valid source dimensions are required.')
    x1, y1, x2, y2 = np.clip(values, 0, 1)*[width, height, width, height]
    if x2-x1 < 12 or y2-y1 < 32:
        return None
    side = 1.4*max(x2-x1, y2-y1)
    cx, cy = (x1+x2)/2, (y1+y2)/2
    return (max(0, math.floor(cx-side/2)), max(0, math.floor(cy-side/2)),
            min(width, math.ceil(cx+side/2)), min(height, math.ceil(cy+side/2)))


def project_crop_result(result, rectangle, source_size):
    """Unpad crop → source pixels → original padded square; confidence unchanged."""
    x0, y0, x1, y1 = rectangle
    width, height = source_size
    if not 0 <= x0 < x1 <= width or not 0 <= y0 < y1 <= height:
        raise ValueError('Crop must be inside the original image.')
    crop = result['transform']
    full = padded_transform(width, height)
    if min(crop['resized_width'], crop['resized_height']) <= 0:
        raise ValueError('Invalid crop padding transform.')

    def project(values, axis):
        size, origin = (x1-x0, x0) if axis == 'x' else (y1-y0, y0)
        crop_pad, full_pad = ('left', 'left') if axis == 'x' else ('top', 'top')
        crop_resized, full_resized = ('resized_width', 'resized_width') if axis == 'x' else ('resized_height', 'resized_height')
        original_size = width if axis == 'x' else height
        pixels = (values*256-crop[crop_pad])/crop[crop_resized]*size+origin
        return (pixels/original_size*full[full_resized]+full[full_pad])/256

    rows = []
    for value in result['people']:
        row = np.array(value, dtype=np.float32, copy=True)
        if row.shape != (56,) or not np.isfinite(row).all():
            raise ValueError('Only finite 56-number MoveNet rows can be projected.')
        points = row[:51].reshape(17, 3)
        points[:, 0] = project(points[:, 0], 'y')
        points[:, 1] = project(points[:, 1], 'x')
        row[[51, 53]] = project(row[[51, 53]], 'y')
        row[[52, 54]] = project(row[[52, 54]], 'x')
        rows.append(row.tolist())
    return {'people': rows, 'transform': full, 'backend': result.get('backend', 'CPU'),
            'inference_ms': result['inference_ms']}


def reject_duplicate_crop_poses(matched):
    """Reject both IDs when crop proposals have almost identical confident body joints."""
    rejected = set()
    keys = list(matched)
    for index, first in enumerate(keys):
        for second in keys[index+1:]:
            a, b = matched[first], matched[second]
            common = (a[5:, 2] >= .3) & (b[5:, 2] >= .3)
            if common.sum() >= 8 and np.linalg.norm(a[5:, :2][common]-b[5:, :2][common], axis=1).mean() <= .02:
                rejected.update((first, second))
    return {key: pose for key, pose in matched.items() if key not in rejected}, sorted(rejected)

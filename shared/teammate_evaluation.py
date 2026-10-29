"""Separate usable human-model decisions from missing pose coverage."""
import math


def human_clip_prediction(samples, candidates, kind):
    if kind not in ('fight','fall'):
        raise ValueError('Human evaluation supports fighting and falls.')
    if any(c['kind']==kind for c in candidates):
        return True
    previous = {}
    for sample in samples:
        time = sample['time_seconds']
        if not math.isfinite(time) or time < 0:
            raise ValueError('Human sample timestamps must be finite and nonnegative.')
        current = {}
        for person in sample['people']:
            if not person.get('scores'):
                continue
            key = person['track_id']
            current[key] = time
            if key in previous and 0 < time-previous[key] <= .7:
                return False
        previous = current
    return None

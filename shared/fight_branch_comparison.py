"""Compare aligned saved detector scores without treating missing poses as normal."""
import math

from shared.evaluation import ClipDecision
from shared.teammate_evaluation import human_clip_prediction


def paired_row(clip, detector, human):
    for row in (detector, human):
        if (row['id'] != clip['id'] or row['source_sha256'] != clip['source_sha256'] or
                row['source_group'] != clip['source_group'] or row['split'] != clip['split'] or
                row['labels']['fight'] is not clip['labels']['fight'] or row['status'] != 'complete'):
            raise ValueError('Fight comparison requires the same complete source, split and reference.')
    if len(detector['samples']) != len(human['samples']) or not detector['samples']:
        raise ValueError('Fight branches must have aligned sampled observations.')
    decision = ClipDecision('fight')
    first_confirmed = None
    for saved, pose_sample in zip(detector['samples'], human['samples']):
        timestamp = saved['video_time_seconds']
        other = pose_sample['time_seconds']
        if not math.isfinite(other) or abs(timestamp-other) > 1e-9:
            raise ValueError('Fight branches do not share the same source timestamps.')
        decision.append(timestamp, saved['fight'])
        if first_confirmed is None and decision.prediction is True:
            first_confirmed = timestamp
    predicted = human_clip_prediction(human['samples'], human['candidates'], 'fight')
    if (detector['predictions']['fight'] is not decision.prediction or
            human['predictions']['fight'] is not predicted):
        raise ValueError('Saved fight decisions do not reproduce their numeric scores/windows.')
    contributors = []
    if decision.prediction is True:
        contributors.append('Existing fight detector')
    if predicted is True:
        contributors.append('Teammate pose model')
    return {'id': clip['id'], 'source_group': clip['source_group'], 'source_sha256': clip['source_sha256'],
            'split': clip['split'], 'fight_reference': clip['labels']['fight'],
            'detector_candidate': decision.prediction, 'teammate_candidate': predicted,
            'detector_maximum_score': decision.maximum_score,
            'detector_first_confirmation_seconds': first_confirmed,
            'teammate_scored_person_windows': human['scored_person_windows'],
            'candidate_contributors': contributors, 'any_branch_candidate': bool(contributors),
            'teammate_unavailable': predicted is None,
            'sampling_fps': human['sampling_fps'], 'sampled_frames': len(human['samples']),
            'timeline': [{'source_seconds': d['video_time_seconds'], 'existing_fight_score': d['fight'],
                          'teammate_fighting_score': max((p['scores']['fighting'] for p in h['people'] if p.get('scores')), default=None)}
                         for d, h in zip(detector['samples'], human['samples'])]}

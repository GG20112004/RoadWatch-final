"""Alignment and fixed-policy summaries for an offline paired accident check."""
import math

from shared.evaluation import ClipDecision


def reference_grid(clip, previous):
    if (previous.get('status')!='complete' or previous['source_sha256']!=clip['source_sha256']
            or previous['labels']!=clip['labels'] or previous['source_group']!=clip['source_group']):
        raise ValueError('Saved baseline source/review differs or is incomplete.')
    fps=previous['source_fps']
    duration=previous['duration_seconds']
    if not math.isfinite(fps) or not 1<=fps<=240 or not math.isfinite(duration) or not 0<duration<=300:
        raise ValueError('Invalid saved video metadata.')
    frames=round(fps*duration)
    if frames<1 or not math.isclose(fps*duration,frames,abs_tol=1e-6):
        raise ValueError('Saved duration does not describe a whole decoded frame count.')
    stride=max(1,round(fps*2.5/8))
    indices=list(range(0,frames,stride))
    samples=previous['samples']
    if len(samples)!=len(indices) or previous['sampled_frames']!=len(samples):
        raise ValueError('Saved baseline sample grid is incomplete.')
    for index,sample in zip(indices,samples):
        if (not math.isfinite(sample['video_time_seconds'])
                or not math.isclose(sample['video_time_seconds'],index/fps,abs_tol=1e-8)):
            raise ValueError('Saved baseline samples have duplicate or misaligned clocks.')
    summary=score_summary([{'video_time_seconds':s['video_time_seconds'],'score':s['accident']} for s in samples])
    if summary['prediction']!=previous['predictions']['accident']:
        raise ValueError('Saved baseline candidate decision does not reproduce.')
    return {'fps':fps,'frames':frames,'stride':stride,'indices':indices}


def score_summary(samples):
    decision=ClipDecision('accident')
    first=None
    for sample in samples:
        decision.append(sample['video_time_seconds'],sample['score'])
        if first is None and decision.found:first=sample['video_time_seconds']
    return {'prediction':decision.prediction,'maximum_score':decision.maximum_score,
            'valid_samples':decision.valid_samples,'first_confirmation_seconds':first,
            'meaning':'Source-relative threshold confirmation time; not verified incident onset or detection latency.'}


def validate_paired_samples(reference, existing, candidate, tolerance=1e-4):
    reference_times=[s['video_time_seconds'] for s in reference]
    if any([s['video_time_seconds'] for s in rows]!=reference_times for rows in (existing,candidate)):
        raise ValueError('Models were not scored on the exact same saved frame clocks.')
    if not reference:
        raise ValueError('Empty paired sample comparison.')
    maximum=0.
    for saved,fresh in zip(reference,existing):
        if saved['accident'] is None or fresh['score'] is None:
            raise ValueError('Existing accident scores cannot be missing in the reproduction check.')
        difference=abs(saved['accident']-fresh['score'])
        if not math.isfinite(difference) or difference>tolerance:
            raise ValueError('Fresh existing-model scores differ from the saved baseline.')
        maximum=max(maximum,difference)
    for rows in (existing,candidate):score_summary(rows)
    return maximum

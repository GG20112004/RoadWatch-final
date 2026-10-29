"""Score warning timing against visually reviewed staged-escape intervals."""
import math


def assess_crowd_events(clip, events):
    label=clip['labels']['crowd']
    bounds=clip.get('crowd_onset_bounds')
    if bounds is not None:
        values=[bounds.get(k) for k in ('earliest','latest','end')]
        if (any(type(v) not in (int,float) or not math.isfinite(v) for v in values)
                or not 0<=values[0]<=values[1]<values[2]):
            raise ValueError('Escape onset bounds must be finite, ordered and inside the clip.')
    classifications=[]
    for event in events:
        time=event['confirmed_at']
        if label is None:
            category='Unknown reference'
        elif label is False:
            category='False warning in normal interval'
        elif bounds is None:
            category='Positive clip; event timing unknown'
        elif time<bounds['earliest']:
            category='Early warning before escape'
        elif time<bounds['latest']:
            category='Warning within uncertain onset'
        elif time<bounds['end']:
            category='Warning during reviewed escape'
        else:
            category='Warning after reviewed interval'
        classifications.append({**event,'reference_timing':category})
    valid=any(e['reference_timing']=='Warning during reviewed escape' for e in classifications)
    uncertain=any(e['reference_timing']=='Warning within uncertain onset' for e in classifications)
    return {'events':classifications,'escape_window_detected':valid if label is True and bounds else None,
            'onset_uncertain_warning':uncertain,
            'escape_warning_not_raised':label is True and bounds is not None and not valid,
            'early_or_normal_false_warnings':sum(e['reference_timing'] in ('Early warning before escape','False warning in normal interval') for e in classifications),
            'meaning':'Operational warning timing, including failures caused by insufficient tracking. Not stampede probability or official benchmark accuracy.'}

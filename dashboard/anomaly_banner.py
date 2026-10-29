"""Big red "ANOMALY DETECTED" banner shown beside a camera or video view while an alarm is active (Claude, 22 Oct 2026).
An alarm is active from the moment it fires until HOLD seconds after its last detection; then the banner clears.
The sound latch (alarm component) is separate and still needs Silence alarm."""
import html
import streamlit as st

HOLD = 5.0
NAMES = {'intrusion': 'Restricted-zone intrusion', 'wrong way': 'Wrong-way vehicle', 'stalled': 'Stopped vehicle',
         'crowd': 'Crowd risk', 'fall': 'Possible fall', 'fight': 'Fight'}


def anomaly_type(category):
    """'Suspected accident' -> 'Accident'; 'wrong way candidate' -> 'Wrong-way vehicle'; demo-rule labels unchanged."""
    text = str(category or 'Candidate').strip()
    if text.startswith('Suspected '):
        return text[len('Suspected '):].capitalize()
    if text.endswith(' candidate'):
        base = text[:-len(' candidate')]
        return NAMES.get(base, base.replace('_', ' ').capitalize())
    return text


def active_anomalies(alerts, now, hold=HOLD):
    """Anomaly types whose latest alert is within `hold` seconds before `now` (same clock as the alerts), newest first."""
    latest = {}
    for alert in alerts or []:
        age = now - alert['clock']
        if 0 <= age <= hold:
            kind = anomaly_type(alert.get('category'))
            latest[kind] = max(latest.get(kind, alert['clock']), alert['clock'])
    return sorted(latest, key=latest.get, reverse=True)


def render_anomaly_banner(alerts, now, hold=HOLD):
    kinds = active_anomalies(alerts, now, hold)
    if not kinds:
        return False
    st.markdown('<div role="alert" style="background:#c1121f;color:#fff;border-radius:10px;padding:14px 18px;'
                'margin:0 0 10px;font-weight:800;font-size:1.55rem;line-height:1.25;letter-spacing:.01em">'
                + '<br>'.join('🚨 ANOMALY DETECTED: ' + html.escape(kind) for kind in kinds)
                + '<div style="font-size:.85rem;font-weight:400;margin-top:4px">Candidate for review · clears '
                f'{hold:.0f} s after the last detection</div></div>', unsafe_allow_html=True)
    return True

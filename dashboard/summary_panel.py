"""Simple summary at the top of the command centre, with every detail one click away (Claude, 20 Oct 2026)."""
import pandas as pd
import streamlit as st

from shared.model_status import LIMITS, TARGET, FLOOR, headline, models, weapon_status, test_reuse_counts

ICON = {'Meets 90% target': '✅', 'Below 90% target': '⚠️', 'Below 80% floor': '❌', 'Not measured': '⏸️'}
OTHER_CHECKS = [('Fall', 'Experimental pose rule'), ('Stopped vehicle', 'Timer rule (needs lane set-up)'),
                ('Wrong-way', 'Trajectory rule (needs lane direction)'), ('Crowd risk', 'Uncalibrated index'),
                ('Restricted zone', 'Configured boundary rule'), ('Mugging', 'No classifier'),
                ('Possible weapon', 'Experimental detector, validation only')]


def _pct(value):
    return '—' if value is None else f'{value * 100:.1f}%'


def live_sources(hub):
    """Plain description of configured cameras. Stream URLs are never shown (they may hold credentials)."""
    rows = []
    for name, worker in (getattr(hub, 'workers', None) or {}).items():
        source = getattr(worker, 'source', None)
        upload = getattr(worker, 'upload', None)
        kind = ('uploaded video' if upload is not None else
                f'webcam {source}' if isinstance(source, int) else 'network stream')
        thread = getattr(worker, 'thread', None)
        rows.append({'name': name, 'kind': kind, 'running': bool(thread and thread.is_alive())})
    return rows


def render_summary(incidents, show_details=True, hub=None):
    pending = sum(event['acknowledgement'] is None for event in incidents)
    rows = models()
    best = headline(rows)
    with st.container(border=True):
        source_col, alert_col, model_col = st.columns([1, 1.1, 1.4], gap='large')
        with source_col:
            st.write('**Live source**')
            cameras = live_sources(hub)
            if not cameras:
                st.info('No camera connected')
                st.caption('Open Live monitor and choose Start camera, or use Demo mode.')
            for cam in cameras:
                state = '🟢 running' if cam['running'] else '⚪ stopped'
                st.write(f"{state} · {cam['name']} ({cam['kind']})")
        with alert_col:
            st.write('**Current alerts**')
            if pending:
                st.error(f'**{pending} alert{"s" if pending != 1 else ""} awaiting review**')
            else:
                st.success('**No alerts awaiting review**')
            for event in [e for e in incidents if e['acknowledgement'] is None][:3]:
                st.write(f"{event.get('incident_type', 'Candidate')} · {event.get('camera_id', 'Source unknown')} · "
                         f"{float(event.get('start_seconds') or 0):.1f} s")
            st.caption('Open Alerts for the evidence, score history and review. No emergency services connected.')
        with model_col:
            st.write('**Model status**')
            st.caption('Live alarms: third-party accident and fight models, not measured on a frozen test.')
            # Plain wrapped text, not st.metric: metric values are truncated in narrow windows.
            for anomaly, row in sorted(best.items()):
                m = row['test']
                st.markdown(f"{ICON[row['status']]} **{anomaly} candidate: F1 {_pct(m['f1'])}** — {row['status']} "
                            f"(precision {_pct(m['precision'])}, recall {_pct(m['recall'])})")
            st.caption('Trained candidates, offline; weakest frozen test shown. Counts and test reuse are under Details.')
            st.markdown('🧪 **Possible weapon: experimental; optional live crowd escalation**')
            with st.expander('Other checks: not measured'):
                st.markdown('⏸️ **Other checks: not measured** — ' + '; '.join(f'{a}: {b}' for a, b in OTHER_CHECKS))
        st.caption(f'Target: precision, recall and F1 all ≥ {TARGET:.0%} (floor {FLOOR:.0%}). '
                   'No detector has reached the target yet. Scores shown are the best trained candidates; '
                   'live alarms still use the third-party accident and fight models, which have no frozen-test score. '
                   'Alarms are candidates for a person to review.')
    if show_details:
        render_summary_details(incidents, rows)


def render_summary_details(incidents, rows=None):
    rows = models() if rows is None else rows
    pending = sum(event['acknowledgement'] is None for event in incidents)
    if pending:
        with st.expander(f'Details: {pending} alert{"s" if pending != 1 else ""} awaiting review'):
            st.dataframe(pd.DataFrame([{'Type': e.get('incident_type'), 'Camera': e.get('camera_id'),
                                        'Video time (s)': f"{e.get('start_seconds', 0):.1f}–{e.get('end_seconds', 0):.1f}",
                                        'Peak model score': e.get('maximum_model_score'), 'Model': e.get('model_version')}
                                       for e in incidents if e['acknowledgement'] is None]), hide_index=True, width='stretch')
            st.caption('Scores are model confidence, not accuracy. Open the Alerts tab to view each alert\'s '
                       'saved evidence (boxes and timing) and record a review.')
    with st.expander('Details: every model with counts'):
        table = []
        for row in rows:
            v = row.get('validation') or {}
            for test in row.get('tests') or [{'label': '—', 'metrics': {}, 'groups': None}]:
                t = test['metrics']
                table.append({'Anomaly': row['anomaly'], 'Model': row['name'], 'Use': row['role'],
                              'Status': f"{ICON[row['status']]} {row['status']}", 'Test': test['label'],
                              'Test P': _pct(t.get('precision')), 'Test R': _pct(t.get('recall')), 'Test F1': _pct(t.get('f1')),
                              'Test TP/FP/TN/FN': f"{t['tp']}/{t['fp']}/{t['tn']}/{t['fn']}" if t else '—',
                              'Test clips (recordings)': f"{t['n']} ({test['groups']})" if t else '—',
                              'Val P': _pct(v.get('precision')), 'Val R': _pct(v.get('recall')),
                              'Val F1': _pct(v.get('f1')),
                              'Val TP/FP/TN/FN': f"{v['tp']}/{v['fp']}/{v['tn']}/{v['fn']}" if v else '—',
                              'Notes': row.get('note', '')})
        st.dataframe(pd.DataFrame(table), hide_index=True, width='stretch')
        st.caption('Test = frozen held-out clips, scored once per candidate (each test has been scored several times across candidates; see Known limits). Val = validation clips used to choose the model. '
                   'P = precision (alarms that were real), R = recall (real events caught).')
    with st.expander('Test reuse: how often each frozen set was scored'):
        counts = test_reuse_counts()
        st.dataframe([{'Frozen test': name, 'Saved scores across candidates': count} for name, count in counts.items()],
                     hide_index=True, width='stretch')
        st.caption('Counts read existing result files only. This dashboard does not run evaluation. Reused tests are not a fresh independent assessment.')
    weapon = weapon_status()
    with st.expander('Experimental: possible weapon'):
        if not weapon:
            st.info('No trained possible-weapon detector found.')
        else:
            v = weapon['validation']
            st.write(f"**Experimental.** Handgun/knife box detector, boxes labelled “possible weapon”. Live monitoring has an optional combined escalation after repeated detections and five seconds of elevated crowd state. "
                     f"Validation on one held-out camera ({weapon['val_images']} images, {weapon['val_empty']} without any weapon): "
                     f"precision {_pct(v['precision'])}, recall {_pct(v['recall'])}, F1 {_pct(v['f1'])} at confidence {weapon['threshold']:.2f} "
                     f"(TP {v['tp']} / FP {v['fp']} / FN {v['fn']} boxes); {v['empty_images_with_any_box']} of the empty images got a box.")
            st.caption(weapon['limits'])
            st.write("**Codex's three example videos** (no ground-truth boxes; checked by eye, not an accuracy measure):")
            for clip in weapon['videos']:
                st.write(f"• {clip['name']}: {clip['summary']}")
            if weapon.get('key_frames') and weapon['key_frames'].is_file():
                st.image(str(weapon['key_frames']), caption='Detector boxes on key frames (red)', width='stretch')
    with st.expander('Known limits'):
        for item in LIMITS:
            st.write('• ' + item)

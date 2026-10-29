"""RoadWatch command centre for saved-result incident review."""
import hashlib
from html import escape
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
import streamlit as st
from shared.review import acknowledge, list_incidents, seconds_since_import
from dashboard import auth
from dashboard.camera_panel import render_cameras
from dashboard.response_panel import request_form, response_queue
from dashboard.ledger_panel import ledger_controls, evidence_ledger
from dashboard.evaluation_panel import render_evaluation
from dashboard.progress_panel import render_project_progress
from shared.demo_readiness import model_file_status
from dashboard.anomaly_video_panel import render_guided_checks
from dashboard.summary_panel import render_summary, render_summary_details
from dashboard.demo_panel import render_demo_mode
from dashboard.live_chart_panel import render_live_chart
from dashboard.alert_panel import render_alert_trace
from edge.live_zone_check import CameraStartGuard,GuidedChecks

st.set_page_config(page_title='RoadWatch | Cameras and alerts', page_icon='🚦', layout='wide')
st.markdown('<style>' + (ROOT / 'dashboard/styles.css').read_text(encoding='utf-8') + '</style>', unsafe_allow_html=True)
# Local demo access gate (25 Oct 2026): nothing below renders until a user has signed in.
from dashboard.login_panel import current_user, record_section_view, render_access_log, render_login_gate, render_sidebar_user
from shared.rbac import can
user = render_login_gate()
user = current_user() or user
render_sidebar_user(user)
database = Path(os.environ.get('ROAD_DEMO_DATABASE', str(ROOT / 'storage/incidents.sqlite3')))
with st.sidebar:
    st.header('🚦 RoadWatch')
    st.caption('YOUR CAMERAS AND ALERTS')
    st.divider()
    st.subheader('Review queue')
    selected = st.radio('Show', ['All candidates', 'Awaiting acknowledgement', 'Acknowledged'])
    if st.button('Refresh records', width='stretch'):
        st.rerun()
    st.divider()
    st.caption('LOCAL CAMERA + REPLAY MODE')
    st.write('Accident model · GPU when available')
    st.write('Fight model · CPU')
    st.caption('Detection accuracy remains under evaluation. Current session and file checks are in Project progress.')
    st.divider()
    st.caption('Reviewer names are self-reported. Acknowledgement records review; emergency services are not connected.')

st.markdown('''<div class="rw-top"><div><div class="rw-eyebrow">Cameras / alerts / evidence</div>
<h1>RoadWatch</h1><p>Choose a live source, see what needs attention, and review the evidence.</p></div>
<div class="rw-badge">Local prototype</div></div>''', unsafe_allow_html=True)
if 'review_message' in st.session_state:
    st.success(st.session_state.pop('review_message'))
try:
    incidents = list_incidents(database)
except Exception as error:
    st.error(f'Could not read the incident database: {error}')
    st.stop()
pending = sum(event['acknowledgement'] is None for event in incidents)
render_summary(incidents, show_details=False, hub=st.session_state.get('camera_hub'))
render_live_chart(st.session_state.get('camera_hub'))
can_view_access_log = can(user.get('role'), 'view_access_log')
main_tabs = st.tabs(['Live monitor', 'Alerts', 'Demo mode', 'Details'] + (['Access log'] if can_view_access_log else []),
                    key='command_section', on_change='rerun')
camera_tab, queue_tab, demo_tab, details_tab = main_tabs[:4]
for section, tab in (('Live monitor', camera_tab), ('Alerts and evidence', queue_tab), ('Demo mode', demo_tab)):
    record_section_view(user, section, bool(getattr(tab, 'open', False)))
if can_view_access_log:
    with main_tabs[4]:
        render_access_log(user)
with details_tab:
    status_tab, model_tab, response_tab, ledger_tab, evaluation_tab, progress_tab, guided_tab = st.tabs(
        ['Model status', 'Saved score charts', 'Emergency simulation', 'Evidence ledger', 'Evaluation',
         'Project progress', 'Guided live check'], key='detail_section', on_change='rerun')
    with status_tab:
        render_summary_details(incidents)
        with st.expander('Details: review queue and model files'):
            a, b, c, d = st.columns(4)
            a.metric('Candidate records', len(incidents))
            b.metric('Awaiting acknowledgement', pending)
            c.metric('Acknowledged', len(incidents)-pending)
            core_files=[row for row in model_file_status(ROOT) if row['core']]
            d.metric('Core model file groups', f"{sum(row['files_present'] for row in core_files)}/{len(core_files)} present")
            st.caption('Candidate groups may describe the same physical event. No confirmed-incident count is available.')
with demo_tab:
    if demo_tab.open:
        render_demo_mode()
guided_checks=GuidedChecks([st.session_state.get('live_zone_check'),st.session_state.get('anomaly_video_check')])
if 'camera_hub' in st.session_state and guided_checks.checks:
    if not isinstance(st.session_state['camera_hub'],CameraStartGuard):
        st.session_state['camera_hub']=CameraStartGuard(st.session_state['camera_hub'],guided_checks)
    else:st.session_state['camera_hub'].check=guided_checks
with camera_tab:
    st.write('**Live source** · Nothing opens until you choose Start camera.')
    if guided_checks.running():
        st.warning('The guided check is processing an input. Stop it in Guided live check before starting ordinary cameras.')
    render_cameras()
with queue_tab:
    filtered = [event for event in incidents if selected == 'All candidates' or
                selected == 'Awaiting acknowledgement' and event['acknowledgement'] is None or
                selected == 'Acknowledged' and event['acknowledgement'] is not None]
    if not incidents:
        st.info('No saved candidates yet. Start a camera, or import the saved demos with .\\scripts\\run_incident_demo.ps1.')
    elif not filtered:
        st.info('No records match this filter.')
    else:
        queue, viewer = st.columns([1, 2.4], gap='large')
        by_id = {event['event_id']: event for event in filtered}
        with queue:
            st.subheader('Candidates')
            chosen = st.selectbox('Selected candidate', list(by_id), key='selected_event',
                format_func=lambda key: f"{by_id[key]['incident_type']} · {by_id[key]['start_seconds']:.2f}s")
            for number, event in enumerate(filtered, 1):
                with st.container(border=True):
                    st.write(f"**{number:02d} · {event['incident_type']}**")
                    st.caption(f"{event['camera_id']} | {event['start_seconds']:.2f}–{event['end_seconds']:.2f}s")
                    st.write('Rule satisfied · unconfirmed' if event.get('rule_reason') else f"Score **{event['maximum_model_score']:.3f}**")
                    st.caption('Acknowledged' if event['acknowledgement'] else 'Needs review')
        event = by_id[chosen]
        ack = event['acknowledgement']
        is_live = event.get('mode') == 'live camera'
        with viewer, st.container(border=True):
            st.subheader(event['incident_type'])
            st.markdown(f'<span class="rw-status {"done" if ack else ""}">{"Acknowledged" if ack else "Candidate · needs review"}</span>', unsafe_allow_html=True)
            st.markdown(f'''<div class="rw-facts">
<div class="rw-fact"><small>{'LIVE CAMERA' if is_live else 'REPLAY SOURCE'}</small><strong>{escape(event['camera_id'])}</strong></div>
<div class="rw-fact"><small>{'SESSION TIME' if is_live else 'VIDEO TIME'}</small><strong>{event['start_seconds']:.2f}–{event['end_seconds']:.2f}s</strong></div>
<div class="rw-fact"><small>{'RULE STATUS' if event.get('rule_reason') else 'MODEL SCORE'}</small><strong>{'Satisfied' if event.get('rule_reason') else format(event['maximum_model_score'],'.3f')}</strong></div>
<div class="rw-fact"><small>FLAGGED SAMPLES</small><strong>{event['sample_count']}</strong></div></div>''', unsafe_allow_html=True)
            st.caption(event.get('score_meaning','Uncalibrated score, not the probability of a confirmed incident.'))
            if event.get('rule_reason'):
                st.write('Rule explanation:',event['rule_reason'])
                st.caption('Track '+event['track_id']+' · candidate only; object identities and physical event are unverified.')
            if 'risk_index' in event:
                st.write(f"Prototype index at confirmation: **{event['risk_index']:.0f}%**")
                st.caption(event['risk_meaning'])
            if event.get('tracked_objects'):
                with st.expander('Objects observed during these candidate samples'):
                    st.dataframe([{'Track':track,'Class':label} for track,label in event['tracked_objects']],hide_index=True,width='stretch')
                    st.caption(event['tracking_context_meaning'])
            st.write('**Alert evidence**')
            evidence = event['evidence']
            path = (ROOT / evidence.get('path', '')).resolve()
            current_hash = None
            if not path.is_relative_to((ROOT / 'storage/evidence').resolve()):
                st.error('Evidence reference is outside the evidence folder.')
            elif not path.is_file():
                st.warning('Evidence file missing.')
            else:
                evidence_bytes = path.read_bytes()
                current_hash = hashlib.sha256(evidence_bytes).hexdigest()
                if path.suffix.lower() in {'.gif', '.png'}:
                    st.image(evidence_bytes, width='stretch', caption=evidence.get('kind', 'Derived evidence'))
                else:
                    st.info('Numeric prediction evidence; no animation available.')
                if current_hash == evidence.get('sha256'):
                    st.success('Evidence matches the local recorded hash')
                else:
                    st.error('Evidence differs from the local recorded hash')
            st.caption(evidence.get('coverage', ''))
            st.caption('Blank-canvas boxes show detected regions; they cannot establish the crash context.')
            with st.expander('Score over time for this alert', expanded=True):
                render_alert_trace(event, ROOT, st.session_state.get('camera_hub'))
            with st.expander('Location, timestamps and evidence integrity'):
                location = event.get('location')
                if location:
                    st.write('Configured camera landmark:', location['label'])
                    if location.get('latitude') is not None:
                        st.write('Configured coordinates:', location['latitude'], location['longitude'])
                    st.caption('User-configured camera location; actual incident coordinates and occurrence time are unverified.')
                else:
                    st.write('Camera location: not configured. Actual occurrence time: unknown.')
                st.write('Saved at (UTC):' if is_live else 'Imported at (UTC):', event['imported_at_utc'])
                if is_live:
                    st.write('First frame processing timestamp (UTC):', event['observed_start_utc'])
                    st.write('Last flagged frame processing timestamp (UTC):', event['observed_end_utc'])
                    st.caption('Processing timestamps are local clock observations, not verified physical incident times.')
                st.write('Event ID:', event['event_id'])
                st.write('Model identifier:', event['model_version'])
                st.write('Recorded evidence SHA-256:')
                st.code(evidence.get('sha256') or 'Unavailable')
                st.write('Current evidence SHA-256:')
                st.code(current_hash or 'Unavailable')
                st.caption('These two fingerprints are local records. Use the blockchain controls below for a current on-chain check.')
            evidence_ledger(database, event, current_hash, current_user() or user)
            st.divider()
            st.write('**Review acknowledgement**')
            if ack:
                st.success(f"Acknowledged by {ack['reviewer']} at {ack['received_at_utc']} (UTC)")
                st.caption(f"Time since {'candidate was saved' if is_live else 'replay import'}: {seconds_since_import(event):.1f}s. This is not emergency response time.")
            elif can((current_user() or user).get('role'), 'acknowledge_alert'):
                with st.form(f"review_{event['event_id']}"):
                    name = st.text_input('Your reviewer name (local demo)', max_chars=80)
                    submitted = st.form_submit_button('Acknowledge review', type='primary')
                if submitted:
                    try:
                        active_user = current_user() or user
                        if not auth.check_permission(active_user.get('role'), active_user.get('username'),
                                                     'acknowledge_alert'):
                            st.error('Your role cannot acknowledge alerts.')
                            st.stop()
                        changed = acknowledge(database, event['event_id'], name)
                        st.session_state['review_message'] = 'Acknowledgement saved.' if changed else 'This candidate was already acknowledged.'
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
            else:
                st.caption('Acknowledgement requires the operator or admin role.')
            st.caption('Real emergency request: not submitted. Acknowledgement does not dispatch a responder.')
            request_form(database, event)

with response_tab:
    response_queue(database)

with ledger_tab:
    ledger_controls(database, current_user() or user)

with evaluation_tab:
    render_evaluation()

with model_tab:
    st.subheader('What the models actually produced')
    st.caption('The charts use separate test videos. These are runtime checks, not an accuracy benchmark.')
    sections = st.columns(2, gap='large')
    for section, detector in zip(sections, ['accident', 'fight']):
        with section, st.container(border=True):
            st.write(f'**{detector.title()} detector**')
            report_path = ROOT / f'storage/evidence/{detector}_smoke.json'
            if not report_path.is_file():
                st.info('No saved model run available.')
                continue
            try:
                report = json.loads(report_path.read_text(encoding='utf-8'))
                summary = report['summary']
                threshold = summary.get('threshold', 0.8)
                rows = report['frames'] if detector == 'accident' else report['windows']
                score_key = 'max_score' if detector == 'accident' else 'fight_score'
                table = pd.DataFrame([{'Video time (s)': row['time_seconds'], 'Model score': row[score_key], 'Alert threshold': threshold} for row in rows]).set_index('Video time (s)')
                st.line_chart(table, color=['#2563eb', '#f59e0b'], height=230)
                st.caption('Blue: model score · amber: configured threshold. Missing scores indicate insufficient temporal data.')
                st.write('Source:', Path(summary['source']).name)
                st.write('Execution:', summary.get('device', 'CPU · ONNX Runtime'))
                count = summary['candidate_frames'] if detector == 'accident' else summary['candidate_windows']
                st.write(f'Above threshold: {count} sampled {"frames" if detector == "accident" else "windows"}')
            except (KeyError, ValueError, TypeError) as error:
                st.warning(f'Saved report could not be displayed: {error}')
with progress_tab:
    render_project_progress()
with guided_tab:
    # Mount on first visit, then keep the alarm iframe alive across tab changes.
    if (details_tab.open and guided_tab.open) or guided_checks.checks:
        render_guided_checks()

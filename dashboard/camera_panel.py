"""Camera controls and adjacent real-time model charts."""
import time
from pathlib import Path
import pandas as pd
import streamlit as st

from edge.live_monitor import CameraHub
from shared.traffic_rules import validate_traffic_config, TYPES, DIRECTIONS
from dashboard.alarm_panel import render_alarm
from dashboard.area_preview import preview_areas, validate_preview_traffic
from dashboard.anomaly_banner import render_anomaly_banner
from dashboard.live_chart_panel import render_worker_chart
from dashboard.uploaded_video import (EXTRAS, VIDEO_TYPES, UploadedVideoWorker, add_uploaded, extra_label,
                                      save_upload, start_uploaded)


def render_cameras():
    if 'camera_hub' not in st.session_state:
        hub = CameraHub()
        hub.add('Laptop camera', 0)
        st.session_state['camera_hub'] = hub
    hub = st.session_state['camera_hub']
    if any(not hasattr(worker,'traffic_rules') or not hasattr(worker.window,'teammate_enabled') for worker in hub.workers.values()):
        st.warning('Camera controls were updated. Stop and restart the dashboard terminal to activate scene monitoring.')
        return
    st.subheader('Camera monitoring')
    st.caption('Each camera has independent scores and history. Sustained high scores save private candidate evidence to the Incident queue. No camera opens until you click Start camera.')
    with st.expander('Add another camera'):
        source_type = st.selectbox('Source type', ['USB / laptop webcam', 'RTSP / HTTP camera stream'])
        with st.form('add_camera'):
            camera_name = st.text_input('Camera name', max_chars=40)
            if source_type == 'USB / laptop webcam':
                source = int(st.number_input('Webcam index', min_value=0, max_value=10, value=1, step=1))
            else:
                source = st.text_input('Camera stream URL', type='password', help='Kept in this session only. Not written to the database.')
            show_camera = st.checkbox('Show camera images locally (no recording)', value=False)
            add = st.form_submit_button('Add camera')
        if add:
            try:
                hub.add(camera_name, source, show_camera)
                st.rerun()
            except ValueError as error:
                st.error(str(error))
    render_upload_camera(hub)
    thread_states = {name: worker.thread.is_alive() for name, worker in hub.workers.items()}
    for name, worker in list(hub.workers.items()):
        with st.container(border=True):
            header, controls = st.columns([1, 2])
            header.write(f'**{name}**')
            header.caption(f"Location: {worker.location['label']}" if worker.location else 'Location: not configured')
            if isinstance(worker, UploadedVideoWorker):
                extras = ', '.join(extra_label(kind) for kind in worker.upload.extras) or 'none'
                header.caption(f'Source: uploaded video {worker.upload.filename} · extra demo detectors: {extras}')
            with controls:
                preview = st.checkbox('Show camera image locally', key=f'camera_preview_{name}', value=worker.show_camera,
                                      help='Raw images are kept in memory for local preview, not saved as footage.')
                worker.show_camera = preview
                weapon_crowd = st.checkbox(
                    'Enable possible-weapon + crowd escalation (experimental)',
                    key=f'weapon_crowd_{name}', value=False, disabled=thread_states[name],
                    help=('Shows possible-weapon boxes immediately. The siren requires two consecutive detections '
                          'and the configured crowd index to remain high for five seconds. Toys can be flagged; '
                          'this does not confirm a real weapon. Requires fixed-camera crowd monitoring.'))
                if weapon_crowd and not worker.traffic_rules.config['crowd_enabled']:
                    st.caption('Before starting, enable crowd monitoring and confirm a fixed camera in the highway/crowd settings below.')
                start, stop, remove = st.columns(3)
                if start.button('Start camera', key=f'start_{name}', type='primary', disabled=thread_states[name]):
                    try:
                        with st.spinner('Loading models and connecting camera…'):
                            start_uploaded(hub, name, weapon_crowd_enabled=weapon_crowd) if isinstance(worker, UploadedVideoWorker) else hub.start(name, weapon_crowd_enabled=weapon_crowd)
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
                    except Exception:
                        st.error('Could not start inference. Confirm the pretrained model files are available.')
                if stop.button('Stop camera', key=f'stop_{name}', disabled=not thread_states[name]):
                    hub.stop(name)
                    st.rerun()
                if remove.button('Remove', key=f'remove_{name}'):
                    try:
                        hub.remove(name)
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
            with st.expander(f'Highway and crowd monitoring — {name}'):
                traffic = validate_traffic_config(worker.scene_config.get('traffic'))
                st.caption('Use a fixed camera. Select a moving lane, excluding parking, junctions and traffic-light queues. Yellow marks the lane and expected direction; blue marks the crowd area.')
                with st.form(f'traffic_{name}'):
                    fixed = st.checkbox('This is a fixed camera (no panning or shaking)', value=traffic['fixed_camera'])
                    stalled = st.checkbox('Enable stalled-vehicle monitoring', value=traffic['stalled_enabled'])
                    wrong = st.checkbox('Enable wrong-way monitoring', value=traffic['wrong_way_enabled'])
                    lane_x = st.slider('Lane left / right',0.,1.,(float(traffic['lane'][0]),float(traffic['lane'][2])),step=.01)
                    lane_y = st.slider('Lane top / bottom',0.,1.,(float(traffic['lane'][1]),float(traffic['lane'][3])),step=.01)
                    direction = st.selectbox('Expected traffic direction in the image', list(DIRECTIONS), index=list(DIRECTIONS).index(traffic['direction']))
                    seconds = st.number_input('Stationary time before candidate (seconds)',min_value=5.,max_value=120.,value=float(traffic['stalled_seconds']),step=1.)
                    tolerance = st.slider('Stationary movement tolerance (image diagonal)',.002,.05,float(traffic['stationary_tolerance']),step=.001)
                    distance = st.slider('Opposite movement required (image diagonal)',.02,.3,float(traffic['wrong_way_distance']),step=.01)
                    crowd = st.checkbox('Enable experimental crowd-risk monitoring', value=traffic['crowd_enabled'])
                    crowd_x = st.slider('Crowd area left / right',0.,1.,(float(traffic['crowd_zone'][0]),float(traffic['crowd_zone'][2])),step=.01)
                    crowd_y = st.slider('Crowd area top / bottom',0.,1.,(float(traffic['crowd_zone'][1]),float(traffic['crowd_zone'][3])),step=.01)
                    count = st.number_input('Crowd reference count for this area',min_value=3,max_value=80,value=traffic['crowd_count'],step=1)
                    threshold = st.slider('Crowd alert index',60.,95.,float(traffic['crowd_alert_index']),step=1.)
                    st.caption('Crowd index combines tracked count, conflicting motion and count growth. It is an unvalidated 0–100 index, not a stampede probability. No people/m² calibration exists; dense crowds can be undercounted.')
                    preview_traffic = st.form_submit_button('Preview highway and crowd areas')
                    save_traffic = st.form_submit_button('Save highway and crowd rules',disabled=thread_states[name])
                if preview_traffic or save_traffic:
                    try:
                        config = {'fixed_camera':fixed, 'stalled_enabled':stalled, 'wrong_way_enabled':wrong, 'crowd_enabled':crowd,
                            'lane':[lane_x[0],lane_y[0],lane_x[1],lane_y[1]], 'crowd_zone':[crowd_x[0],crowd_y[0],crowd_x[1],crowd_y[1]],
                            'direction':direction, 'stalled_seconds':seconds, 'stationary_tolerance':tolerance,
                            'wrong_way_distance':distance, 'crowd_count':count, 'crowd_alert_index':threshold}
                        if preview_traffic:
                            config = validate_preview_traffic(config)
                            st.session_state[f'traffic_draft_{name}'] = config
                        else:
                            config = validate_traffic_config(config)
                            hub.set_scene_config(name,worker.scene_config['zone'],worker.scene_config['fall_enabled'],traffic=config)
                            st.session_state.pop(f'traffic_draft_{name}',None)
                            st.session_state['review_message'] = 'Highway and crowd rules saved. Start the camera to apply them.'
                            st.rerun()
                    except ValueError as error:
                        st.error(str(error))
                draft = st.session_state.get(f'traffic_draft_{name}')
                st.image(preview_areas(draft or traffic, worker.scene_config['zone']),width='stretch')
                st.caption(('Draft preview — not saved or applied to monitoring.' if draft else 'Saved area settings.')+
                           ' Yellow = lane; blue = crowd area. Dashed outlines show areas with monitoring off. The grid shows image fractions, not a road map.')
            with st.expander(f'Camera location — {name}'):
                location = worker.location or {}
                st.caption('Saved locally by camera name. Use a demo road landmark for the prototype. Stop the camera to edit; existing incidents keep their original location.')
                with st.form(f'location_{name}'):
                    label = st.text_input('Road location / landmark', value=location.get('label',''), max_chars=120)
                    lat = st.text_input('Latitude (optional)', value='' if location.get('latitude') is None else str(location['latitude']))
                    lon = st.text_input('Longitude (optional)', value='' if location.get('longitude') is None else str(location['longitude']))
                    save_location = st.form_submit_button('Save camera location', disabled=thread_states[name])
                if save_location:
                    try:
                        hub.set_location(name, label, lat, lon)
                        st.session_state['review_message'] = 'Camera location saved locally.'
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
            with st.expander(f'Restricted zone and fall checks — {name}'):
                config = worker.scene_config
                zone = config['zone'] or {'rectangle':[.3,.3,.7,.9],'classes':['person']}
                st.caption('Coordinates are fractions of the image: 0 is left/top and 1 is right/bottom. The preview shows the saved zone. Stop the camera before editing.')
                with st.form(f'scene_{name}'):
                    enabled = st.checkbox('Enable restricted-zone monitoring',value=config['zone'] is not None)
                    horizontal = st.slider('Zone left / right',0.,1.,(float(zone['rectangle'][0]),float(zone['rectangle'][2])),step=.01)
                    vertical = st.slider('Zone top / bottom',0.,1.,(float(zone['rectangle'][1]),float(zone['rectangle'][3])),step=.01)
                    classes = st.multiselect('Objects restricted in this zone',['person','bicycle','car','motorcycle','bus','truck'],default=zone['classes'])
                    fall = st.checkbox('Enable experimental pose fall checks (unvalidated)',value=config['fall_enabled'])
                    st.caption('A vehicle-accident model does not detect falls. The separate pose rule may miss falls or confuse other motion; no fall accuracy measurement exists.')
                    teammate = st.checkbox('Use teammate trained CNN–LSTM (falls and fighting)', value=config.get('teammate_enabled', False))
                    st.caption('Reuses the saved trained weights with MoveNet poses. Needs 30 reliable poses per tracked person. His reported 80% is not verified for this camera; live timing and learned fight performance need testing.')
                    preview_scene = st.form_submit_button('Preview restricted zone')
                    save_scene = st.form_submit_button('Save scene rules',disabled=thread_states[name])
                if preview_scene or save_scene:
                    try:
                        rectangle = [horizontal[0],vertical[0],horizontal[1],vertical[1]]
                        draft_zone = {'rectangle':rectangle,'classes':classes} if enabled else None
                        # Render first to validate coordinates without altering saved settings.
                        preview_areas(worker.traffic_rules.config,draft_zone)
                        if preview_scene:
                            st.session_state[f'zone_draft_{name}'] = draft_zone
                        else:
                            hub.set_scene_config(name,draft_zone,fall,teammate_enabled=teammate)
                            st.session_state.pop(f'zone_draft_{name}',None)
                            st.session_state['review_message'] = 'Scene rules saved. Start the camera to apply them.'
                            st.rerun()
                    except ValueError as error:
                        st.error(str(error))
                zone_key = f'zone_draft_{name}'
                st.image(preview_areas(worker.traffic_rules.config,st.session_state.get(zone_key,worker.scene_config['zone'])),width='stretch')
                st.caption('Draft zone preview — not saved.' if zone_key in st.session_state else 'Saved restricted zone. Purple marks its boundaries.')
    st.session_state['camera_thread_states'] = thread_states
    st.session_state['camera_saved_counts'] = {name: worker.snapshot()['saved_candidates'] for name, worker in hub.workers.items()}
    live_panels(hub)


@st.fragment(run_every=1)
def live_panels(hub):
    # Refresh controls when an asynchronous disconnect or idle timeout stops a worker.
    current_states = {name: worker.thread.is_alive() for name, worker in hub.workers.items()}
    if current_states != st.session_state.get('camera_thread_states', current_states):
        st.rerun()
    saved_counts = {name: worker.snapshot()['saved_candidates'] for name, worker in hub.workers.items()}
    if saved_counts != st.session_state.get('camera_saved_counts', saved_counts):
        st.rerun()
    st.write('**Live alert sound**')
    render_alarm(hub)
    for name, worker in list(hub.workers.items()):
        snapshot = worker.snapshot()
        with st.container(border=True):
            st.write(f'**{name} — {snapshot["status"]}**')
            preview, analysis = st.columns([1.15, 1.6], gap='large')
            with preview:
                # Big banner beside the view while an alarm is active; clears 5 s after the last detection.
                render_anomaly_banner(snapshot.get('alerts'), time.monotonic())
                weapon_state = snapshot.get('weapon_crowd')
                if weapon_state and weapon_state.get('weapon_seen') or weapon_state and weapon_state.get('weapon_active'):
                    if weapon_state.get('alarm_active'):
                        st.error('Possible weapon + sustained crowd disturbance — immediate human review needed.')
                    else:
                        st.warning('Experimental possible-weapon flag — ' + weapon_state['status'])
                if snapshot.get('video_finished'):
                    st.info('Uploaded video finished. Click Start camera to play it again from the beginning.')
                if snapshot['preview'] is not None:
                    st.image(snapshot['preview'], width='stretch')
                    st.caption('Local camera image with model regions' if worker.show_camera else 'Private detection canvas; no source pixels')
                else:
                    st.info('No current camera frame. Click Start camera or check the connection.')
                st.caption('Labelled boxes identify tracked people/vehicles. Purple marks the configured zone. Incident-model regions are separate; fight scores describe the scene.')
            with analysis:
                stale = snapshot['updated_at'] is None or time.monotonic()-snapshot['updated_at']>3
                accident = None if stale else snapshot['accident_score']
                fight = None if stale else snapshot['fight_score']
                a, b, c = st.columns(3)
                a.metric('Accident score', 'Unavailable' if accident is None else f'{accident:.3f}')
                b.metric('Fight score', 'Waiting / unavailable' if fight is None else f'{fight:.3f}')
                c.metric('Processing FPS', f'{snapshot["fps"]:.1f}' if not stale else '—')
                context = snapshot.get('scene_context') if not stale else None
                if not stale and (worker.scene_config.get('fall_enabled') or worker.scene_config.get('teammate_enabled')):
                    from shared.pose_visibility import person_border_coverage
                    visibility=person_border_coverage(snapshot['boxes'])
                    if visibility['border_tracks']:
                        st.info(f"Fall input coverage: {len(visibility['border_tracks'])}/{visibility['tracked_people']} tracked person boxes touch the image border. "
                                'Full-body visibility may be limited; position the camera so shoulders, hips and legs stay in view.')
                    if visibility['unavailable_tracks']:
                        st.caption('Person-box visibility is unavailable for some tracks.')
                if context:
                    st.write(f"**Tracked now: {context['people']} people · {context['vehicles']} vehicles**")
                    st.caption(f"Overlapping track pairs: {len(context['overlap_pairs'])}. Overlap alone never creates an accident alert.")
                    tracks = [item for item in snapshot['boxes'] if item.get('track_id')]
                    with st.expander('Tracked objects and current detections'):
                        st.dataframe([{'Track':item['track_id'],'Class':item['class_name'],'Detection score':round(item['score'],3)} for item in tracks],hide_index=True,width='stretch')
                for candidate in snapshot.get('scene_candidates',[]) if not stale else []:
                    title = {**TYPES, 'intrusion':'Restricted-zone candidate', 'fall':'Experimental possible-fall candidate', 'fight':'Teammate possible-fight candidate'}[candidate['kind']]
                    st.warning(title+f" · Track {candidate['track_id']} · needs review")
                if worker.scene_config.get('teammate_enabled', False):
                    st.write('**Teammate final human-anomaly checkpoint**')
                    human = snapshot.get('human_report') if not stale else None
                    st.caption(human['status'] if human else 'Waiting / unavailable — no fresh teammate result')
                    if human and 'pose_inference_ms' in human:
                        st.caption(f"Pose extractor: {human['backend']} · {human['pose_inference_ms']:.0f} ms. Accuracy on our videos has not been measured.")
                    rows = []
                    for person in human.get('people', []) if human else []:
                        scores = person.get('scores')
                        top = max(scores, key=scores.get) if scores else None
                        ranking = sorted(scores.values(), reverse=True) if scores else []
                        gate = ('Unavailable' if not scores else
                                'No fall/fight score gate' if top == 'normal' else
                                'Below 0.8' if scores[top] < .8 else
                                'Class margin below 0.1' if ranking[0]-ranking[1] < .1 else
                                'Score gates met; confirmation is separate')
                        rows.append({'Track': person['track_id'], 'Reliable poses': person['frames'],
                            'Pose status': person.get('pose_status', 'Scoring' if scores else 'Collecting 30 poses'),
                            'Highest-scoring class': top or 'Unavailable', 'Alert score gates': gate,
                            'Normal score': None if scores is None else scores['normal'],
                            'Fight score': None if scores is None else scores['fighting'],
                            'Fall score': None if scores is None else scores['fall'],
                            'Window duration (s)': person.get('window_seconds')})
                    if rows:
                        st.dataframe(rows, hide_index=True, width='stretch')
                    st.caption('Per-person softmax scores, not accuracy. A top fall/fight score >=0.8 with a 0.1 class margin in two overlapping windows creates a review candidate and alarm. Missing or ambiguous poses reset warmup. Vehicle accidents use the separate detector.')
                traffic_report = snapshot.get('traffic_report') if not stale else None
                st.write('**Live risk / rule indices**')
                metrics = st.columns(3)
                for column, kind, label in zip(metrics,('stalled','wrong_way','crowd'),('Stalled timer','Wrong-way movement','Crowd risk index')):
                    result = traffic_report[kind] if traffic_report else {}
                    index = result.get('index')
                    column.metric(label, '—' if index is None else f'{index:.0f}%')
                st.caption('Percentages express prototype indices, not event probabilities. — means disabled, stale or insufficient data. Vehicle indices reach 100% when their rule is satisfied.')
                if traffic_report:
                    with st.expander('Why these indices changed'):
                        for kind, label in (('stalled','Stalled vehicle'),('wrong_way','Wrong-way'),('crowd','Crowd')):
                            st.write(f"**{label}:** {traffic_report[kind]['reason']}")
                        st.caption('Crowd warnings need 2s above the index threshold with the configured reference count. Missing tracks reset motion measurements. No stampede accuracy measurement exists.')
                if accident is None:
                    st.info('Detection status: unavailable')
                elif accident>=0.6 or fight is not None and fight>0.8:
                    st.warning('Candidate anomaly — needs review')
                elif fight is None:
                    st.info('Fight analysis: waiting for eight continuous samples. Accident score is available.')
                else:
                    st.success('Below both model thresholds')
                history = snapshot['history']
                if history:
                    st.write('**Live scores, last 30 s**')
                    render_worker_chart(snapshot)
                    if stale:
                        st.caption('Historical values only — this camera is not supplying fresh measurements.')
                    fraction = snapshot['summary']['flagged_share']
                    st.caption(f"Last 60s: {'not enough usable data' if fraction is None else f'{fraction:.1%} of jointly scored samples crossed a threshold'} · {snapshot['summary']['insufficient_samples']} incomplete samples")
                else:
                    st.caption('The live score chart appears when frames arrive.')
                st.write('**Measured accuracy: Not evaluated**')
                st.caption('Confidence/model scores are not accuracy. Accuracy requires labelled examples for this camera setup. Below threshold does not establish safety.')
                st.caption(f"Saved candidates this camera session: {snapshot['saved_candidates']}. Incident-model groups need two high samples. Zone/fall candidates save at rule confirmation; they remain unconfirmed.")
                if snapshot['record_error']:
                    st.error(snapshot['record_error'])
    st.caption('Saved live evidence contains boxes on a blank canvas, never source pixels. No emergency requests are sent. Multiple real streams have not yet been performance-tested. The indoor laptop view tests connectivity, not road detection accuracy.')


def render_upload_camera(hub):
    """Run a local video file through the real live detectors, as if it were a camera (Claude, 22 Oct 2026)."""
    with st.expander('Upload a video as live camera'):
        st.caption('The video plays at real-time speed through the same live detectors as a camera (accident, fight, '
                   'tracking, zone/traffic rules), with the same alarm sound, banner and chart. Candidates are saved to the '
                   "Alerts queue like a camera's. The selected file is kept locally under storage/uploaded_videos/.")
        st.warning('Can you trust this video? RoadWatch cannot reliably tell whether a clip is genuine, edited, AI-generated, '
                   'or a deepfake. Untrusted or manipulated footage can cause false alerts. Proceed only if you trust its source; '
                   'this confirmation is not an authenticity check.')
        epoch = st.session_state.setdefault('upload_widget_epoch', 0)
        allowed = st.checkbox('I understand; enable video selection', key=f'upload_trust_ack_{epoch}')
        upload = st.file_uploader('Select a video file', type=VIDEO_TYPES, disabled=not allowed,
                                  key=f'upload_camera_file_{epoch}')
        if upload is not None and allowed:
            st.info(f'Selected: {upload.name} ({upload.size:,} bytes). The file will not be saved or analyzed until you proceed.')
            camera_name = st.text_input('Camera name (optional)', max_chars=40, placeholder='Video: <file name>')
            show_camera = st.checkbox('Show video images locally (no recording)', value=True)
            st.write('**Extra demo detectors (optional, off by default)**')
            chosen = [kind for kind in EXTRAS if st.checkbox(extra_label(kind), value=False, key=f'upload_extra_{kind}')]
            st.caption("From Codex's demo work (work/demo_rules/HANDOVER.md). Each passed one chosen incident/normal pair; "
                       'none has an accuracy measurement. Zone = a fixed virtual polygon (x 0.30–0.65, y 0.40–0.95), not a real '
                       'restricted area. Crowd surge is not stampede detection. Their alarms sound and show the banner but are '
                       'not saved to the Alerts queue. Stopped vehicle and mugging did not work and are not offered.')
            cancel, proceed = st.columns(2)
            if cancel.button('Cancel and clear video', key='cancel_uploaded_video'):
                st.session_state['upload_widget_epoch'] = epoch + 1
                st.rerun()
            add = proceed.button('I trust this video — proceed', type='primary', key='proceed_uploaded_video')
        else:
            add = False
            if upload is not None:
                st.info('The selected file is not available to process until you enable selection again.')
                if st.button('Clear selected video', key='clear_untrusted_upload'):
                    st.session_state['upload_widget_epoch'] = epoch + 1
                    st.rerun()
        if add:
            try:
                path, duration = save_upload(upload.name, upload.getvalue())
                name = camera_name.strip() or ('Video: ' + Path(upload.name).stem)[:40]
                add_uploaded(hub, name, path, upload.name, chosen, show_camera)
                st.session_state['upload_widget_epoch'] = epoch + 1
                st.session_state['review_message'] = (f'Uploaded video added as camera "{name}"' +
                    (f' ({duration:.0f} s)' if duration else '') + '. Click Start camera to run it.')
                st.rerun()
            except ValueError as error:
                st.error(str(error))

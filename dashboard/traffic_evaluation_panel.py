"""Review highway/crowd settings and labels independently of incident labels."""
import json

import pandas as pd
import streamlit as st

from dashboard.area_preview import preview_areas, validate_preview_traffic
from shared.evaluation import ROOT
from shared.traffic_evaluation import (MANIFEST, REPORT, LABEL_NAMES, load_manifest,
                                       update_review, report_is_current)
from shared.traffic_rules import DIRECTIONS, TYPES
from shared.video_preview import browser_video_path
from shared.crowd_reference import assess_crowd_events
from shared.incidents import sha256_file
from shared.tracker_comparison import COMPARISON_CODE


def render_tracker_overlap_check():
    path = ROOT/'storage/tracker_overlap_check/latest.json'
    if not path.is_file():
        return
    try:
        result = json.loads(path.read_text(encoding='utf-8'))
        sources = ('data/detrac-holdout/protocol.json','storage/detrac-holdout/report.json',
                   'data/detrac-holdout/manifest.json')
        protocol = (ROOT/result['protocol_path']).resolve()
        if (not protocol.is_relative_to((ROOT/'storage/tracker_overlap_check').resolve()) or
                sha256_file(protocol)!=result['protocol_sha256'] or
                set(result['source_hashes'])!=set(sources) or
                any(sha256_file(ROOT/p)!=result['source_hashes'][p] for p in sources) or
                set(result['code_sha256'])!=set(COMPARISON_CODE) or
                any(sha256_file(ROOT/p)!=result['code_sha256'][p] for p in COMPARISON_CODE) or
                sha256_file(ROOT/'artifacts/models/road_objects_yolov8n.pt')!=result['model_sha256']):
            st.caption('Older overlap/occlusion comparison hidden until rerun.')
            return
        with st.expander('Overlap and occlusion checks — cached development sample'):
            st.warning('Experimental tracker kept offline: more vehicles matched, but more unmatched boxes and regressions in difficult scenes.')
            st.dataframe(pd.DataFrame([{'Tracker':'Current' if name=='baseline' else 'Overlap matching — offline',
                                      'Matched-observation precision':f"{r['precision']:.1%}",
                                      'Matched-observation recall':f"{r['recall']:.1%}",
                                      'Occluded-box recall':f"{r['occluded_recall']:.1%}",
                                      'Overlapping-box recall':f"{r['overlapping_recall']:.1%}",
                                      'Unmatched tracking boxes':r['fp'],
                                      'Adjacent matched-ID changes':r['adjacent_id_changes']}
                                     for name,r in result['summary'].items()]),hide_index=True,width='stretch')
            st.caption('320 observations from eight previously used recordings. This reuse is development evidence, not a fresh held-out test. Missing matches are excluded from adjacent ID comparisons; unmatched boxes are not incident alarms. No new downloads or training occurred.')
            paired = result['paired_identity']['overlap_or_occluded']
            st.caption(f"On {paired['common_adjacent_pairs']} difficult adjacent pairs matched by both trackers, ID changes were {paired['baseline_id_changes']} → {paired['iou_matching_id_changes']}. This conditional count is not tracking accuracy.")
            st.dataframe(pd.DataFrame([{'Recording':seq,'Weather':r['weather'],
                                      'Current unmatched boxes':r['baseline']['fp'],
                                      'Experimental unmatched boxes':r['iou_matching']['fp'],
                                      'Current difficult-pair ID changes':r['paired']['overlap_or_occluded']['baseline_id_changes'],
                                      'Experimental difficult-pair ID changes':r['paired']['overlap_or_occluded']['iou_matching_id_changes']}
                                     for seq,r in result['by_sequence'].items()]),hide_index=True,width='stretch')
            st.caption('Two overlapping bounding boxes do not establish a collision. Accident detection remains a separate model and requires event-labelled validation.')
    except (OSError, ValueError, KeyError, TypeError) as error:
        st.caption(f'Overlap/occlusion comparison unavailable: {error}')


def render_stationary_diagnostic(audit):
    path = ROOT/'storage/traffic_diagnostics/stationary-detection-comparison.json'
    if not path.is_file():
        return
    try:
        diagnostic = json.loads(path.read_text(encoding='utf-8'))
        code_files = ('edge/diagnose_stationary_detection.py','edge/offline_scene_tracker.py',
                      'shared/source_vehicle_audit.py')
        if (diagnostic['source_report_sha256'] != audit['source_report_sha256'] or
                diagnostic['source_metadata_sha256'] != audit['source_metadata_sha256'] or
                set(diagnostic.get('code_sha256',{})) != set(code_files) or
                any(diagnostic['code_sha256'][name] != sha256_file(ROOT/name) for name in code_files)):
            st.caption('Older stationary tracking experiment hidden until rerun.')
            return
        names = {'640':'Current tracker, 640 input','1280':'Current tracker, 1280 input',
                 '640_low_activation':'Lower activation — offline',
                 '640_iou_matching':'Box overlap matching — offline'}
        with st.expander('Offline stationary tracking comparison'):
            st.dataframe(pd.DataFrame([{'Variant':names[name],
                                      'Target box matches before tracking':r['summary']['raw_target_matches'],
                                      'Target matches after tracking':r['summary']['target_matched_samples'],
                                      'Longest target stationary timer (s)':round(r['summary']['maximum_target_stationary_seconds'],2),
                                      'Verified target warnings':r['summary']['target_supported_events']}
                                      for name,r in diagnostic['comparisons'].items()]),hide_index=True,width='stretch')
            st.caption('One source-assisted development target; matching counts are not accuracy. The two reused normal-road controls stayed quiet, but identity switches, occlusion and crowd effects need broader tests. Experimental trackers are not connected to live cameras.')
            r = diagnostic['comparisons']['640_iou_matching']
            history = []
            for sample, observation in zip(r['samples'],r['source_audit']['observations']):
                key = observation['matched_track_id']
                index = sample['stationary_timer_by_track'].get(key) if key else None
                history.append({'Video seconds':sample['time_seconds'],
                                'Target stationary timer (s)':index*diagnostic['parameters']['stationary_wait_seconds']/100 if index is not None else None,
                                'Required stationary duration (s)':diagnostic['parameters']['stationary_wait_seconds']})
            st.line_chart(pd.DataFrame(history).set_index('Video seconds'))
            st.caption('Timer accumulates only within the selected road area and movement tolerance; movement or missing observations reset it. This is not proof of engine failure.')
    except (OSError, ValueError, KeyError, TypeError) as error:
        st.caption(f'Stationary tracking comparison unavailable: {error}')


def render_stationary_source_audit(clip):
    if clip['id'] != 'ota-stationary-01':
        return
    path = ROOT/'storage/traffic_diagnostics/ota-stationary-01-object-audit.json'
    if not path.is_file():
        return
    try:
        audit = json.loads(path.read_text(encoding='utf-8'))
        code_files = ('edge/audit_stationary.py','shared/source_vehicle_audit.py')
        metadata = (ROOT/audit['source_metadata_path']).resolve()
        if (audit['source_report_sha256'] != sha256_file(REPORT) or
                audit['source_clip_sha256'] != clip['source_sha256'] or
                not metadata.is_relative_to((ROOT/'data/evaluation').resolve()) or
                audit['source_metadata_sha256'] != sha256_file(metadata) or
                set(audit.get('code_sha256', {})) != set(code_files) or
                any(audit['code_sha256'][name] != sha256_file(ROOT/name) for name in code_files)):
            st.caption('Older stationary source audit hidden. Rerun the stationary audit after refreshing the video report.')
            return
        counts = audit['summary']
        st.write('**Broken-down source vehicle — object association**')
        st.caption(f"Target matched in {counts['target_matched_samples']}/{counts['source_target_visible_samples']} sampled observations with a publisher target box. "
                   f"Stationary candidates: {counts['candidate_events']}; source-target-supported candidates: {counts['target_supported_events']}.")
        if not counts['target_supported_events']:
            st.warning('No stationary warning is verified on the vehicle labelled as broken down. This is not a successful breakdown detection or a correctly quiet normal video.')
        st.caption('Box and capture-time association checks the affected vehicle. It does not establish the cause of a stop; queues and parked vehicles still require review.')
        notes_path = ROOT/'storage/traffic_diagnostics/ota-stationary-01-observer-notes.json'
        if notes_path.is_file():
            try:
                notes = json.loads(notes_path.read_text(encoding='utf-8'))
                if notes['source_sha256']==clip['source_sha256'] and any(
                        o.get('identity_confirmed') and o.get('source_object_id')==audit.get('source_object_id')
                        for o in notes['observations']):
                    st.caption('Your review: highlighted source vehicle confirmed; suspected breakdown. The ten-second stationary reference label remains unknown.')
            except (OSError, ValueError, KeyError, TypeError):
                st.caption('Saved observer notes could not be read.')
        if audit['events']:
            st.dataframe(pd.DataFrame([{key:e[key] for key in ('track_id','confirmed_at','target_supported',
                                      'confirmation_target_iou','target_matches_in_confirmation_window')}
                                      for e in audit['events']]), hide_index=True, width='stretch')
        render_stationary_diagnostic(audit)
        render_tracker_overlap_check()
    except (OSError, ValueError, KeyError, TypeError) as error:
        st.caption(f'Stationary source audit unavailable: {error}')


def render_crowd_comparison(identifier):
    comparisons = (
        ('crowd-motion-comparison.json', ('edge/check_crowd_motion.py',
          'shared/crowd_motion_experiment.py', 'shared/crowd_reference.py')),
        ('crowd-motion-burst-comparison.json', ('edge/compare_crowd_motion_burst.py',
          'shared/motion_burst.py', 'shared/crowd_reference.py')),
    )
    rows = []
    burst_clip = None
    for filename, code_files in comparisons:
        path = ROOT / 'storage/traffic_diagnostics' / filename
        if not path.is_file():
            continue
        try:
            result = json.loads(path.read_text(encoding='utf-8'))
            if (result.get('source_report_sha256') != sha256_file(REPORT) or
                    set(result.get('code_sha256', {})) != set(code_files) or
                    any(result['code_sha256'][name] != sha256_file(ROOT/name) for name in code_files)):
                st.caption('An older offline crowd comparison is hidden until rerun.')
                continue
            summaries = result['summary']
            if filename == 'crowd-motion-burst-comparison.json':
                summaries = {'Motion burst — offline': summaries}
                burst_clip = next((r for r in result['clips'] if r['id'] == identifier), None)
            for name, counts in summaries.items():
                rows.append({'Rule': {'current':'Current crowd rule',
                                      'axial_experiment':'Axial motion — offline'}.get(name, name),
                             'Escape windows warned': f"{counts['escape_windows_detected']}/{counts['escape_intervals']}",
                             'Escape windows missed': counts['escape_warnings_not_raised'],
                             'Warnings at uncertain onset': counts['uncertain_onset_warnings'],
                             'Normal / early false warnings': counts['early_or_normal_false_warnings']})
        except (OSError, ValueError, KeyError, TypeError) as error:
            st.caption(f'Offline crowd comparison unavailable: {error}')
    if not rows:
        return
    with st.expander('Offline crowd experiments — development results'):
        st.dataframe(pd.DataFrame(rows), hide_index=True, width='stretch')
        st.caption('Three staged escapes from one university source compilation. Unknown onset warnings are shown separately. Misses include insufficient tracking. These are not stampede accuracy or calibrated risk percentages.')
        st.caption('Motion-burst thresholds are fitted to these same normal clips, so their zero false warnings are not an independent validation result. Neither experiment runs in live cameras or sounds the alarm.')
        if burst_clip:
            st.write('**Motion-burst history — selected video, offline**')
            threshold = burst_clip['calibration']['threshold']
            history = pd.DataFrame([{'Video seconds':s['time'],
                                    'Motion / body height / second':s['speed'],
                                    'Scene threshold':threshold}
                                   for s in burst_clip['samples']]).set_index('Video seconds')
            st.line_chart(history)
            st.caption('Image motion normalised by detected body height; not physical speed. Missing flow is unavailable data. A burst also needs eight recently visible people and 0.6s continuous above-threshold motion.')
            if burst_clip['timing']['events']:
                st.dataframe(pd.DataFrame(burst_clip['timing']['events']), hide_index=True, width='stretch')


def render_traffic_evaluation():
    st.subheader('Highway and crowd video checks')
    st.caption('Review saved videos, their areas and their labels. These settings are separate from live cameras.')
    if not MANIFEST.is_file():
        st.info('Prepare the saved-video review list first.')
        st.code('.\\scripts\\run_traffic_evaluation.ps1 -PrepareOnly', language='powershell')
        return
    try:
        manifest = load_manifest()
    except (ValueError, OSError, KeyError) as error:
        st.error(f'Traffic review list could not be read: {error}')
        return
    st.info('Accident/fight labels do not label stationary vehicles, lane direction or crowd behaviour. Unknown labels and draft areas are excluded from accuracy. Crowd percentages remain an unvalidated index.')
    clips = {c['id']: c for c in manifest['clips']}
    titles = {'walking-review': 'Walking clip', 'traffic-review-01': 'Highway traffic', 'traffic-review-02': 'Busy traffic',
              'ota-wrong-way-01': 'Wrong-side-of-road example', 'ota-stationary-01': 'Stationary vehicle example (new)',
              'ota-roundabout-wrong-way-01': 'Wrong-direction roundabout example (new)'}
    titles.update({c['id']:c['display_name'] for c in clips.values() if c.get('display_name')})
    identifier = st.selectbox('Highway / crowd evaluation video', list(clips),
                             format_func=lambda key: clips[key].get('display_name',titles.get(key,key)), key='traffic_eval_video')
    clip, prefix = clips[identifier], 'traffic_eval_' + identifier
    config = clip['config']
    st.caption('Areas and direction: ' + ('reviewed' if clip['config_reviewed'] else 'draft — review pending'))
    if clip.get('review_method'):
        st.caption('Reference review: ' + clip['review_method'] + '. This is a development example, not a blind test.')
    if clip.get('stalled_reference_note'):
        st.info(clip['stalled_reference_note'])
    if clip.get('crowd_onset_bounds'):
        bounds = clip['crowd_onset_bounds']
        st.info(f"Staged escape starts between {bounds['earliest']:.1f}s and {bounds['latest']:.1f}s in this excerpt. A warning before that is not credited as detecting the escape. This footage does not label a real stampede.")
    if clip.get('publisher_behaviour'):
        if clip['config']['crowd_enabled']:
            st.info('Source behaviour: ' + clip['publisher_behaviour'] +
                    '. These staged research intervals have source-assisted visual labels; they do not label crowd crush or stampede probability.')
        else:
            st.info('Source annotation: ' + clip['publisher_behaviour'] +
                    '. Check the affected vehicle, its lane and expected direction before saving the reference label.')
    if clip.get('review_invalidation_reason'):
        st.warning(clip['review_invalidation_reason'] + ' The earlier review is preserved in history; this case is excluded from accuracy until its revised area/direction is reviewed.')
    if st.checkbox('Show original video for highway / crowd review', key=prefix + '_show', value=True):
        try:
            video_path = browser_video_path(clip, ROOT)
            st.video(str(video_path))
            st.download_button('Download review video', data=video_path.read_bytes(),
                               file_name=clip['id']+'.mp4', mime='video/mp4', key=prefix+'_download')
        except (ValueError, OSError) as error:
            st.error(str(error))
    st.caption('Watch the entire clip. For a road select one travel direction and exclude parked vehicles, opposing lanes and junction queues. Leave uncertain labels unknown. Crowd labels describe behaviour requiring review; they cannot certify stampede likelihood.')
    choices = {'Unknown / not reviewed': None, 'No such behaviour in the selected area': False,
               'Such behaviour occurs in the selected area': True}
    with st.form(prefix + '_form'):
        fixed = st.checkbox('The evaluation video uses a fixed camera', value=config['fixed_camera'])
        left, right = st.columns(2)
        with left:
            stalled = st.checkbox('Evaluate stationary vehicles', value=config['stalled_enabled'])
            wrong = st.checkbox('Evaluate travel against lane direction', value=config['wrong_way_enabled'])
            lane_x = st.slider('Evaluation lane left / right', 0., 1., (float(config['lane'][0]), float(config['lane'][2])), step=.01)
            lane_y = st.slider('Evaluation lane top / bottom', 0., 1., (float(config['lane'][1]), float(config['lane'][3])), step=.01)
            direction = st.selectbox('Evaluation lane direction', list(DIRECTIONS), index=list(DIRECTIONS).index(config['direction']))
            seconds = st.number_input('Evaluation stationary wait (seconds)', 5., 120., float(config['stalled_seconds']), step=1.)
            tolerance = st.slider('Evaluation stationary movement tolerance', .002, .05, float(config['stationary_tolerance']), step=.001)
            distance = st.slider('Evaluation opposing movement distance', .02, .3, float(config['wrong_way_distance']), step=.01)
        with right:
            crowd = st.checkbox('Evaluate crowd behaviour', value=config['crowd_enabled'])
            crowd_x = st.slider('Evaluation crowd area left / right', 0., 1., (float(config['crowd_zone'][0]), float(config['crowd_zone'][2])), step=.01)
            crowd_y = st.slider('Evaluation crowd area top / bottom', 0., 1., (float(config['crowd_zone'][1]), float(config['crowd_zone'][3])), step=.01)
            count = st.number_input('Evaluation crowd reference count', 3, 80, config['crowd_count'])
            threshold = st.slider('Evaluation crowd alert index', 60., 95., float(config['crowd_alert_index']), step=1.)
        labels = {}
        for kind, label in LABEL_NAMES.items():
            selection = st.selectbox(label + ' — reference label', list(choices),
                                     index=list(choices.values()).index(clip['labels'][kind]))
            labels[kind] = choices[selection]
        reviewer = st.text_input('Highway / crowd label reviewer', max_chars=80)
        notes = st.text_area('Review notes: behaviour, selected areas and direction', max_chars=1000)
        confirmed = st.checkbox('I watched the entire video and checked the selected areas and direction')
        preview = st.form_submit_button('Preview evaluation areas')
        save = st.form_submit_button('Save highway / crowd review')
    draft = {'fixed_camera': fixed, 'stalled_enabled': stalled, 'wrong_way_enabled': wrong, 'crowd_enabled': crowd,
             'lane': [lane_x[0], lane_y[0], lane_x[1], lane_y[1]],
             'crowd_zone': [crowd_x[0], crowd_y[0], crowd_x[1], crowd_y[1]], 'direction': direction,
             'stalled_seconds': seconds, 'stationary_tolerance': tolerance, 'wrong_way_distance': distance,
             'crowd_count': int(count), 'crowd_alert_index': threshold}
    if preview or save:
        try:
            if preview:
                st.session_state[prefix + '_preview'] = validate_preview_traffic(draft)
            else:
                if not confirmed:
                    raise ValueError('Watch the entire video and confirm the areas/direction before saving known labels.')
                update_review(identifier, draft, labels, reviewer, notes)
                st.session_state.pop(prefix + '_preview', None)
                manifest = load_manifest()
                config = next(c['config'] for c in manifest['clips'] if c['id'] == identifier)
                st.success('Review saved. Rerun the video check to refresh its measurements. Live camera settings were not changed.')
        except (ValueError, OSError) as error:
            st.error(str(error))
    st.image(preview_areas(st.session_state.get(prefix + '_preview', config)), width='stretch')
    st.caption('Image-coordinate grid: yellow lane and expected direction; blue crowd area. A preview does not save or start monitoring.')
    st.code('.\\scripts\\run_traffic_evaluation.ps1', language='powershell')
    if not REPORT.is_file():
        return
    try:
        report = json.loads(REPORT.read_text(encoding='utf-8'))
        if not report_is_current(report, manifest):
            st.warning('The labels, settings, source bytes, model or evaluation code changed. Rerun the video check; old results are hidden.')
            return
        st.caption('Saved video replay at ' + report['run_at_utc'] + '. Alarm messages were checked without playing sound or changing the live review queue.')
        st.dataframe(pd.DataFrame([{'Video': titles.get(row['id'], row['id']), 'Status': row['status'],
                                   'Areas reviewed': row.get('config_reviewed', False),
                                   'Stationary candidates': row.get('candidate_counts', {}).get('stalled'),
                                   'Opposing-travel candidates': row.get('candidate_counts', {}).get('wrong_way'),
                                   'Crowd candidates': row.get('candidate_counts', {}).get('crowd'),
                                   'Alarm messages': row.get('alarm_messages'), 'Error': row.get('error', '')}
                                  for row in report['clips']]), hide_index=True, width='stretch')
        selected = next((r for r in report['clips'] if r['id'] == identifier), None)
        if selected and selected['status'] == 'complete':
            if clip.get('crowd_onset_bounds') and clip['labels']['crowd'] is True:
                timing = assess_crowd_events(clip, [e for e in selected['events'] if e['kind'] == 'crowd'])
                if timing['escape_warning_not_raised']:
                    st.warning('Current crowd rule did not warn during the reviewed escape window. Insufficient tracking is an operational miss, even when this video is excluded from clip accuracy.')
                if timing['onset_uncertain_warning']:
                    st.caption('An alert occurred within the uncertain onset interval; it is not counted as a definite escape-window warning.')
            false_warnings = [LABEL_NAMES[kind] for kind in TYPES
                              if selected['labels'][kind] is False and selected['predictions'][kind] is True]
            misses = [LABEL_NAMES[kind] for kind in TYPES
                      if selected['labels'][kind] is True and selected['predictions'][kind] is False]
            if false_warnings:
                st.warning('False warning against your saved normal label: ' + '; '.join(false_warnings) +
                           '. This clip is a development example for improving the rule.')
            if misses:
                st.warning('Missed behaviour against your saved reference label: ' + '; '.join(misses))
            st.write('**Saved index history — selected video**')
            history = pd.DataFrame([{'Video seconds': s['time_seconds'], **s['indices']} for s in selected['samples']]).set_index('Video seconds')
            st.line_chart(history.rename(columns={kind: TYPES[kind] for kind in TYPES}))
            st.caption('These are replay indices, not current camera readings or calibrated risk probabilities. Draft configurations produce exploratory candidates only.')
            if selected['events']:
                st.dataframe(pd.DataFrame([{key: e[key] for key in ('kind', 'start', 'confirmed_at', 'reason')} for e in selected['events']]), hide_index=True, width='stretch')
        if clip['config']['crowd_enabled']:
            render_crowd_comparison(identifier)
        if clip['config']['stalled_enabled']:
            render_stationary_source_audit(clip)
        for split, results in report['metrics'].items():
            if not any(v['total_clips'] for v in results.values()):
                continue
            for kind, result in results.items():
                st.write(f"**{split.title()} · {LABEL_NAMES[kind]}** · scored {result['evaluated_clips']}/{result['total_clips']} videos")
                st.caption(f"Correct alerts: {result['tp']} · false warnings: {result['fp']} · "
                           f"correct quiet videos: {result['tn']} · missed labelled videos: {result['fn']} · "
                           f"excluded: {result['excluded_clips']}")
                if result['accuracy'] is None:
                    st.caption(result['accuracy_status'])
                else:
                    st.caption(f"Measured on {result['evaluated_clips']} labelled {split} videos: "
                               f"{result['positive_clips']} positive and {result['negative_clips']} negative. This is not live-camera accuracy.")
                    columns = st.columns(4)
                    for column, key in zip(columns, ('accuracy', 'precision', 'recall', 'f1')):
                        value = result[key]
                        accuracy_name = {'stalled':'Stalled-vehicle clip accuracy','wrong_way':'Wrong-way clip accuracy','crowd':'Crowd clip accuracy'}[kind]
                        column.metric(accuracy_name if key == 'accuracy' else key.title(), f'{value:.1%}' if value is not None else 'Not measurable')
    except (ValueError, KeyError, TypeError, OSError) as error:
        st.warning(f'Saved highway / crowd report could not be displayed: {error}')

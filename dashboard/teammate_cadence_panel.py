"""Display the offline cadence experiment separately from the original evaluation."""
import json

import pandas as pd
import streamlit as st

from shared.evaluation import ROOT, manifest_hash
from shared.incidents import sha256_file

VARIANTS = {'current-3.2fps': 'Current cadence', 'script-default-stride3': 'Every third source frame'}


def render_cadence_comparison(manifest):
    with st.expander('Offline sampling comparison and pose losses'):
        path = ROOT/'storage/teammate_evaluation/cadence-comparison.json'
        if not path.is_file():
            st.caption('No cadence comparison is saved yet.')
            st.code('.\\scripts\\run_teammate_cadence_check.ps1', language='powershell')
            return
        try:
            result = json.loads(path.read_text(encoding='utf-8'))
            if (result['manifest_sha256'] != manifest_hash(manifest) or
                    result['baseline_sha256'] != sha256_file(ROOT/'storage/teammate_evaluation/latest.json')):
                st.warning('The cadence comparison is hidden because its original evaluation or reviews changed.')
                return
            for collection in ('model_file_hashes', 'code_sha256'):
                for name, digest in result[collection].items():
                    asset = (ROOT/name).resolve()
                    if not asset.is_relative_to(ROOT.resolve()) or sha256_file(asset) != digest:
                        st.warning('The cadence comparison is hidden because its model or code changed.')
                        return
            for row in result['rows']:
                clip = next(c for c in manifest['clips'] if c['id'] == row['id'])
                if sha256_file(ROOT/clip['path']) != row['source_sha256']:
                    st.warning('The cadence comparison is hidden because source video bytes changed.')
                    return
            st.info('Every third frame is the upstream extraction script default. The checkpoint training cadence is unconfirmed. Both experiments retain the same per-person tracking, pose gates and alert thresholds; live settings are unchanged.')
            table = [{'Video': r['id'], 'Sampling': VARIANTS[r['variant']],
                      'Actual FPS': round(r['sampling_fps'], 3),
                      'Offline samples/s': round(r['sampled_frames']/r['processing_seconds'], 2),
                      'Longest pose run': r['maximum_reliable_pose_run'],
                      'Scored person windows': r['scored_person_windows'],
                      'Highest fighting score': r['maximum_class_scores']['fighting'],
                      'Fight candidates': r['candidate_counts']['fight'],
                      'Fall candidates (reference unknown)': r['candidate_counts']['fall']}
                     for r in result['rows']]
            st.dataframe(pd.DataFrame(table), hide_index=True, width='stretch')
            st.caption('Class scores are uncalibrated. These reused development videos have no actor/time-specific fight references or fall labels, so this table does not establish accuracy or identify which actor is fighting.')
            st.caption('Actual FPS is the source-video sampling cadence. Offline samples/s includes decoding and inference wall time; the faster schedule is not a claim that a live camera can sustain that rate.')
            st.caption('Sampling changes the whole tracked-human branch. Tracking uses an observation-based buffer, so this comparison includes tracking effects. Throughput is an offline run measurement, not a live performance benchmark.')
            identifier = st.selectbox('Sampling comparison video',
                                      list(dict.fromkeys(r['id'] for r in result['rows'])),
                                      key='teammate_cadence_video')
            selected = [r for r in result['rows'] if r['id'] == identifier]
            traces = [pd.Series({s['time_seconds']: max((p['frames'] for p in s['people']), default=0)
                                 for s in r['samples']}, name=VARIANTS[r['variant']]) for r in selected]
            history = pd.concat(traces, axis=1).sort_index()
            history.index.name = 'Video seconds'
            history['Required pose history'] = 30
            st.line_chart(history)
            gates = [{'Sampling': VARIANTS[r['variant']], 'Pose gate': reason.replace('_', ' '), 'Rows': count}
                     for r in selected for reason, count in r['pose_gate_counts'].items()]
            st.dataframe(pd.DataFrame(gates), hide_index=True, width='stretch')
            st.caption('One first-failed gate per raw pose row. Low-person-score counts include unused MoveNet slots, so these are not percentages of detected people.')
            resets = [{'Sampling': VARIANTS[r['variant']], 'Reset reason': reason.replace('_', ' '), 'Histories': count}
                      for r in selected for reason, count in r['history_reset_counts'].items()]
            if resets:
                st.dataframe(pd.DataFrame(resets), hide_index=True, width='stretch')
            scored = [{'Sampling': VARIANTS[r['variant']], 'Video seconds': s['time_seconds'],
                       'Person': p['track_id'], 'Window seconds': p['window_seconds'], **p['scores']}
                      for r in selected for s in r['samples'] for p in s['people'] if p.get('scores')]
            if scored:
                st.dataframe(pd.DataFrame(scored), hide_index=True, width='stretch')
            st.caption('The training scripts omit failed poses and do not enforce identity/gap continuity between retained rows. This experiment does not copy that behaviour or lower the 0.8 alert threshold.')
            st.code('.\\scripts\\run_teammate_cadence_check.ps1', language='powershell')
        except (ValueError, OSError, KeyError, TypeError, StopIteration) as error:
            st.warning(f'Cadence comparison could not be displayed: {error}')

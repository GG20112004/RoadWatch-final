"""Bounded offline person-crop experiment; no camera or live setting controls."""
import json

import pandas as pd
import streamlit as st

from shared.evaluation import ROOT, manifest_hash
from shared.incidents import sha256_file

NAMES = {'full-frame': 'Full image poses', 'person-crops': 'Enlarged person crops'}


def render_real_pose_parity(parent_digest):
    path = ROOT/'storage/teammate_evaluation/real-pose-parity.json'
    if not path.is_file():
        st.caption('Original-model agreement on real cached poses has not been checked yet.')
        return
    parity = json.loads(path.read_text(encoding='utf-8'))
    if parity['parent_crop_sha256'] != parent_digest:
        st.warning('Original-model agreement is hidden because its crop result changed.')
        return
    assets = {**parity['model_file_hashes'], **parity['code_sha256'],
              parity['numeric_cache']['path']: parity['numeric_cache']['sha256']}
    for name, digest in assets.items():
        asset = (ROOT/name).resolve()
        if not asset.is_relative_to(ROOT.resolve()) or sha256_file(asset) != digest:
            st.warning('Original-model agreement is hidden because its checked assets changed.')
            return
    difference = max(c['maximum_score_difference'] for c in parity['cases'])
    st.success(f"Python and original TensorFlow.js scores agree on {len(parity['cases'])} real cached pose windows "
               f"(largest difference {difference:.2g}). Training/browser normalization also agrees within the recorded tolerances.")
    st.caption('This checks model translation on selected windows. It does not verify the checkpoint training data, reproduce the reported 80%, or establish general accuracy. The weak class separation on these inputs still needs investigation.')


def render_person_crop_comparison(manifest):
    with st.expander('Offline person crops — pose quality comparison'):
        path = ROOT/'storage/teammate_evaluation/crop-comparison.json'
        if not path.is_file():
            st.caption('No person-crop comparison is saved yet.')
            st.code('.\\scripts\\run_teammate_crop_check.ps1', language='powershell')
            return
        try:
            result = json.loads(path.read_text(encoding='utf-8'))
            if (result['manifest_sha256'] != manifest_hash(manifest) or
                    result['parent_cadence_sha256'] != sha256_file(ROOT/'storage/teammate_evaluation/cadence-comparison.json')):
                st.warning('The crop comparison is hidden because its reviews or parent comparison changed.')
                return
            assets = {**result['model_file_hashes'], **result['code_sha256'],
                      result['numeric_cache']['path']: result['numeric_cache']['sha256']}
            for name, digest in assets.items():
                asset = (ROOT/name).resolve()
                if not asset.is_relative_to(ROOT.resolve()) or sha256_file(asset) != digest:
                    st.warning('The crop comparison is hidden because model, code or numeric-cache bytes changed.')
                    return
            for row in result['rows']:
                clip = next(c for c in manifest['clips'] if c['id'] == row['clip_id'])
                if sha256_file(ROOT/clip['path']) != row['source_sha256']:
                    st.warning('The crop comparison is hidden because source-video bytes changed.')
                    return
            st.info('Offline experiment: same tracked IDs and times, unchanged 0.8 score gate. Crop joints are restored to original image coordinates. Live camera inputs and settings are unchanged.')
            table = [{'Interval': r['interval_id'], 'Pose input': NAMES[r['variant']],
                      'Source seconds': f"{r['first_frame']/r['source_fps']:.2f}–{r['end_frame_exclusive']/r['source_fps']:.2f}",
                      'Sampled FPS': round(r['sampling_fps'], 3), 'Longest pose run': r['maximum_reliable_pose_run'],
                      'Accepted person observations': r['accepted_person_observations'],
                      'Scored person windows': r['scored_person_windows'],
                      'Top-class counts': str(r['top_class_window_counts']),
                      'Highest fighting score': r['maximum_class_scores']['fighting'],
                      'Fight candidates': r['candidate_counts']['fight'], 'Fall candidates': r['candidate_counts']['fall']}
                     for r in result['rows']]
            st.dataframe(pd.DataFrame(table), hide_index=True, width='stretch')
            st.caption('The full walking clip has an existing no-fight review. The short restaurant interval was selected from earlier inspection; its actor/event labels and all fall labels are unknown. These reused intervals do not establish accuracy, and overlapping windows are not independent examples.')
            walking = next(r for r in result['rows'] if r['interval_id'] == 'walking-full' and r['variant'] == 'person-crops')
            if walking['top_class_window_counts'].get('fighting', 0):
                st.warning(f"On the reviewed no-fight walking clip, fighting is the highest class in {walking['top_class_window_counts']['fighting']} cropped windows. "
                           'Scores stay below the alert gate; a quiet alarm does not mean the model correctly classified normal activity. Threshold lowering needs labelled validation.')
            render_real_pose_parity(sha256_file(path))
            selected_id = st.selectbox('Person-crop comparison interval',
                                       list(dict.fromkeys(r['interval_id'] for r in result['rows'])),
                                       key='teammate_crop_interval')
            selected = [r for r in result['rows'] if r['interval_id'] == selected_id]
            traces = [pd.Series({s['time_seconds']: max((p['frames'] for p in s['people']), default=0)
                                 for s in r['samples']}, name=NAMES[r['variant']]) for r in selected]
            history = pd.concat(traces, axis=1).sort_index()
            history.index.name = 'Original source seconds'
            history['Required pose history'] = 30
            st.line_chart(history)
            resets = [{'Pose input': NAMES[r['variant']], 'Reset reason': reason.replace('_', ' '), 'Histories': count}
                      for r in selected for reason, count in r['history_reset_counts'].items()]
            if resets:
                st.dataframe(pd.DataFrame(resets), hide_index=True, width='stretch')
            scored = [{'Pose input': NAMES[r['variant']], 'Source seconds': s['time_seconds'],
                       'Person': p['track_id'], 'Window seconds': p['window_seconds'], **p['scores']}
                      for r in selected for s in r['samples'] for p in s['people'] if p.get('scores')]
            if scored:
                st.dataframe(pd.DataFrame(scored), hide_index=True, width='stretch')
            st.caption('Up to six person crops per sampled frame; tiny targets remain unavailable. Near-identical pose proposals assigned to different IDs are rejected rather than merged. Cropping cannot recover hidden joints or prove identity continuity. Numeric poses are cached for offline reuse; source/crop pixels are not saved.')
            st.code('.\\scripts\\run_teammate_crop_check.ps1', language='powershell')
        except (ValueError, OSError, KeyError, TypeError, StopIteration) as error:
            st.warning(f'Crop comparison could not be displayed: {error}')

"""Coverage-aware results for the optional teammate human branch."""
import json

import pandas as pd
import streamlit as st

from shared.evaluation import ROOT,load_manifest,manifest_hash
from shared.incidents import sha256_file


def render_teammate_evaluation():
    st.subheader('Teammate fall and fight video checks')
    st.caption('Current cadence evaluation · optional pose CNN–LSTM branch · fixed thresholds · separate from the existing fight detector')
    path = ROOT/'storage/teammate_evaluation/latest.json'
    if not path.is_file():
        st.info('No labelled-video result is saved for this branch yet.')
        st.code('.\\scripts\\run_teammate_evaluation.ps1',language='powershell')
        return
    try:
        result = json.loads(path.read_text(encoding='utf-8'))
        manifest = load_manifest()
        if (manifest_hash(manifest)!=result['manifest_sha256'] or
                any(sha256_file(ROOT/c['path'])!=c['source_sha256'] for c in manifest['clips'])):
            st.warning('Saved teammate results are hidden because the review list or source bytes changed.')
            return
        for collection in ('model_file_hashes','code_sha256'):
            for name,digest in result[collection].items():
                asset = (ROOT/name).resolve()
                if not asset.is_relative_to(ROOT.resolve()) or sha256_file(asset)!=digest:
                    st.warning('Saved teammate results are hidden because model assets or evaluation code changed.')
                    return
        summary = result['operational_summary']
        st.warning(f"Current cadence — reviewed fight positives without an alert: {summary['fight_positives_without_candidate']}/{summary['reviewed_fight_positives']}. "
                   f"Videos without usable scoring: {summary['videos_without_usable_decision']}. Unavailable analysis is not a correctly quiet negative.")
        st.info('The reported 80% has not been independently reproduced. Fall labels are unknown in these four inputs, so fall accuracy is not measured.')
        st.dataframe(pd.DataFrame([{'Video':r['id'],'Status':r['status'],
                                   'Fight reference':r['labels']['fight'],
                                   'Fight decision':('Unavailable' if r['predictions']['fight'] is None else
                                                     'Candidate' if r['predictions']['fight'] else 'No candidate'),
                                   'Longest reliable pose run':r.get('maximum_reliable_pose_run'),
                                   'Scored person windows':r.get('scored_person_windows'),
                                   'Fall candidates':r.get('candidate_counts',{}).get('fall'),
                                   'Sampled FPS':round(r['sampling_fps'],3) if r.get('sampling_fps') else None,
                                   'Error':r.get('error','')}
                                  for r in result['clips']]),hide_index=True,width='stretch')
        st.caption('Four previously reviewed development inputs; the positive is a source demo, not an independent held-out test. This measures the whole input/tracking/pose/classifier path, not the classifier alone.')
        identifier = st.selectbox('Teammate evaluation video',[r['id'] for r in result['clips']],key='teammate_eval_video')
        selected = next(r for r in result['clips'] if r['id']==identifier)
        if selected['status']=='complete':
            if st.checkbox('Show saved video for teammate review',key='teammate_eval_preview'):
                clip = next(c for c in manifest['clips'] if c['id']==identifier)
                st.video(str(ROOT/clip['path']))
            history = [{'Video seconds':s['time_seconds'],
                        'Longest current pose history':max((p['frames'] for p in s['people']),default=0),
                        'Required pose history':30} for s in selected['samples']]
            st.line_chart(pd.DataFrame(history).set_index('Video seconds'))
            scored = [{'Video seconds':s['time_seconds'],'Person':p['track_id'],
                       'Window duration (s)':p['window_seconds'],**p['scores']}
                      for s in selected['samples'] for p in s['people'] if p.get('scores')]
            if scored:
                st.dataframe(pd.DataFrame(scored),hide_index=True,width='stretch')
            else:
                st.caption('No 30-pose classifier window formed on this video.')
        st.caption('Threshold 0.8, margin 0.1 and two overlapping 30-pose windows are unchanged. Actual window duration is reported; the checkpoint training cadence remains unconfirmed. No camera, sound, dispatch or production incident write was invoked.')
        from dashboard.teammate_cadence_panel import render_cadence_comparison
        render_cadence_comparison(manifest)
        from dashboard.teammate_crop_panel import render_person_crop_comparison
        render_person_crop_comparison(manifest)
        from dashboard.fight_branch_panel import render_fight_branches
        render_fight_branches(manifest)
        from dashboard.fight_workflow_panel import render_fight_workflow
        render_fight_workflow(manifest)
        from dashboard.urfall_panel import render_urfall
        render_urfall()
        from dashboard.additional_fall_panel import render_additional_falls
        render_additional_falls()
        from dashboard.floor_control_panel import render_floor_controls
        render_floor_controls()
        from dashboard.fall_workflow_panel import render_fall_workflow
        render_fall_workflow()
        st.code('.\\scripts\\run_teammate_evaluation.ps1',language='powershell')
    except (ValueError,OSError,KeyError,TypeError) as error:
        st.warning(f'Saved teammate evaluation could not be displayed: {error}')

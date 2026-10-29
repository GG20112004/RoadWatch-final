"""Explicit coverage and errors for the small academic fall diagnostic."""
import json

import pandas as pd
import streamlit as st

from shared.evaluation import ROOT
from shared.incidents import sha256_file


def verified_asset(relative,digest,directory=ROOT):
    asset = (ROOT/relative).resolve()
    if not asset.is_relative_to(directory.resolve()) or sha256_file(asset) != digest:
        raise ValueError('File changed or is outside its expected directory: '+relative)
    return asset


def render_urfall():
    with st.expander('Publisher-labelled falls — four-sequence offline check'):
        path = ROOT/'storage/teammate_evaluation/urfall.json'
        if not path.is_file():
            st.info('No publisher-labelled fall diagnostic is saved yet.')
            st.code('.\\scripts\\run_fall_evaluation.ps1',language='powershell')
            return
        try:
            result = json.loads(path.read_text(encoding='utf-8'))
            directory = ROOT/'data/evaluation/urfall'
            manifest_path = verified_asset(result['manifest_path'],result['manifest_sha256'],directory)
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            for relative,digest in manifest['file_sha256'].items():
                verified_asset(relative,digest,directory)
            for collection in ('model_file_hashes','code_sha256'):
                for relative,digest in result[collection].items():
                    verified_asset(relative,digest)
            if any(result[key] for key in ('training_performed','live_models_modified','camera_started',
                                          'production_database_modified','browser_sound_played')) or result['external_alerts'] != 'disabled':
                raise ValueError('Offline diagnostic scope differs.')
            st.info('Four short staged indoor research sequences: two falls and two daily activities. '
                    'Final checkpoint weights and live settings are unchanged. These do not establish performance on roads or streets.')
            st.markdown('[Official UR Fall Detection source and academic license](https://fenix.ur.edu.pl/~mkepski/ds/uf.html)')
            policy = st.radio('Fall diagnostic sampling',result['parameters']['policies'],horizontal=True,
                              key='urfall_policy',format_func=lambda p:'Current target rate' if p=='current-3.2fps' else 'Every third frame — offline experiment')
            rows = [r for r in result['clips'] if r['policy']==policy]
            summary = result['summary_by_policy'][policy]
            st.warning(f"Fall sequences without a candidate: {summary['fall_sequences_without_candidate']}/{summary['publisher_fall_sequences']}. "
                       f"Daily activities with a fall warning: {summary['adl_sequences_with_fall_candidate']}/{summary['publisher_adl_sequences']}. "
                       f"Unavailable decisions: {summary['sequences_without_usable_decision']}/4.")
            st.caption('Unavailable daily activities are not counted as correct negatives. Short clips need 30 reliable poses plus a second score window; missing or ambiguous poses clear the history. Faster sampling is not installed in live cameras.')
            st.dataframe(pd.DataFrame([{'Sequence':r['id'],
                'Published fall reference':r['fall_reference'],
                'Fall decision':'Unavailable' if r['fall_prediction'] is None else 'Candidate' if r['fall_prediction'] else 'No candidate',
                'Reliable pose run':r['maximum_reliable_pose_run'],
                'Scored windows':r['scored_person_windows'],
                'Highest fall score':r['maximum_class_scores']['fall'],
                'Fall candidates':r['candidate_counts']['fall'],
                'Decoded / sampled frames':f"{r['decoded_frames']} / {r['sampled_frames']}"} for r in rows]),hide_index=True,width='stretch')
            identifier = st.selectbox('Publisher fall diagnostic sequence',[r['id'] for r in rows],key='urfall_sequence')
            selected = next(r for r in rows if r['id']==identifier)
            clip = next(c for c in manifest['clips'] if c['id']==identifier)
            if clip['source_sha256'] != selected['source_sha256']:
                raise ValueError('Source sequence differs between report and manifest.')
            if st.checkbox('Show the academic research video',key='urfall_preview'):
                preview = verified_asset(clip['preview_path'],clip['preview_sha256'],directory)
                st.video(str(preview))
                st.caption('Derived H.264 viewing copy of the downloaded research input. Inference uses original lossless PNGs and exact source timestamps. This scene is not incident evidence.')
            history = pd.DataFrame([{'Source seconds':s['time_seconds'],
                'Current reliable poses':max((p['frames'] for p in s['people']),default=0),
                'Required poses':30} for s in selected['samples']]).set_index('Source seconds')
            st.line_chart(history)
            scored = [{'Source seconds':s['time_seconds'],'Person':p['track_id'],
                       'Window duration (s)':p['window_seconds'],**p['scores']}
                      for s in selected['samples'] for p in s['people'] if p.get('scores')]
            if scored:
                st.dataframe(pd.DataFrame(scored),hide_index=True,width='stretch')
            else:
                st.caption('This sequence produced no complete scored person window at the selected rate.')
            st.dataframe(pd.DataFrame([{'First failed pose gate':key,'Observations':value}
                                      for key,value in selected['pose_gate_counts'].items()]),hide_index=True,width='stretch')
            st.caption('Publisher fall-versus-daily-activity labels are used. Depth posture annotations provide context, not verified RGB onset times. Fighting labels, training overlap and subject independence are unknown. No sound, dispatch or main incident record was produced.')
            from dashboard.fall_rule_panel import render_pose_fall_comparison
            render_pose_fall_comparison(policy,identifier)
            st.code('.\\scripts\\run_fall_evaluation.ps1',language='powershell')
        except (ValueError,OSError,KeyError,TypeError) as error:
            st.warning(f'Publisher fall diagnostic is hidden because a saved input, artifact or code fingerprint changed: {error}')

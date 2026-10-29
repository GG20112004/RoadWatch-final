"""Attribute saved fight decisions to the two independent existing model branches."""
import json

import pandas as pd
import streamlit as st

from shared.evaluation import ROOT, manifest_hash
from shared.incidents import sha256_file


def decision_label(value):
    return 'Unavailable' if value is None else 'Candidate' if value else 'No candidate'


def render_fight_branches(manifest):
    with st.expander('Final checkpoint and existing fight detector — saved results'):
        path = ROOT/'storage/teammate_evaluation/fight-branch-comparison.json'
        if not path.is_file():
            st.caption('No aligned branch comparison is saved yet.')
            st.code('.\\scripts\\run_fight_branch_comparison.ps1', language='powershell')
            return
        try:
            result = json.loads(path.read_text(encoding='utf-8'))
            if result['manifest_sha256'] != manifest_hash(manifest):
                st.warning('Fight-branch comparison is hidden because the source reviews changed.')
                return
            for collection in ('input_sha256', 'code_sha256', 'model_file_hashes'):
                for name, digest in result[collection].items():
                    asset = (ROOT/name).resolve()
                    if not asset.is_relative_to(ROOT.resolve()) or sha256_file(asset) != digest:
                        st.warning('Fight-branch comparison is hidden because its reports, code or model bytes changed.')
                        return
            for row in result['rows']:
                clip = next(c for c in manifest['clips'] if c['id'] == row['id'])
                if sha256_file(ROOT/clip['path']) != row['source_sha256']:
                    st.warning('Fight-branch comparison is hidden because source-video bytes changed.')
                    return
            st.info('Your teammate checkpoint is confirmed final and retained unchanged. Its reported 80% is teammate provenance; the matching class-wise benchmark report is still needed for verification.')
            st.dataframe(pd.DataFrame([{'Video': r['id'], 'Fight reference': r['fight_reference'],
                                       'Existing fight detector': decision_label(r['detector_candidate']),
                                       'Teammate pose model': decision_label(r['teammate_candidate']),
                                       'Candidate comes from': ', '.join(r['candidate_contributors']) or 'No branch candidate',
                                       'Existing detector peak': r['detector_maximum_score'],
                                       'First detector confirmation (s)': r['detector_first_confirmation_seconds']}
                                      for r in result['rows']]), hide_index=True, width='stretch')
            st.caption('Four reused development videos, including one source-demo compilation. This replays stored numeric decisions; it is not a fresh inference run or independent accuracy benchmark. Missing pose windows remain unavailable and do not veto the separate detector.')
            identifier = st.selectbox('Fight-branch comparison video', [r['id'] for r in result['rows']],
                                      key='fight_branch_video')
            selected = next(r for r in result['rows'] if r['id'] == identifier)
            st.line_chart(pd.DataFrame(selected['timeline']).set_index('source_seconds'))
            st.caption('Both are uncalibrated model scores. They are shown separately and are not averaged into a probability. Blank pose points mean no scored person window. A clip-positive label does not identify the actor or validate a particular alert instant.')
            st.caption('Existing detector: two adjacent scores >0.8. Pose branch: top fight/fall score >=0.8, class margin >=0.1, two overlapping 30-pose windows. The existing alert policies are unchanged.')
            st.code('.\\scripts\\run_fight_branch_comparison.ps1', language='powershell')
        except (ValueError, OSError, KeyError, TypeError, StopIteration) as error:
            st.warning(f'Fight-branch comparison could not be displayed: {error}')

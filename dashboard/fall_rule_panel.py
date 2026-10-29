"""Read-only development comparison of numeric pose fall rules."""
import json

import pandas as pd
import streamlit as st

from shared.evaluation import ROOT
from shared.incidents import sha256_file


def render_pose_fall_comparison(policy,identifier):
    st.subheader('Pose-rule experiment — torso-scaled hip drop')
    path = ROOT/'storage/teammate_evaluation/pose-fall-comparison.json'
    if not path.is_file():
        st.info('No offline pose-rule comparison is saved yet.')
        return
    try:
        result = json.loads(path.read_text(encoding='utf-8'))
        baseline_path = ROOT/'storage/teammate_evaluation/pose-fall-rule.json'
        if sha256_file(baseline_path)!=result['baseline_report_sha256']:
            raise ValueError('Numeric pose cache changed.')
        baseline = json.loads(baseline_path.read_text(encoding='utf-8'))
        if (sha256_file(ROOT/'data/evaluation/urfall/manifest.json')!=result['manifest_sha256']
                or baseline['manifest_sha256']!=result['manifest_sha256']):
            raise ValueError('Source manifest differs.')
        for collection in (result['code_sha256'],baseline['code_sha256'],baseline['model_file_hashes']):
            for name,digest in collection.items():
                asset = (ROOT/name).resolve()
                if not asset.is_relative_to(ROOT.resolve()) or sha256_file(asset)!=digest:
                    raise ValueError('Pose model or rule code changed.')
        if result['live_settings_modified'] or result['checkpoint_modified'] or result['external_alerts']!='disabled' or not result['baseline_reproduced']:
            raise ValueError('Offline scope or baseline reproduction differs.')
        st.info('Offline experiment only: measure hip drop relative to torso length rather than the full person box. '
                'This increases sensitivity. Two reliable horizontal observations, gap resets and person-session IDs are retained. '
                'Your friend’s final weights and live camera settings are unchanged.')
        st.dataframe(pd.DataFrame([{'Sequence':r['id'],
            'Sampling':'Current target rate' if r['policy']=='current-3.2fps' else 'Every third frame — offline',
            'Published fall reference':r['fall_reference'],
            'Existing pose-rule candidate':bool(r['events']['baseline']),
            'Torso experiment candidate':bool(r['events']['torso_experiment']),
            'Experimental confirmation (s)':r['events']['torso_experiment'][0]['end'] if r['events']['torso_experiment'] else None,
            'Samples without usable pose':r['no_usable_pose_samples']} for r in result['clips']]),hide_index=True,width='stretch')
        st.caption('The faster offline experiment catches both reused falls and stays quiet on the two crouching controls; both rules still miss the falls at the current rate. '
                   'These examples motivated the change, so 2/2 is not independent validation or a general accuracy percentage.')
        row = next(r for r in result['clips'] if r['id']==identifier and r['policy']==policy)
        st.line_chart(pd.DataFrame(row['trace']).rename(columns={'time_seconds':'Source seconds',
            'baseline_horizontal_run':'Existing rule confirmation run',
            'experimental_horizontal_run':'Torso experiment confirmation run'}).set_index('Source seconds'))
        st.caption('Selected sequence/rate above controls this chart. The number is a confirmation run, not risk probability. '
                   'Normal lying, bending, exercise, occlusion and crowded identity controls remain needed. No camera, sound or main-queue incident was created.')
    except (ValueError,OSError,KeyError,TypeError,StopIteration) as error:
        st.warning(f'Pose-rule comparison is hidden because a cached source, model or code fingerprint changed: {error}')

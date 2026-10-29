"""Read-only floor controls and explicit clipping-dependent missed-fall diagnosis."""
import json
import pandas as pd
import streamlit as st
from shared.evaluation import ROOT
from shared.incidents import sha256_file


def verify(relative,digest,directory=ROOT):
    asset=(ROOT/relative).resolve()
    if not asset.is_relative_to(directory.resolve()) or sha256_file(asset)!=digest:
        raise ValueError('Cached source/model/code changed: '+relative)
    return asset


def render_floor_controls():
    with st.expander('Missed fall diagnosis and normal floor-activity controls'):
        path=ROOT/'storage/teammate_evaluation/floor-controls.json'
        if not path.is_file():
            st.info('No saved floor-control check yet.')
            return
        try:
            result=json.loads(path.read_text(encoding='utf-8'))
            directory=ROOT/'data/evaluation/urfall-floor-controls'
            manifest=json.loads(verify(result['manifest_path'],result['manifest_sha256'],directory).read_text(encoding='utf-8'))
            frozen=json.loads(verify(result['frozen_plan_path'],result['frozen_plan_sha256'],directory).read_text(encoding='utf-8'))
            verify(result['numeric_cache_path'],result['numeric_cache_sha256'],ROOT/'storage/teammate_evaluation/additional-falls')
            for collection in (manifest['file_sha256'],result['model_file_hashes'],result['code_sha256'],
                               result['diagnostic_dependencies'],frozen['rule_sha256']):
                for name,digest in collection.items(): verify(name,digest)
            if (result['parameters']!=frozen['parameters'] or not result['baseline_reproduced']
                    or any(result[k] for k in ('live_settings_modified','checkpoint_modified','training_performed',
                                               'camera_started','production_database_modified'))
                    or result['external_alerts']!='disabled'):
                raise ValueError('Frozen offline scope differs.')
            st.info('Two new publisher-normal floor-activity recordings, at frozen rule settings. '
                    'The torso rule and both box-collapse hypotheses remain offline; final teammate weights are unchanged.')
            diagnostic=result['missed_fall_diagnostic']
            loose=diagnostic['events']['box_loose']
            if loose:
                st.warning(f"The missed development fall gets a loose box-collapse warning at {loose[0]['end']:.3f}s, "
                           'but its anchor box touches the image border. The version rejecting clipped anchors raises no warning. '
                           'This does not establish a reliable fix.')
                st.dataframe(pd.DataFrame(loose),hide_index=True,width='stretch')
            policy=st.radio('Floor-control sampling',result['parameters']['sampling'],horizontal=True,
                           key='floor_control_policy',format_func=lambda p:'Current target rate' if p=='current-3.2fps' else 'Every third frame — offline')
            rows=[r for r in result['clips'] if r['policy']==policy]
            st.dataframe(pd.DataFrame([{'Normal floor sequence':r['id'],
                'Existing rule warnings':len(r['events']['baseline']),
                'Torso rule warnings':len(r['events']['torso_experiment']),
                'Loose box warnings':len(r['events']['box_loose']),
                'Border-guarded box warnings':len(r['events']['box_border_guard']),
                'Depth lying-reference samples':r['reference_coverage']['depth_lying_reference_samples'],
                'With usable pose':r['reference_coverage']['depth_lying_reference_samples_with_usable_pose']}
                for r in rows]),hide_index=True,width='stretch')
            st.warning('Both normal floor recordings stay quiet, but lying-pose coverage is sparse. '
                       'The first has no usable lying-reference poses. Quiet output is not a passed normal-classification check.')
            st.caption('Depth posture frames provide source context, not independently verified RGB onset/posture labels. '
                       'The two controls alone do not establish floor-activity false-alarm performance.')
            identifier=st.selectbox('Normal floor-control sequence',[r['id'] for r in rows],key='floor_control_sequence')
            row=next(r for r in rows if r['id']==identifier)
            clip=next(c for c in manifest['clips'] if c['id']==identifier)
            if row['source_sha256']!=clip['source_sha256']:raise ValueError('Source identity differs.')
            if st.checkbox('Show normal floor research video',key='floor_control_preview'):
                st.video(str(verify(clip['preview_path'],clip['preview_sha256'],directory)))
            st.line_chart(pd.DataFrame(row['trace']).rename(columns={'time_seconds':'Source seconds',
                'baseline_horizontal_run':'Existing pose run','experimental_horizontal_run':'Torso experiment run'}).set_index('Source seconds'))
            st.caption('Research inputs and private incident evidence are separate. No source scene is saved as evidence, '
                       'and no camera, sound, external request or main-queue incident was produced.')
            st.code('.\\scripts\\run_floor_control_check.ps1 -SkipPreparation',language='powershell')
        except (ValueError,OSError,KeyError,TypeError,StopIteration) as error:
            st.warning(f'Floor-control results are hidden because source, model, rule or numeric-cache fingerprints differ: {error}')

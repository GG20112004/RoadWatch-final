"""Additional source checks with frozen parameters and visible missed falls."""
import json

import pandas as pd
import streamlit as st

from shared.evaluation import ROOT
from shared.incidents import sha256_file


def verify(relative,digest,directory=ROOT):
    asset=(ROOT/relative).resolve()
    if not asset.is_relative_to(directory.resolve()) or sha256_file(asset)!=digest:
        raise ValueError('Saved input/artifact changed: '+relative)
    return asset


def render_additional_falls():
    with st.expander('Additional fall and normal-lying recordings — frozen rule check'):
        path=ROOT/'storage/teammate_evaluation/additional-falls.json'
        if not path.is_file():
            st.info('No additional frozen-rule result is saved yet.')
            return
        try:
            result=json.loads(path.read_text(encoding='utf-8'))
            directory=ROOT/'data/evaluation/urfall-additional'
            manifest=json.loads(verify(result['manifest_path'],result['manifest_sha256'],directory).read_text(encoding='utf-8'))
            frozen=json.loads(verify(result['frozen_plan_path'],result['frozen_plan_sha256'],directory).read_text(encoding='utf-8'))
            verify(result['numeric_cache_path'],result['numeric_cache_sha256'],ROOT/'storage/teammate_evaluation/additional-falls')
            for collection in (manifest['file_sha256'],result['model_file_hashes'],result['code_sha256'],frozen['rule_sha256']):
                for relative,digest in collection.items(): verify(relative,digest)
            if (result['parameters']!=frozen['parameters'] or not result['baseline_reproduced']
                    or any(result[k] for k in ('live_settings_modified','checkpoint_modified','training_performed',
                                               'camera_started','production_database_modified'))
                    or result['external_alerts']!='disabled'):
                raise ValueError('Frozen/offline scope differs.')
            st.info('Two additional falls and two publisher daily-activity sequences containing lying on a bed. '
                    'Rule settings were frozen before download/inference. Same indoor dataset; participant and training independence remain unknown.')
            st.caption('Pose rules only. The final teammate CNN–LSTM remains unchanged and is not evaluated by this additional check. Original four-sequence results are preserved.')
            policy=st.radio('Additional fall check sampling',result['parameters']['sampling'],horizontal=True,
                           key='additional_fall_policy',format_func=lambda p:'Current target rate' if p=='current-3.2fps' else 'Every third frame — offline')
            summary=result['summary'][policy]['torso_experiment']
            st.warning(f"Frozen torso experiment: {summary['falls_with_candidate']}/{summary['fall_sequences']} additional falls warned; "
                       f"{summary['falls_without_candidate']} missed. Daily-activity warnings: {summary['daily_activity_warnings']}/{summary['daily_activity_sequences']}.")
            rows=[r for r in result['clips'] if r['policy']==policy]
            st.dataframe(pd.DataFrame([{'Sequence':r['id'],'Publisher fall reference':r['fall_reference'],
                'Existing rule warning':bool(r['events']['baseline']),
                'Frozen torso warning':bool(r['events']['torso_experiment']),
                'Confirmation (s)':r['events']['torso_experiment'][0]['end'] if r['events']['torso_experiment'] else None,
                'Usable pose observations':r['usable_person_observations'],
                'Depth lying-reference samples':r['reference_coverage']['depth_lying_reference_samples'],
                'With usable pose':r['reference_coverage']['depth_lying_reference_samples_with_usable_pose']}
                for r in rows]),hide_index=True,width='stretch')
            st.caption('Depth lying references provide source context, not verified RGB posture or fall-onset times. '
                       'Quiet output with missing poses is not reliable normal classification. These counts are not a general accuracy percentage.')
            identifier=st.selectbox('Additional fall/control sequence',[r['id'] for r in rows],key='additional_fall_sequence')
            row=next(r for r in rows if r['id']==identifier)
            clip=next(c for c in manifest['clips'] if c['id']==identifier)
            if row['source_sha256']!=clip['source_sha256']: raise ValueError('Source identity differs.')
            if clip['labels']['fall'] and not row['events']['torso_experiment']:
                st.warning('Publisher-labelled fall missed by both pose rules. No confirmed warning is available for this sequence.')
            if st.checkbox('Show additional research video',key='additional_fall_preview'):
                st.video(str(verify(clip['preview_path'],clip['preview_sha256'],directory)))
                st.caption('Offline research viewing copy; not scene pixels saved as incident evidence.')
            st.line_chart(pd.DataFrame(row['trace']).rename(columns={'time_seconds':'Source seconds',
                'baseline_horizontal_run':'Existing rule run','experimental_horizontal_run':'Frozen torso run'}).set_index('Source seconds'))
            st.caption('No live rule/camera rate was changed and no sound, dispatch, blockchain entry or main-queue incident was produced. '
                       'Further floor-lying, exercise, bending, occlusion and crowded identity controls remain needed before live use.')
            st.code('.\\scripts\\run_additional_fall_check.ps1 -SkipPreparation',language='powershell')
        except (ValueError,OSError,KeyError,TypeError,StopIteration) as error:
            st.warning(f'Additional frozen fall results are hidden because source, rule, model or numeric-cache fingerprints differ: {error}')

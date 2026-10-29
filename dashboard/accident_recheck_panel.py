"""Lazy view of fixed-policy, same-frame accident detector development results."""
import json
import pandas as pd
import streamlit as st

from shared.evaluation import ROOT,load_manifest,manifest_hash
from shared.incidents import sha256_file

DIRECTORY=ROOT/'storage/evaluation/accident-recheck'
OUTPUT=DIRECTORY/'latest.json'


def render_accident_recheck():
    with st.expander('Accident detectors — fixed-policy development comparison',
                     key='accident_recheck_expander',on_change='rerun') as panel:
        if not panel.open:
            st.caption('Expand to verify and compare the existing detector and the offline alternative on all reviewed accident clips.')
            return
        if not OUTPUT.is_file():
            st.info('No full reviewed-set paired accident check is saved yet.')
            st.code('.\\scripts\\run_accident_recheck.ps1',language='powershell')
            return
        try:
            result=json.loads(OUTPUT.read_text(encoding='utf-8'))
            run_root=(ROOT/result['run_root']).resolve()
            if not run_root.is_relative_to(DIRECTORY.resolve()):raise ValueError('Run path escaped its comparison directory.')
            for name,digest in result['dependency_sha256'].items():
                asset=(ROOT/name).resolve()
                if not asset.is_relative_to(ROOT.resolve()) or sha256_file(asset)!=digest:
                    raise ValueError('Source, review, baseline, model or code fingerprint changed.')
            plan=(ROOT/result['plan_path']).resolve()
            if not plan.is_relative_to(run_root) or sha256_file(plan)!=result['plan_sha256']:
                raise ValueError('Pre-inference selection/parameters changed.')
            if result['manifest_sha256']!=manifest_hash(load_manifest()):raise ValueError('Review list changed.')
            if (not result['baseline_scores_and_decisions_reproduced'] or any(result[name] for name in (
                    'training_performed','live_model_replaced','checkpoint_modified','production_database_modified',
                    'source_frames_saved','camera_started','speakers_played')) or result['external_alerts']!='disabled'):
                raise ValueError('Expected offline fixed-policy scope differs.')
            st.info('Fresh paired inference on the same saved frames. Threshold ≥0.6, two consecutive samples and maximum 0.7s gap are unchanged. The alternative remains offline.')
            old,new=result['metrics']['existing'],result['metrics']['candidate']
            a,b,c=st.columns(3)
            a.metric('Existing: accident clips warned',f"{old['tp']}/{old['positive_clips']}")
            b.metric('Alternative: accident clips warned',f"{new['tp']}/{new['positive_clips']}")
            c.metric('Normal clips warned: existing / alternative',f"{old['fp']} / {new['fp']}")
            st.caption(f"{old['positive_clips']} scored accident clips and {old['negative_clips']} reviewed normal clips; {result['sampled_frames_per_model']} observations per model. "
                       'These are consumed development examples, not an independent test benchmark.')
            def percent(value):return 'Unavailable' if value is None else f'{value:.1%}'
            st.dataframe(pd.DataFrame([{'Detector':label,'TP':m['tp'],'FP':m['fp'],'TN':m['tn'],'FN':m['fn'],
                'Precision':percent(m['precision']),'Recall':percent(m['recall']),'F1':percent(m['f1']),
                'Development clip accuracy':percent(m['accuracy'])}
                for label,m in (('Existing live YOLO',old),('Offline DETR alternative',new))]),hide_index=True,width='stretch')
            st.warning(f"Always predicting accident would score {result['always_positive_baseline_accuracy']:.1%} on this imbalanced set. "
                       'A development improvement does not establish general accuracy, a 90% result or camera readiness.')
            st.write(result['decision'])
            rows=result['clips']
            st.dataframe(pd.DataFrame([{'Video':r['id'],'Accident reference':r['labels']['accident'],
                'Existing candidate':r['summaries']['existing']['prediction'],
                'Alternative candidate':r['summaries']['candidate']['prediction'],
                'Existing first confirmation (s)':r['summaries']['existing']['first_confirmation_seconds'],
                'Alternative first confirmation (s)':r['summaries']['candidate']['first_confirmation_seconds']}
                for r in rows]),hide_index=True,width='stretch')
            if result['excluded']:
                st.caption('Unscored: '+', '.join(r['id']+' — '+r['reason'] for r in result['excluded']))
            identifier=st.selectbox('Accident comparison video',[r['id'] for r in rows],key='accident_recheck_video')
            row=next(r for r in rows if r['id']==identifier)
            chart=pd.DataFrame([{'Source seconds':old_sample['video_time_seconds'],
                'Existing score':old_sample['score'],'Alternative score':new_sample['score'],'Threshold':.6}
                for old_sample,new_sample in zip(row['samples']['existing'],row['samples']['candidate'])]).set_index('Source seconds')
            st.line_chart(chart,height=240)
            st.caption('Scores across model architectures are uncalibrated and not interchangeable probabilities. A zero means no extracted accident detection above the 0.1 floor. First confirmation is source-relative, not verified accident latency.')
            if st.checkbox('Show saved accident comparison video',key='accident_recheck_preview'):
                st.video(str(ROOT/row['path']))
            st.caption(f"Complete saved-video decode: {result['decoded_frames']} frames. Baseline scores reproduce within 0.0001. "
                       'Offline timing does not measure live multi-camera FPS. No incident, audio, emergency request or model replacement was produced.')
            st.code('.\\scripts\\run_accident_recheck.ps1',language='powershell')
        except (ValueError,OSError,KeyError,TypeError,StopIteration) as error:
            st.warning(f'Paired accident results are hidden because their inputs or scope changed: {error}')

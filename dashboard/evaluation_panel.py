"""Review whole-clip labels and display explicitly scoped offline measurements."""
import json

import pandas as pd
import streamlit as st

from shared.evaluation import ROOT, MANIFEST, REPORT, load_manifest, manifest_hash, update_labels, model_file_hashes
from shared.incidents import sha256_file


def render_evaluation():
    from dashboard.traffic_evaluation_panel import render_traffic_evaluation
    from dashboard.teammate_evaluation_panel import render_teammate_evaluation
    incident_tab, traffic_tab, teammate_tab = st.tabs(
        ['Accidents and fights', 'Highway and crowd', 'Teammate falls and fights'],
        key='evaluation_view', on_change='rerun')
    with incident_tab:
        if incident_tab.open:
            render_incident_evaluation()
            from dashboard.accident_recheck_panel import render_accident_recheck
            render_accident_recheck()
    with traffic_tab:
        if traffic_tab.open:
            render_traffic_evaluation()
    with teammate_tab:
        if teammate_tab.open:
            render_teammate_evaluation()


def render_incident_evaluation():
    st.subheader('Detection evaluation')
    st.caption('Offline video checks · fixed thresholds · separate accident and fight labels')
    if not MANIFEST.is_file():
        st.info('Prepare the public starter clips in a separate terminal:')
        st.code('.\\scripts\\run_evaluation.ps1 -PrepareOnly', language='powershell')
        return
    try:
        manifest = load_manifest()
    except (ValueError, OSError, KeyError) as error:
        st.warning(f'Evaluation manifest could not be read: {error}')
        return
    st.info('This starter set is a small development check. The five public gallery clips have publisher accident labels; they are not a representative independent test set. We do not know the pretrained models’ full training data.')
    review_ids = {'traffic-review-01', 'traffic-review-02', 'fight-demo-review'}
    pending = [clip['id'] for clip in manifest['clips'] if clip['id'] in review_ids and any(value is None for value in clip['labels'].values())]
    if pending:
        st.info('Next videos to review: '+', '.join(pending)+'. Watch each entire video and assign accident and fight labels separately. Leave ambiguous labels unknown.')
    with st.expander('Review a video and its ground-truth labels', expanded=True):
        clips = {clip['id']: clip for clip in manifest['clips']}
        identifier = st.selectbox('Evaluation video', list(clips), key='evaluation_video',
            format_func=lambda key: ('Walking clip — '+('needs review' if any(value is None for value in clips[key]['labels'].values()) else 'reviewed')) if key == 'walking-review' else f"{key} · {clips[key].get('category', 'Local clip')}")
        clip = clips[identifier]
        st.write('Current label source:', clip['label_basis'] or 'Not reviewed; labels unknown')
        st.caption('The label describes whether the incident occurs anywhere in the whole video. Physical fighting does not establish road-rage intent.')
        if st.checkbox('Show original evaluation video for label review', key=f'view_evaluation_{identifier}'):
            st.video(str(ROOT/clip['path']))
            st.caption('Existing offline input video only. This does not activate a camera or create source-frame recordings.')
        choices = {'Unknown / not reviewed': None, 'No incident in this video': False, 'Incident occurs in this video': True}
        names = list(choices)
        with st.form(f'evaluation_labels_{identifier}'):
            left, right = st.columns(2)
            accident = left.selectbox('Accident ground-truth label', names, index=list(choices.values()).index(clip['labels']['accident']))
            fight = right.selectbox('Fight ground-truth label', names, index=list(choices.values()).index(clip['labels']['fight']))
            reviewer = st.text_input('Evaluation label reviewer', max_chars=80)
            confirmed = st.checkbox('I reviewed the whole video before assigning known labels')
            submitted = st.form_submit_button('Save evaluation labels')
        if submitted:
            try:
                if not confirmed:
                    raise ValueError('Review the whole video and tick the confirmation before saving labels.')
                update_labels(identifier, {'accident': choices[accident], 'fight': choices[fight]}, reviewer)
                st.success('Labels saved. Run the offline evaluation again to update its results.')
                manifest = load_manifest()
            except (ValueError, OSError) as error:
                st.error(str(error))
    st.write('**Run the models after reviewing labels**')
    st.caption('Stop active cameras first so this offline run can use the laptop’s resources. Use a separate terminal; the dashboard and blockchain can stay open.')
    st.code('.\\scripts\\run_evaluation.ps1', language='powershell')
    if not REPORT.is_file():
        st.info('No evaluation report saved yet. Unknown labels will be excluded, and accuracy requires both positive and negative examples.')
        return
    try:
        report = json.loads(REPORT.read_text(encoding='utf-8'))
        if manifest_hash(manifest) != report['manifest_sha256'] or any(sha256_file(ROOT/clip['path']) != clip['source_sha256'] for clip in manifest['clips']):
            st.warning('The video list, labels or source bytes changed after this report. Rerun evaluation; old metrics are hidden.')
            return
        if model_file_hashes() != report.get('model_file_hashes'):
            st.warning('Model weights differ from this saved run. Rerun evaluation; old metrics are hidden.')
            return
        st.caption('Saved run at '+report['run_at_utc']+' · offline sampling throughput is not live camera FPS.')
        for split, detectors in report['metrics'].items():
            if not any(result['total_clips'] for result in detectors.values()):
                continue
            st.write(f'**{split.title()} clips — preliminary measurements**')
            for kind, result in detectors.items():
                with st.container(border=True):
                    st.write(f'**{kind.title()} detector**')
                    columns = st.columns(4)
                    for column, key in zip(columns, ('accuracy', 'precision', 'recall', 'f1')):
                        value = result[key]
                        column.metric('Clip accuracy' if key == 'accuracy' else key.title(), f'{value:.1%}' if value is not None else 'Not measurable')
                    st.write(f"Scored clips: {result['evaluated_clips']}/{result['total_clips']} · excluded: {result['excluded_clips']} · original source groups: {result['original_source_groups']}")
                    st.caption(f"Positive labels: {result['positive_clips']} · negative labels: {result['negative_clips']} · {result['accuracy_status']}")
                    st.dataframe(pd.DataFrame([
                        {'Actual label': 'Incident', 'Predicted incident': result['tp'], 'Predicted no incident': result['fn']},
                        {'Actual label': 'No incident', 'Predicted incident': result['fp'], 'Predicted no incident': result['tn']}]), hide_index=True, width='stretch')
        st.write('**Per-video results**')
        def label(value):
            return 'Unknown' if value is None else 'Incident' if value else 'No incident'
        st.dataframe(pd.DataFrame([{'Video': row['id'], 'Status': row['status'],
            'Accident label': label(row['labels']['accident']), 'Accident prediction': label(row['predictions']['accident']),
            'Fight label': label(row['labels']['fight']), 'Fight prediction': label(row['predictions']['fight']),
            'Maximum accident score': round(row.get('maximum_scores',{}).get('accident') or 0, 3),
            'Offline samples/s': round(row.get('offline_sample_throughput', 0) or 0, 2), 'Error': row.get('error', '')}
            for row in report['clips']]), hide_index=True, width='stretch')
        st.caption('Unknown labels, insufficient temporal data and failed reads do not become correct negatives. These clip-level results are separate from per-camera live scores and do not measure event timing or localization.')
    except (ValueError, KeyError, TypeError, OSError) as error:
        st.warning(f'Saved evaluation report could not be displayed: {error}')

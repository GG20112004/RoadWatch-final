"""Actual pretrained video inference, separate from artificial zone demonstrations."""
import json

import pandas as pd
import streamlit as st

from dashboard.alarm_panel import alarm_component
from dashboard.anomaly_banner import render_anomaly_banner
from dashboard.live_zone_panel import render_live_zone_check
from edge.anomaly_video_check import AnomalyVideoCheck
from edge.video_zone_check import existing_videos,store_upload,MAX_BYTES,ROOT,MANIFEST
from shared.street_video_library import street_videos
from dashboard.street_video_panel import render_street_library

NAMES={'accident-gallery-05':'Road accident — T-bone (previously detected)',
    'accident-gallery-01':'Road accident — head-on','accident-gallery-02':'Road accident — rear-end',
    'accident-gallery-03':'Road accident — sideswipe','accident-gallery-04':'Road accident — single vehicle',
    'fight-demo-review':'Fight — upstream demonstration video','walking-review':'Normal walking — negative control',
    'traffic-review-01':'Normal traffic — negative control 1','traffic-review-02':'Normal traffic — negative control 2'}


def render_guided_checks():
    library,actual,demo=st.tabs(['Road / street video pairs','Actual anomaly video','Artificial zone demonstration'],key='guided_check_kind',on_change='rerun')
    with library:
        if library.open:render_street_library()
    with actual:
        if actual.open or ('anomaly_video_check' in st.session_state and not library.open):render_anomaly_video()
    with demo:
        if demo.open or 'live_zone_check' in st.session_state:render_live_zone_check()


def render_anomaly_video():
    st.subheader('Test an actual accident or fight video')
    st.info('This runs the existing accident and fight models. No artificial zone or person-presence alert is enabled.')
    st.caption('The street pairs are curated development examples. The legacy T-bone clip was previously flagged by this model. These examples test the workflow, not independent accuracy. The models still miss incidents and can raise false alerts.')
    if 'anomaly_video_check' not in st.session_state:st.session_state['anomaly_video_check']=AnomalyVideoCheck()
    check=st.session_state['anomaly_video_check']
    main=st.session_state.get('camera_hub')
    peer=st.session_state.get('live_zone_check')
    busy=any(w.thread.is_alive() for w in getattr(main,'workers',{}).values()) or bool(peer and peer.running())
    if busy:st.warning('Stop ordinary cameras or the artificial demonstration before starting this replay.')
    source=st.radio('Anomaly video input',['Existing project video','Upload MP4'],key='anomaly_video_input',horizontal=True,disabled=check.running())
    path=None
    if source=='Existing project video':
        try:
            clips=existing_videos()
            library=street_videos()
            supported={key:c for key,c in library.items() if c['anomaly'] in ('accident','fight')}
            clips.update({key:c['absolute_path'] for key,c in supported.items()})
            identifiers=sorted(clips,key=lambda key:(key!='street-fight-incident',key))
            if identifiers:
                chosen=st.selectbox('Anomaly test video',identifiers,key='anomaly_video_clip',disabled=check.running(),format_func=lambda key:(supported[key]['title']+' — '+supported[key]['role']) if key in supported else NAMES.get(key,key))
                path=clips[chosen]
                manifest=json.loads(MANIFEST.read_text(encoding='utf-8'))
                clip=supported[chosen] if chosen in supported else next(c for c in manifest['clips'] if c['id']==chosen)
                st.caption('Reference labels: '+', '.join(f"{kind}: {'unknown' if label is None else 'present' if label else 'absent'}" for kind,label in clip['labels'].items()))
                st.caption('Label basis: '+clip['label_basis'])
                if chosen=='street-fight-incident':st.warning('The saved replay of this street fight was missed: peak 0.781, below the unchanged >0.80 fight threshold. A quiet alarm does not make this clip normal.')
            else:st.warning('No project video found; use Upload MP4.')
        except (OSError,ValueError,KeyError,StopIteration):st.error('Could not read the project video list.')
    else:
        upload=st.file_uploader('Upload a video to test (MP4, up to 100 MiB and five minutes)',type=['mp4'],max_upload_size=100,key='anomaly_video_upload',disabled=check.running())
        st.caption('Source video stays locally as an offline input. Saved evidence contains numeric boxes on a blank canvas. An uploaded video has no verified incident label.')
        if upload is not None:
            try:
                if upload.size>MAX_BYTES:raise ValueError('Choose an MP4 no larger than 100 MiB.')
                path=store_upload(upload.name,upload.getbuffer())
            except (OSError,ValueError) as error:st.error(str(error))
    if path is not None:
        with st.expander('Watch the selected source video'):
            st.video(str(path))
    show=st.checkbox('Show video image during detection',value=True,key='anomaly_video_preview')
    st.write('**1. Click Sound on in the alarm below. 2. Click Start anomaly detection. 3. Silence the siren after it triggers.**')
    st.caption('Accident: score ≥ 0.60. Fight: score > 0.80. Two consecutive high samples confirm a candidate; gaps reset the run. These scores are not accuracy or incident probabilities.')
    a,b=st.columns(2)
    if a.button('Start anomaly detection',key='start_anomaly_video',type='primary',disabled=busy or check.running() or path is None):
        try:
            with st.spinner('Loading existing models for video inference…'):check.start_video(path,main,show_camera=show)
            for key in ('anomaly_video_heard','anomaly_video_silenced','anomaly_video_report'):st.session_state.pop(key,None)
            st.rerun()
        except Exception as error:st.error(str(error) if isinstance(error,ValueError) else 'Could not start the local detector. Check model and input files.')
    if b.button('Stop anomaly video',key='stop_anomaly_video',disabled=not check.running()):check.stop();st.rerun()
    for worker in check.workers.values():worker.show_camera=show
    st.session_state['anomaly_video_parent_running']=check.running()
    anomaly_results(check)


@st.fragment(run_every=1)
def anomaly_results(check):
    if not check.running() and st.session_state.get('anomaly_video_parent_running',False):
        st.session_state['anomaly_video_parent_running']=False;st.rerun(scope='app')
    st.write('**Anomaly video alarm — actual model confirmations**')
    state=alarm_component(alerts=check.alarm_alerts(),key='anomaly_video_alarm',default=None)
    if not check.workers:
        st.caption('No video is processing. Enable sound, then start detection. No camera opens.')
        return
    worker=next(iter(check.workers.values()));snapshot=worker.snapshot()
    st.write('Detection status:',snapshot['status'])
    st.caption('Results below belong to the most recent run. Input fingerprint: '+worker.digest[:16]+'…')
    a,b,c=st.columns(3)
    a.metric('Video time',f"{snapshot['video_seconds']:.2f}s")
    b.metric('Accident model score','Unavailable' if snapshot['accident_score'] is None else f"{snapshot['accident_score']:.3f}")
    c.metric('Fight model score','Warming up / unavailable' if snapshot['fight_score'] is None else f"{snapshot['fight_score']:.3f}")
    if snapshot['duration_seconds']:st.progress(min(1.,snapshot['decoded_frames']/max(1,worker.expected_frames)),text='Video inference progress')
    render_anomaly_banner(check.alarm_alerts(),snapshot['video_seconds'])  # video clock
    if snapshot['preview'] is not None:st.image(snapshot['preview'],caption='Current video sample and detected regions; no source pixels are written as evidence.')
    rows=worker.score_rows()
    if rows:
        chart=pd.DataFrame(rows).rename(columns={'video_seconds':'Video seconds','accident':'Accident score','fight':'Fight score'}).set_index('Video seconds')
        chart['Accident threshold']=.6;chart['Fight threshold']=.8
        st.line_chart(chart,height=210)
    if snapshot['record_error']:st.error(snapshot['record_error'])
    events=check.events()
    st.write('Saved suspected incidents:',len(events))
    if events:
        selected=st.selectbox('Detected video candidate',[e['event_id'] for e in events],key='anomaly_video_candidate',
            format_func=lambda key:next(f"{e['incident_type']} · {e['start_seconds']:.2f}–{e['end_seconds']:.2f}s · score {e['maximum_model_score']:.3f}" for e in events if e['event_id']==key))
        event=next(e for e in events if e['event_id']==selected)
        try:
            st.image(str(check.evidence(event)),caption='Private detector evidence: above-threshold regions on a blank canvas.')
            st.success('Evidence fingerprint verified. The candidate still needs review.')
        except (OSError,ValueError):st.error('Evidence is missing or differs from its recorded fingerprint.')
        if event['acknowledgement']:st.write('Acknowledged by',event['acknowledgement']['reviewer'])
        else:
            with st.form('anomaly_video_review'):
                name=st.text_input('Anomaly video reviewer name',max_chars=80)
                submitted=st.form_submit_button('Acknowledge video candidate')
            if submitted:
                try:check.review(selected,name);st.rerun()
                except ValueError as error:st.error(str(error))
    else:
        st.info('No saved candidate yet. A group is saved when high scores end or the replay finishes. A quiet result does not prove the video is normal.')
    heard=st.checkbox('I heard the automatic anomaly alarm',key='anomaly_video_heard')
    silenced=st.checkbox('Silence stopped the anomaly alarm',key='anomaly_video_silenced')
    st.caption('Sound observations are self-reported. Stopping the video does not silence a latched alarm. Records stay in a separate video-test store; no police or ambulance request is sent.')
    if st.button('Save anomaly video report',key='save_anomaly_video',disabled=check.running()):
        try:st.session_state['anomaly_video_report']=str(check.save_report(heard,silenced,state))
        except (OSError,ValueError) as error:st.error(str(error))
    if st.session_state.get('anomaly_video_report'):
        st.success('Anomaly video report saved.');st.caption(st.session_state['anomaly_video_report'])

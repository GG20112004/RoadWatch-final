"""User-started guided zone check with an existing MP4, upload or webcam."""
import time
import streamlit as st

from dashboard.alarm_panel import alarm_component,fresh_alerts
from edge.live_zone_check import LiveZoneCheck
from edge.video_zone_check import VideoZoneCheck,existing_videos,store_upload,MAX_BYTES


def demonstration_alerts(alerts,enabled):
    """Keep test IDs for deduplication while naming their actual purpose."""
    return [{**alert,'camera':'Guided demonstration','category':'Temporary test-area presence — not a detected incident'}
            for alert in alerts] if enabled else []


def render_live_zone_check():
    st.subheader('Guided video or webcam check')
    st.warning('Demonstration only: the walking street is NOT a restricted zone. Ordinary walking will trigger this artificial test when explicitly enabled.')
    st.caption('This page checks tracking → test-area presence → alarm → private evidence → acknowledgement. It does not detect a genuine intrusion, accident or fight. Records stay in a separate test folder.')
    if 'live_zone_check' not in st.session_state:st.session_state['live_zone_check']=VideoZoneCheck()
    check=st.session_state['live_zone_check']
    enabled=st.checkbox('Enable artificial test-area alerts (ordinary walking will trigger them)',key='zone_demo_enabled')
    if not enabled and check.running():check.stop()
    mode=st.radio('Guided check input',['Existing project video','Upload MP4','Laptop webcam'],
                  key='zone_check_input',disabled=check.running(),horizontal=True)
    want_video=mode!='Laptop webcam'
    if want_video!=isinstance(check,VideoZoneCheck):
        if check.running():st.error('Stop the current check before changing its input.');return
        check=VideoZoneCheck() if want_video else LiveZoneCheck()
        st.session_state['live_zone_check']=check
        for key in ('zone_sound_heard','zone_sound_silenced','zone_saved_report'):st.session_state.pop(key,None)
    main_hub=st.session_state.get('camera_hub')
    other_running=any(w.thread.is_alive() for w in getattr(main_hub,'workers',{}).values())
    peer=st.session_state.get('anomaly_video_check')
    other_running=other_running or bool(peer and peer.running())
    if other_running:st.warning('Stop ordinary cameras in Cameras before starting this guided check.')
    path=None
    if mode=='Existing project video':
        try:
            clips=existing_videos()
            if clips:
                chosen=st.selectbox('Project video',list(clips),key='zone_check_clip',disabled=check.running(),
                    format_func=lambda key:'Walking people — already downloaded (recommended)' if key=='walking-review' else key)
                path=clips[chosen]
                st.caption('Normal walking footage. The optional test area is artificial; this street has not been designated restricted.')
            else:st.warning('No existing MP4 found. Use Upload MP4.')
        except (OSError,ValueError,KeyError):st.error('Project video list could not be read. Use Upload MP4.')
    elif mode=='Upload MP4':
        uploaded=st.file_uploader('Choose an MP4 (up to 100 MiB, five minutes)',type=['mp4'],max_upload_size=100,key='zone_check_upload',disabled=check.running())
        st.caption('Uploaded source video is kept locally in data/guided-uploads as an offline input. Saved test evidence contains only boxes on a blank canvas.')
        if uploaded is not None:
            try:
                if uploaded.size>MAX_BYTES:raise ValueError('Choose an MP4 no larger than 100 MiB.')
                path=store_upload(uploaded.name,uploaded.getbuffer())
            except (OSError,ValueError) as error:st.error(str(error))
    else:st.caption('Close other webcam apps. Sit or stand normally in the central image area; no staged fall or fight is needed.')
    st.markdown('''1. Only for an alarm demonstration: explicitly enable artificial test-area alerts, then click **Sound on** below.
2. Start the check. The artificial area covers the central 90% of the image. Two tracked person observations there trigger a demonstration alert.
3. Listen for the automatic alarm, then click **Silence alarm**. Stopping the input is a separate action.
4. Review and acknowledge the private test evidence. Let a video finish (or stop the webcam), then save the report.''')
    show=st.checkbox('Show source image locally during guided check',key='zone_check_preview')
    start,stop=st.columns(2)
    if start.button('Start guided video' if want_video else 'Start guided webcam',key='start_zone_check',
                    disabled=not enabled or other_running or check.running() or (want_video and path is None),type='primary'):
        try:
            with st.spinner('Loading existing models…'):
                if want_video:check.start_video(path,main_hub,show_camera=show)
                else:check.start(main_hub,show_camera=show)
            for key in ('zone_sound_heard','zone_sound_silenced','zone_saved_report'):st.session_state.pop(key,None)
            st.rerun()
        except Exception as error:
            st.error(str(error) if isinstance(error,ValueError) else 'Guided check could not start. Check local model files and input access.')
    if stop.button('Stop guided check',key='stop_zone_check',disabled=not check.running()):
        check.stop();st.rerun()
    for worker in check.workers.values():worker.show_camera=show
    st.session_state['zone_check_parent_running']=check.running()
    live_zone_results(check)


@st.fragment(run_every=1)
def live_zone_results(check):
    # A fragment updates the result area, while input buttons belong to the
    # parent. Refresh once at EOF/failure so those controls become usable again.
    if not check.running() and st.session_state.get('zone_check_parent_running',False):
        st.session_state['zone_check_parent_running']=False
        st.rerun(scope='app')
    st.write('**Demonstration alarm — ordinary walking can trigger this test**')
    video=isinstance(check,VideoZoneCheck)
    enabled=st.session_state.get('zone_demo_enabled',False)
    alerts=check.alarm_alerts() if video else fresh_alerts(check)
    state=alarm_component(alerts=demonstration_alerts(alerts,enabled),key='guided_zone_alarm',default=None)
    if not enabled:st.caption('Artificial test alerts are off. If an earlier alarm is still sounding, click Silence alarm.')
    if not check.workers:
        st.caption('Camera inactive. No input is running. Enable sound before starting; this page does not automatically open a camera or load models.')
        return
    worker=next(iter(check.workers.values()))
    snapshot=worker.snapshot()
    fresh=snapshot['updated_at'] is not None and 0<=time.monotonic()-snapshot['updated_at']<=3 and snapshot['status']=='Monitoring'
    st.write('Video status:' if video else 'Camera status:',snapshot['status'])
    a,b,c=st.columns(3)
    if video:
        a.metric('Video time',f"{snapshot['video_seconds']:.2f}s")
        b.metric('Video samples processed',snapshot['sampled_frames'])
        if snapshot['duration_seconds']:
            st.progress(min(1.,snapshot['decoded_frames']/max(1,worker.expected_frames)),text='Source video replay')
    else:
        a.metric('Fresh camera frames','Yes' if fresh else 'No')
        b.metric('Guided processing FPS',f"{snapshot['fps']:.1f}" if fresh else '—')
    c.metric('Saved demonstration records',len(check.events()))
    if snapshot['preview'] is not None:
        st.image(snapshot['preview'],caption='Demonstration preview — central image area is artificial, not a real restricted zone' if worker.show_camera else 'Private tracked boxes from the artificial demonstration area')
    if snapshot.get('record_error'):st.error(snapshot['record_error'])
    events=check.events()
    if not events:
        st.caption('Waiting for a tracked person in the central test area. No candidate is a pending check, not a passed result.')
        return
    selected=st.selectbox('Guided test candidate',[e['event_id'] for e in events],key='zone_check_candidate',
        format_func=lambda identifier:next(f"Demonstration area presence · {e['end_seconds']:.2f}s" for e in events if e['event_id']==identifier))
    event=next(e for e in events if e['event_id']==selected)
    try:
        evidence=check.evidence(event)
        st.image(str(evidence),caption='Verified private box evidence: one numeric observation at rule confirmation; no source pixels.')
        st.success('Test evidence matches its saved SHA-256 fingerprint.')
    except (OSError,ValueError):st.error('Test evidence is missing or differs from its saved fingerprint.')
    if event['acknowledgement']:
        st.write('Acknowledgement saved by',event['acknowledgement']['reviewer'])
    else:
        with st.form('zone_check_review'):
            reviewer=st.text_input('Guided test reviewer name',max_chars=80)
            submitted=st.form_submit_button('Acknowledge guided test')
        if submitted:
            try:check.review(selected,reviewer);st.rerun()
            except ValueError as error:st.error(str(error))
    heard=st.checkbox('I heard the automatic candidate alarm in this check',key='zone_sound_heard')
    silenced=st.checkbox('Manual Silence stopped that alarm',key='zone_sound_silenced')
    st.caption('These are your self-reported observations. A Test sound tone alone does not demonstrate automatic candidate triggering. Complete the video or stop the webcam before saving; Silence remains a separate action.')
    if st.button('Save guided check report',key='save_zone_check',disabled=check.running()):
        try:
            report=check.save_report(heard,silenced,state)
            st.session_state['zone_saved_report']=str(report)
        except (OSError,ValueError) as error:st.error(str(error))
    if st.session_state.get('zone_saved_report'):
        st.success('Guided check report saved. Candidate/evidence/review counts and self-reported sound checks are recorded separately.')
        st.caption(st.session_state['zone_saved_report'])
        st.caption('This is a saved snapshot. Save again after changing acknowledgements or sound observations.')

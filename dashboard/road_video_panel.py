"""Run available detectors directly beside each selected road MP4 and chart."""
import json
import pandas as pd
import streamlit as st

from dashboard.alarm_panel import alarm_component
from dashboard.anomaly_banner import render_anomaly_banner
from edge.road_video_check import RoadVideoCheck,road_profile,current_verdict
from shared.traffic_rules import validate_traffic_config


def _rectangle(label,value,key,disabled):
    st.write(label)
    columns=st.columns(4)
    return [col.number_input(name,min_value=0.,max_value=1.,value=float(number),step=.01,
                              key=key+'_'+name,disabled=disabled)
            for col,name,number in zip(columns,('Left','Top','Right','Bottom'),value)]


def render_road_controls(clip):
    previous=st.session_state.get('anomaly_video_check')
    if previous and previous.running() and not isinstance(previous,RoadVideoCheck):
        st.warning('Stop the older accident/fight replay before running all road checks.')
        from dashboard.anomaly_video_panel import anomaly_results
        anomaly_results(previous)
        return
    if not isinstance(previous,RoadVideoCheck) and not (previous and previous.running()):
        check=RoadVideoCheck();check.models=getattr(previous,'models',None)
        st.session_state['anomaly_video_check']=check
    check=st.session_state['anomaly_video_check'];main=st.session_state.get('camera_hub')
    peer=st.session_state.get('live_zone_check')
    busy=any(w.thread.is_alive() for w in getattr(main,'workers',{}).values()) or bool(peer and peer.running())
    if busy:st.warning('Stop cameras and the artificial zone check before starting a road video.')
    profile=road_profile(clip)
    st.write('**Run detection on this video**')
    st.caption('Every clip runs accident, fight, person/vehicle tracking, experimental fall and crowd checks. Wrong-way and stationary checks require a known lane. Mugging remains unassessed: no validated classifier exists.')
    with st.expander('Camera geometry and enabled checks'):
        st.caption(profile['basis'])
        key='road_settings_'+clip['id']
        cfg=dict(profile['traffic'])
        cfg['crowd_enabled']=st.checkbox('Crowd index',value=cfg['crowd_enabled'],key=key+'_crowd',disabled=check.running())
        profile['fall_enabled']=st.checkbox('Experimental pose fall rule',value=True,key=key+'_fall',disabled=check.running())
        profile['teammate_enabled']=st.checkbox('Also run teammate CNN–LSTM for falls/fights (slower)',value=False,key=key+'_teammate',disabled=check.running())
        profile['video_accident_enabled']=st.checkbox('Also run offline 4 s video accident model (charted only; never alarms)',value=False,key=key+'_video_accident',disabled=check.running())
        if profile['video_accident_enabled']:st.caption('R(2+1)D candidate trained on traffic-camera and street clips. Decision threshold 0.70 (chosen on validation). Frozen tests: street precision 0.90, recall 0.74 (134 windows); traffic cameras precision 0.73, recall 0.88 (187). Below the 80% floor; not approved for live alerts.')
        profile['weapon_enabled']=st.checkbox('Also run EXPERIMENTAL possible-weapon detector (boxes only; offline replay never alarms)',value=False,key=key+'_weapon',disabled=check.running())
        if profile['weapon_enabled']:st.caption('Experimental handgun/knife box detector trained on staged university CCTV and checked on one held-out camera. Boxes are labelled "possible weapon"; they do not show who holds an object or why, and no accuracy on road footage has been measured.')
        cfg['stalled_enabled']=st.checkbox('Stationary vehicle in a moving lane',value=cfg['stalled_enabled'],key=key+'_stalled',disabled=check.running())
        cfg['wrong_way_enabled']=st.checkbox('Wrong-way relative to expected lane direction',value=cfg['wrong_way_enabled'],key=key+'_wrong',disabled=check.running())
        if cfg['stalled_enabled'] or cfg['wrong_way_enabled']:
            cfg['direction']=st.selectbox('Expected vehicle direction',['Up','Down','Left','Right'],index=['Up','Down','Left','Right'].index(cfg['direction']),key=key+'_direction',disabled=check.running())
            cfg['lane']=_rectangle('Moving lane rectangle',cfg['lane'],key+'_lane',check.running())
            st.caption('Coordinates describe the image, not the incident label. Exclude shoulders, parking and opposing lanes. An unconfigured wrong-way rule cannot tell which direction is legal.')
        boundary=st.checkbox('Enable a genuinely restricted monitored boundary',value=False,key=key+'_boundary',disabled=check.running())
        if boundary:
            rectangle=_rectangle('Restricted rectangle',(.35,.35,.65,.65),key+'_zone',check.running())
            profile['zone']={'rectangle':rectangle,'classes':['person','car','motorcycle','bus','truck']}
            st.warning('This checks presence inside the area for two observations. You must establish that the area is actually restricted; the model does not determine permission.')
        profile['traffic']=cfg
    a,b=st.columns(2)
    if a.button('Start road video detection',key='start_road_video',type='primary',disabled=busy or check.running()):
        try:
            profile['traffic']=validate_traffic_config(profile['traffic'])
            with st.spinner('Loading models and starting road-video analysis…'):
                check.start_video(clip['absolute_path'],main,show_camera=True,profile=profile)
            st.session_state['road_video_parent_running']=True
            st.rerun()
        except Exception as error:st.error(str(error) if isinstance(error,ValueError) else 'Road detector could not start. Check local model files.')
    if b.button('Stop road video',key='stop_road_video',disabled=not check.running()):check.stop();st.rerun()
    road_results(check,clip)


@st.fragment(run_every=1)
def road_results(check,clip):
    if not check.running() and st.session_state.get('road_video_parent_running',False):
        st.session_state['road_video_parent_running']=False;st.rerun(scope='app')
    st.write('**Automatic alarm — confirmed model/rule candidates**')
    alarm=alarm_component(alerts=check.alarm_alerts(),key='anomaly_video_alarm',default=None)
    st.caption('Click Sound on once (browsers block audio until a click). A confirmed candidate shows a red banner and latches the siren until Silence alarm or Sound off. Watching the MP4 player alone does not start detection.')
    worker=next(iter(check.workers.values()),None)
    # Detection may read the original source; match on the viewing copy the user selected.
    matched=worker is not None and getattr(worker,'display_digest',worker.digest)==clip['sha256']
    rows=worker.score_rows() if matched else []
    snapshot=worker.snapshot() if matched else None
    if snapshot:
        verdict=current_verdict(snapshot['status'],rows,worker.report()['confirmations'])
        if worker.confirmations:st.error(verdict)
        else:st.info(verdict)
        st.caption(snapshot['status']+' · analysed input '+worker.digest[:16]+'…')
    else:
        st.info('Ready — click Start road video detection. The graph below has threshold lines only until real model samples arrive.')
        if worker:st.caption('The alarm may retain a previous video alert. Previous scores are hidden because a different source is selected.')
    video,graph=st.columns([1.1,1],gap='medium')
    with video:
        st.write('**Selected video / detected people and vehicles**')
        # Alerts in this check use the video clock, so the banner follows video time.
        if snapshot:render_anomaly_banner(check.alarm_alerts(),snapshot['video_seconds'])
        if snapshot and snapshot['preview'] is not None:st.image(snapshot['preview'])
        else:st.video(str(clip['absolute_path']))
        if snapshot:st.caption(f"Video time {snapshot['video_seconds']:.2f}s · sampled frames {snapshot['sampled_frames']}")
    with graph:
        st.write('**Live anomaly score line graph**')
        chartrows=rows or [{'video_seconds':0.,'accident':None,'fight':None},
                          {'video_seconds':clip['duration_seconds'],'accident':None,'fight':None}]
        chart=pd.DataFrame(chartrows,columns=['video_seconds','accident','fight','video_accident','possible_weapon']).rename(columns={'video_seconds':'Video seconds','accident':'Accident score','fight':'Fight score','video_accident':'Offline video accident score','possible_weapon':'Possible weapon (experimental)'}).set_index('Video seconds')
        colors=['#2563eb','#e11d48','#0d9488','#7c3aed']
        for name,colour in (('Offline video accident score','#0d9488'),('Possible weapon (experimental)','#7c3aed')):
            if chart[name].isna().all():chart=chart.drop(columns=name);colors.remove(colour)
        chart['Accident threshold']=.6;chart['Fight threshold']=.8
        st.line_chart(chart,height=270,color=colors+['#f59e0b','#9333ea'])
        st.caption('Actual model scores, 0–1; not accuracy. Two consecutive high samples: accident ≥0.60, fight >0.80. Missing values mean warm-up/unavailable, not zero risk.')
        if snapshot:
            st.write('**Crowd and vehicle rule indices (0–100)**')
            # columns= keeps the frame valid before the first sample (rows==[]); was a KeyError
            indices=pd.DataFrame(rows,columns=['video_seconds','stalled','wrong_way','crowd']).set_index('video_seconds').rename(columns={'stalled':'Stationary timer','wrong_way':'Wrong-way movement','crowd':'Crowd index'})
            st.line_chart(indices,height=170)
            st.caption('Prototype indices, not stampede probability. Blank lines mean disabled or insufficient data.')
    if not snapshot:return
    if snapshot['record_error']:st.error(snapshot['record_error'])
    st.write('**What was assessed**')
    st.dataframe(pd.DataFrame([{'Check':k.replace('_',' ').title(),'Status':v} for k,v in snapshot.get('coverage',{}).items()]),hide_index=True,use_container_width=True)
    events=check.events()
    if events:
        st.write('**Saved candidates**')
        st.dataframe(pd.DataFrame([{'Type':e['incident_type'],'Start seconds':round(e['start_seconds'],2),'End seconds':round(e['end_seconds'],2)} for e in events]),hide_index=True)
    else:st.caption('No candidate saved by enabled checks. This does not certify the video as normal or safe.')
    if snapshot['status']=='Replay complete' and st.button('Save road-video report',key='save_road_video'):
        try:st.success('Saved report: '+str(check.save_report(alarm_state=alarm)))
        except (OSError,ValueError) as error:st.error(str(error))

"""View street examples and select actual accident/fight replays."""
import streamlit as st
import json
from shared.street_video_library import street_videos,ROOT


def _select_for_detection(identifier):
    # A callback runs before tabs/selectboxes are instantiated on the next run.
    st.session_state['anomaly_video_clip']=identifier
    st.session_state['anomaly_video_input']='Existing project video'
    st.session_state['guided_check_kind']='Actual anomaly video'


def render_street_library():
    st.subheader('Road and street video pairs')
    st.caption('One incident/reference example and one normal comparison per category. These are development demonstrations, not training results or accuracy measurements.')
    try:clips=street_videos()
    except (OSError,ValueError,KeyError):
        st.error('The street library is missing or changed. Re-prepare and review the videos before testing.');return
    if not clips:st.info('No prepared street pairs are available.');return
    kinds=list(dict.fromkeys(c['anomaly'] for c in clips.values()))
    names={c['anomaly']:c['title'] for c in clips.values()}
    check=st.session_state.get('anomaly_video_check');running=bool(check and check.running())
    kind=st.selectbox('Street anomaly category',kinds,index=kinds.index('fight'),format_func=lambda k:names[k],key='street_library_kind',disabled=running)
    role=st.radio('Street example',['incident','normal'],format_func=lambda r:'Incident / reference example' if r=='incident' else 'Normal comparison',horizontal=True,key='street_library_role',disabled=running)
    clip=next(c for c in clips.values() if c['anomaly']==kind and c['role']==role)
    st.write('**'+clip['title']+' · '+('Incident example' if role=='incident' else 'Normal comparison')+'**')
    from dashboard.road_video_panel import render_road_controls
    render_road_controls(clip)
    st.caption(f"{clip['duration_seconds']:.1f} seconds · MP4 · {clip['bytes']/1024**2:.1f} MiB · {clip['reference_status']}")
    if clip.get('approximate_event_seconds'):
        start,end=clip['approximate_event_seconds'];st.info(f'Look for the event around {start:g}–{end:g} seconds in this excerpt.')
    st.write(clip['label_basis'])
    if clip['limitation']:st.warning(clip['limitation'])
    if kind=='fight':
        try:
            result=json.loads((ROOT/'data/road_demo/fight_replay.json').read_text())[clip['id']]
            if result['source_sha256']==clip['sha256']:
                message=f"Saved replay check: peak fight score {result['maximum_fight_score']:.3f}; {result['saved_candidates']} candidates at the unchanged >0.80 threshold (two consecutive samples)."
                if role=='incident':st.warning(message+' This is a missed street fight. The reference label stays positive.')
                else:st.caption(message+' No alert on this normal excerpt; this is not an accuracy measurement.')
        except (OSError,ValueError,KeyError):pass
    st.markdown('[Original source / attribution]('+clip['source_url']+')')
    st.download_button('Download selected MP4',data=clip['absolute_path'].read_bytes(),file_name=clip['id']+'.mp4',mime='video/mp4',key='download_street_video')
    if kind in ('accident','fight'):
        check=st.session_state.get('anomaly_video_check')
        st.button('Use this video for accident / fight detection',key='use_street_video',disabled=bool(check and check.running()),
                  on_click=_select_for_detection,args=(clip['id'],))
        st.caption('The button selects this source in Actual anomaly video. Enable sound there, then click Start anomaly detection. Model thresholds stay unchanged.')
    else:
        st.caption('The available model and scene checks run on this source. Their coverage table identifies unconfigured, insufficient-data and unsupported checks; the source label is never used to trigger an alarm.')
    st.caption('Normal means no observed target incident in this excerpt. It does not certify the absence of every other anomaly. Some pairs share original footage and cannot be counted as independent test cases.')

"""Prototype capabilities and practical, explicitly scoped demonstration checks."""
import pandas as pd
import streamlit as st

from shared.demo_readiness import FEATURES,collect_readiness
from shared.evaluation import ROOT


def render_project_progress():
    st.subheader('Demo status and remaining work')
    st.caption('Current availability and session observations. No overall completion or accuracy percentage is estimated.')
    if st.button('Refresh demo status',key='refresh_demo_status'):
        st.rerun()
    result=collect_readiness(ROOT,st.session_state.get('camera_hub'),st.session_state.get('live_alarm'))
    a,b,c,d=st.columns(4)
    a.metric('Core model file groups',f"{result['core_groups_present']}/{result['core_groups_required']} present")
    b.metric('Cameras with fresh frames',f"{result['fresh_cameras']}/{result['configured_cameras']}")
    c.metric('Alarm sound state',result['alarm']['label'])
    d.metric('Emergency dispatch','Simulation only')
    st.caption('File presence does not establish model loading or GPU use. Browser alarm state does not prove audible sound. Session values are sampled when this page reruns; Refresh demo status rechecks them.')
    if result['cameras']:
        st.dataframe(pd.DataFrame([{'Camera':r['name'],'Status':r['status'],
            'Fresh frames':r['fresh_frames'],'Processing FPS':r['processing_fps'],
            'Enabled optional checks':', '.join(r['enabled_checks']) or 'None',
            'Evidence write error':r['storage_error']} for r in result['cameras']]),hide_index=True,width='stretch')
    if result['core_groups_present']<result['core_groups_required']:
        st.warning('Some core model files are missing or empty. Restore them before starting a camera.')
    if any(r['storage_error'] for r in result['cameras']):
        st.warning('A camera reported an evidence write error. Resolve storage access before claiming the saved-event workflow works.')
    with st.expander('Local model files'):
        st.dataframe(pd.DataFrame([{'Component':r['name'],'Core':r['core'],
            'Nonempty files present':r['files_present'],
            'Missing files':', '.join(r['missing_files']) or 'None'} for r in result['model_files']]),
            hide_index=True,width='stretch')
        st.caption('This check reads file metadata only. Evaluation panels separately verify fingerprints against their saved runs.')
    st.write('**What is implemented and what has been demonstrated**')
    st.dataframe(pd.DataFrame(FEATURES,columns=['Feature','Implementation status','How it works','Validation and limits']),
                 hide_index=True,width='stretch')
    st.info('The teammate checkpoint was confirmed final by its owner. Its owner-reported 80% has not been reproduced on RoadWatch inputs. A 90% project target is not an achieved result.')
    st.write('**Live demonstration checklist**')
    st.markdown('''1. In **Cameras**, start the laptop camera and confirm the preview and recent FPS appear. Keep your full body visible for enabled fall checks.
2. Click **Sound on**, then **Test sound**. Listen to the siren and use **Silence alarm** to stop it. This manually checks speakers; the test tone does not demonstrate anomaly detection.
3. For a detected candidate, confirm that **Incident queue** contains its evidence and that **Acknowledge review** remains saved after refresh. Offline workflow results are separate test records.
4. Use **Emergency simulation** for the police/ambulance demonstration. If showing **Evidence ledger**, keep the local blockchain terminal running and perform current-chain verification.
5. Show the **Evaluation** results and their misses/coverage alongside the demonstration. Test multiple actual cameras and disconnect/reconnect behavior before claiming multi-camera performance.''')
    st.caption('Remaining priorities: representative labelled positives and normal controls; fall/crowd/stationary reliability; real camera load and alert persistence; final report/presentation. Actual test notifications require an owned destination and credentials.')
    st.code('.\\scripts\\run_demo_readiness.ps1',language='powershell')

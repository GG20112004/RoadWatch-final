"""Generated snapshots only: no camera, model loading or physical audio."""
import time
from streamlit.testing.v1 import AppTest
from edge.live_monitor import CameraWorker

script = '''
import streamlit as st
import time
from types import SimpleNamespace
from dashboard.camera_panel import live_panels
st.session_state.worker.latest['updated_at']=time.monotonic()-(10 if st.session_state.get('stale_fixture',False) else 0)
live_panels(SimpleNamespace(workers={'Generated camera':st.session_state.worker}))
'''
worker = CameraWorker('Generated camera', 0, None,
                      scene_config={'zone':None,'fall_enabled':True})
worker.latest.update(status='Generated snapshot',updated_at=time.monotonic(),
    boxes=[{'class_name':'person','track_id':1,'score':.8,'box':[.2,0.,.6,.9]}])
app = AppTest.from_string(script,default_timeout=40)
app.session_state.worker = worker
app.run()
assert not app.exception,app.exception
assert any('Fall input coverage: 1/1' in item.value for item in app.info)
worker.latest['boxes'][0]['box']=[.2,.1,.6,.9]
worker.latest['updated_at']=time.monotonic()
app.run()
assert not app.exception,app.exception
assert not any('Fall input coverage' in item.value for item in app.info)
worker.latest['boxes'][0]['box']=[.2,0.,.6,.9]
app.session_state.stale_fixture=True
app.run()
assert not app.exception,app.exception
assert not any('Fall input coverage' in item.value for item in app.info)
app.session_state.stale_fixture=False
worker.scene_config['fall_enabled']=False
app.run()
assert not app.exception,app.exception
assert not any('Fall input coverage' in item.value for item in app.info)
worker.scene_config['teammate_enabled']=True
worker.latest['updated_at']=time.monotonic()
app.run()
assert not app.exception,app.exception
assert any('Fall input coverage: 1/1' in item.value for item in app.info)
assert worker.thread.ident is None and worker.models is None
print('Border hint passed for both enabled fall branches, clear/stale/disabled suppression; camera thread never started.')

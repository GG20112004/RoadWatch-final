import os
from pathlib import Path
import tempfile
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from shared.evaluation import ROOT
from shared.incidents import persist_events

with tempfile.TemporaryDirectory(dir=ROOT/'storage/detrac/tmp') as directory:
    database=Path(directory)/'incidents.sqlite3'
    persist_events(database,[])
    with patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(database)}):
        app=AppTest.from_file(str(ROOT/'dashboard/app.py'),default_timeout=30).run()
        assert not app.exception,app.exception
        hub=app.session_state['camera_hub']
        assert hub.models is None and all(worker.thread.ident is None for worker in hub.workers.values())
        assert all(m.value=='3/3 present' for m in app.metric if m.label=='Core model file groups')
        assert any(m.label=='Cameras with fresh frames' and m.value=='0/1' for m in app.metric)
        assert any(m.label=='Alarm sound state' and m.value=='Not reported by browser' for m in app.metric)
        features=next(d.value for d in app.dataframe if 'Implementation status' in d.value)
        assert len(features)==11
        assert features.loc[features['Feature']=='Possible crowd danger','Implementation status'].iloc[0]=='Experimental index'
        app.button(key='refresh_demo_status').click().run()
        assert not app.exception,app.exception
        assert app.session_state['camera_hub'] is hub
        assert hub.models is None and all(worker.thread.ident is None for worker in hub.workers.values())
        assert not app.session_state.get('live_alarm')
print('Full dashboard displays 3/3 actual core file groups, 0/1 inactive cameras, unknown audio status and 11 scoped features; refresh preserves inactive workers and starts no model/camera/alarm.')

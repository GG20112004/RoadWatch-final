import os
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from auth_test_support import signed_in_app  # dashboard login gate (25 Oct 2026)
from shared.incidents import persist_events
from shared.review import list_incidents
from shared.live_incidents import LiveIncidentRecorder
from shared.camera_locations import get_camera_location
from shared.review import acknowledge
from shared.simulated_response import list_simulated_requests
from shared.ledger import LedgerError
from shared.incidents import sha256_file
from PIL import Image
from shared.evaluation import save_manifest, load_manifest, manifest_hash, update_labels as update_evaluation_labels
from shared.scene_config import get_scene_config

APP = Path(__file__).resolve().parents[1] / 'dashboard/app.py'


class DashboardTests(unittest.TestCase):
    def test_scene_form_persists_zone_and_opt_in_fall_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory)/'incidents.sqlite3'
            persist_events(db,[])
            with patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(db)}):
                app = signed_in_app(str(APP),default_timeout=10).run()
                next(field for field in app.checkbox if field.label=='Enable restricted-zone monitoring').check()
                next(field for field in app.checkbox if field.label=='Enable experimental pose fall checks (unvalidated)').check()
                teammate_label = 'Use teammate trained CNN–LSTM (falls and fighting)'
                self.assertFalse(next(field for field in app.checkbox if field.label==teammate_label).value)
                next(field for field in app.checkbox if field.label==teammate_label).check()
                next(field for field in app.slider if field.label=='Zone left / right').set_value((.2,.8))
                next(button for button in app.button if button.label=='Save scene rules').click().run()
                self.assertFalse(app.exception)
                config = get_scene_config(db,'Laptop camera')
                self.assertEqual(config['zone']['rectangle'],[.2,.3,.8,.9])
                self.assertTrue(config['fall_enabled'])
                self.assertTrue(config['teammate_enabled'])
                restarted = signed_in_app(str(APP),default_timeout=10).run()
                self.assertFalse(restarted.exception)
                self.assertTrue(next(field for field in restarted.checkbox if field.label=='Enable restricted-zone monitoring').value)
                self.assertTrue(next(field for field in restarted.checkbox if field.label==teammate_label).value)

    def test_police_form_requires_confirmation_for_manual_mugging_label(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); db = root/'incidents.sqlite3'
            recorder = LiveIncidentRecorder(root,db,'Test',{'accident':'test','fight':'test'})
            for timestamp in (0,.3):
                recorder.record(time_seconds=timestamp,observed_at_utc='2026-10-03T00:00:00Z',accident_score=0,fight_score=.9,boxes=[],source_size=(640,360))
            recorder.flush()
            event = list_incidents(db)[0]; acknowledge(db,event['event_id'],'Test reviewer')
            with patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(db)}):
                app = signed_in_app(str(APP),default_timeout=10).run()
                next(field for field in app.selectbox if field.label=='Reviewed incident category').select('Reviewer suspects mugging').run()
                next(field for field in app.text_input if field.label=='Simulation location / landmark').set_value('Test junction')
                next(button for button in app.button if button.label=='Create simulated police alert').click().run()
                self.assertFalse(app.exception)
                self.assertEqual(list_simulated_requests(db),[])
                self.assertTrue(any('Confirm your manual' in item.value for item in app.error))
                next(field for field in app.checkbox if field.label=='I am assigning this category manually after reviewing the context').check()
                next(button for button in app.button if button.label=='Create simulated police alert').click().run()
                self.assertFalse(app.exception)
                record = list_simulated_requests(db)[0]
                self.assertEqual(record['request_type'],'police')
                self.assertEqual(record['reviewed_incident_type'],'Reviewer suspects mugging')
                self.assertEqual(list_incidents(db)[0]['incident_type'],'Suspected fight')

    def test_evaluation_label_form_requires_whole_video_confirmation(self):
        root = APP.parents[1]
        with tempfile.TemporaryDirectory(dir=root/'data/evaluation') as directory:
            temporary = Path(directory)
            db = temporary/'test.sqlite3'
            persist_events(db,[])
            video = temporary/'test.mp4'
            video.write_bytes(b'test fixture; playback is not opened')
            manifest_file, report_file = temporary/'manifest.json', temporary/'report.json'
            manifest = {'schema_version':1, 'clips':[{'id':'label-ui', 'path':str(video.relative_to(root)),
                'source_group':'label-ui-source', 'source_sha256':sha256_file(video), 'split':'development',
                'labels':{'accident':None, 'fight':None}, 'label_basis':''}]}
            save_manifest(manifest, manifest_file)
            with patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(db)}), \
                 patch('dashboard.evaluation_panel.MANIFEST',manifest_file), \
                 patch('dashboard.evaluation_panel.REPORT',report_file), \
                 patch('dashboard.evaluation_panel.load_manifest',side_effect=lambda:load_manifest(manifest_file)), \
                 patch('dashboard.evaluation_panel.update_labels',side_effect=lambda *args:update_evaluation_labels(*args,path=manifest_file)):
                app = signed_in_app(str(APP),default_timeout=10).run()
                next(field for field in app.selectbox if field.label=='Accident ground-truth label').select('No incident in this video')
                next(field for field in app.selectbox if field.label=='Fight ground-truth label').select('No incident in this video')
                next(field for field in app.text_input if field.label=='Evaluation label reviewer').set_value('Test reviewer')
                next(button for button in app.button if button.label=='Save evaluation labels').click().run()
                self.assertFalse(app.exception)
                self.assertEqual(load_manifest(manifest_file)['clips'][0]['labels']['accident'],None)
                self.assertTrue(any('Review the whole video' in item.value for item in app.error))
                next(field for field in app.checkbox if field.label=='I reviewed the whole video before assigning known labels').check()
                next(button for button in app.button if button.label=='Save evaluation labels').click().run()
                self.assertFalse(app.exception)
                self.assertEqual(load_manifest(manifest_file)['clips'][0]['labels'],{'accident':False,'fight':False})

    def test_evaluation_metrics_are_hidden_after_manifest_changes(self):
        root = APP.parents[1]
        with tempfile.TemporaryDirectory(dir=root/'data/evaluation') as directory:
            temporary = Path(directory)
            db = temporary/'test.sqlite3'
            persist_events(db,[])
            video = temporary/'test.mp4'
            video.write_bytes(b'test video fixture')
            manifest_file, report_file = temporary/'manifest.json', temporary/'report.json'
            manifest = {'schema_version':1, 'clips':[{'id':'stale-ui', 'path':str(video.relative_to(root)),
                'source_group':'stale-ui-source', 'source_sha256':sha256_file(video), 'split':'development',
                'labels':{'accident':None, 'fight':None}, 'label_basis':''}]}
            save_manifest(manifest,manifest_file)
            report_file.write_text(json.dumps({'manifest_sha256':'outdated','metrics':{'development':{'accident':{'accuracy':1}}}}),encoding='utf-8')
            with patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(db)}), \
                 patch('dashboard.evaluation_panel.MANIFEST',manifest_file), \
                 patch('dashboard.evaluation_panel.REPORT',report_file), \
                 patch('dashboard.evaluation_panel.load_manifest',return_value=manifest):
                app = signed_in_app(str(APP),default_timeout=10).run()
                self.assertFalse(app.exception)
                self.assertTrue(any('old metrics are hidden' in item.value for item in app.warning))
                self.assertFalse(any(item.label=='Clip accuracy' for item in app.metric))
                report_file.write_text(json.dumps({'manifest_sha256':manifest_hash(manifest), 'model_file_hashes':{'old':'fingerprint'}}),encoding='utf-8')
                with patch('dashboard.evaluation_panel.model_file_hashes',return_value={'new':'fingerprint'}):
                    app.run()
                self.assertFalse(app.exception)
                self.assertTrue(any('Model weights differ' in item.value for item in app.warning))
                self.assertFalse(any(item.label=='Clip accuracy' for item in app.metric))

    def test_ledger_initialization_requires_an_explicit_click(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory)/'incidents.sqlite3'
            persist_events(db,[])
            with patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(db)}), \
                 patch('dashboard.ledger_panel.deployment',return_value=None), \
                 patch('dashboard.ledger_panel.initialize_ledger',return_value={'reused':False,'contract_address':'test contract'}) as initialize:
                app = signed_in_app(str(APP),role='admin',default_timeout=10).run()
                initialize.assert_not_called()
                next(button for button in app.button if button.label=='Initialize local evidence ledger').click().run()
                self.assertFalse(app.exception)
                initialize.assert_called_once()
                self.assertTrue(any('New local ledger session' in message.value for message in app.success))

    def test_ledger_buttons_record_and_fail_closed_when_chain_disconnects(self):
        root = APP.parents[1]
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory(dir=root/'storage/evidence') as evidence_directory:
            db = Path(directory)/'incidents.sqlite3'
            image = Path(evidence_directory)/'test.gif'
            Image.new('RGB',(2,2),(12,16,28)).save(image)
            event = {'event_id':'ledger-ui','incident_type':'Suspected accident','camera_id':'REPLAY-TEST',
                     'start_seconds':0,'end_seconds':0.2,'sample_count':2,'maximum_model_score':0.76,
                     'model_version':'test','mode':'offline replay','location':None,
                     'evidence':{'path':str(image.relative_to(root)),'sha256':sha256_file(image),'kind':'Test boxes'}}
            persist_events(db,[event])
            saved = []
            def record(*args):
                saved.append({'transaction_hash':'test transaction','block_number':3,'saved_at_utc':'2026-10-03T00:00:00Z'})
                return {**saved[-1],'created':True}
            with patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(db)}), \
                 patch('dashboard.ledger_panel.deployment',return_value={'contract_address':'test contract'}), \
                 patch('dashboard.ledger_panel.receipts',side_effect=lambda *args:saved), \
                 patch('dashboard.ledger_panel.anchor_event',side_effect=record) as anchor, \
                 patch('dashboard.ledger_panel.verify_event',return_value={'matches':True,'status':'verified','checked_at_utc':'2026-10-03T00:00:00Z'}) as verify:
                app = signed_in_app(str(APP),role='operator',default_timeout=10).run()
                self.assertNotIn('Access log', [tab.label for tab in app.tabs])
                anchor.assert_not_called()
                verify.assert_not_called()
                next(button for button in app.button if button.label=='Record evidence on local blockchain').click().run()
                self.assertFalse(app.exception)
                self.assertEqual(len(saved),1)
                next(button for button in app.button if button.label=='Verify against current local blockchain').click().run()
                self.assertTrue(any('matches the fingerprint on the running' in message.value for message in app.success))
                verify.side_effect = LedgerError('Local blockchain unavailable')
                next(button for button in app.button if button.label=='Verify against current local blockchain').click().run()
                self.assertFalse(app.exception)
                self.assertTrue(any('unconfirmed' in message.value for message in app.warning))
                self.assertFalse(any('matches the fingerprint on the running' in message.value for message in app.success))
                viewer = signed_in_app(str(APP),role='viewer',default_timeout=10).run()
                self.assertFalse(viewer.exception)
                self.assertNotIn('Record evidence on local blockchain', [button.label for button in viewer.button])
                self.assertNotIn('Access log', [tab.label for tab in viewer.tabs])
                restarted = signed_in_app(str(APP),default_timeout=10).run()
                self.assertFalse(restarted.exception)
                self.assertFalse(any('matches the fingerprint on the running' in message.value for message in restarted.success))

    def test_location_form_survives_dashboard_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory)/'incidents.sqlite3'
            persist_events(db,[])
            with patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(db)}):
                app = signed_in_app(str(APP),default_timeout=10).run()
                next(field for field in app.text_input if field.label=='Road location / landmark').set_value('Demo Road Junction')
                next(button for button in app.button if button.label=='Save camera location').click().run()
                self.assertFalse(app.exception)
                self.assertEqual(get_camera_location(db,'Laptop camera')['label'],'Demo Road Junction')
                restarted = signed_in_app(str(APP),default_timeout=10).run()
                self.assertFalse(restarted.exception)
                self.assertEqual(next(field for field in restarted.text_input if field.label=='Road location / landmark').value,'Demo Road Junction')

    def test_simulated_request_forms_complete_the_local_workflow(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory)/'incidents.sqlite3'
            event = {'event_id':'request-ui','incident_type':'Suspected accident','camera_id':'REPLAY-TEST',
                     'start_seconds':0,'end_seconds':0.2,'sample_count':2,'maximum_model_score':0.76,
                     'model_version':'test','mode':'offline replay','location':None,
                     'evidence':{'path':'storage/evidence/nonexistent-test.gif','kind':'Test boxes'}}
            persist_events(db,[event])
            acknowledge(db,'request-ui','Demo reviewer')
            with patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(db)}):
                app = signed_in_app(str(APP),default_timeout=10).run()
                next(button for button in app.button if button.label=='Create simulated ambulance request').click().run()
                self.assertTrue(app.error)
                self.assertEqual(list_simulated_requests(db),[])
                next(field for field in app.text_input if field.label=='Simulation location / landmark').set_value('Demo Road Junction')
                next(button for button in app.button if button.label=='Create simulated ambulance request').click().run()
                self.assertFalse(app.exception)
                self.assertEqual(list_simulated_requests(db)[0]['state'],'queued')
                next(field for field in app.text_input if field.label=='Name for this simulation step').set_value('Demo dispatcher')
                next(button for button in app.button if button.label=='Simulate acceptance').click().run()
                self.assertFalse(app.exception)
                next(field for field in app.text_input if field.label=='Name for this simulation step').set_value('Demo crew')
                next(button for button in app.button if button.label=='Simulate completion').click().run()
                self.assertFalse(app.exception)
                restarted = signed_in_app(str(APP),default_timeout=10).run()
                self.assertFalse(restarted.exception)
                requests = list_simulated_requests(db)
                self.assertEqual(len(requests),1)
                self.assertEqual(requests[0]['state'],'completed')
                self.assertFalse(requests[0]['external_contacted'])
                self.assertEqual([step['actor'] for step in requests[0]['history']],['Demo reviewer','Demo dispatcher','Demo crew'])

    def test_live_candidate_has_live_labels_and_can_be_acknowledged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            db = root/'storage/incidents.sqlite3'
            recorder = LiveIncidentRecorder(root, db, 'Test camera', {'accident':'test','fight':'test'})
            for timestamp in (0,0.3):
                recorder.record(time_seconds=timestamp, observed_at_utc='2026-10-02T00:00:00Z',
                    accident_score=0.7, fight_score=None, boxes=[], source_size=(640,360))
            recorder.flush()
            with patch.dict(os.environ, {'ROAD_DEMO_DATABASE':str(db)}):
                app = signed_in_app(str(APP), role='operator', default_timeout=10).run()
                self.assertFalse(app.exception)
                self.assertTrue(any('LIVE CAMERA' in item.value for item in app.markdown))
                self.assertTrue(any('First frame processing timestamp' in item.value for item in app.markdown))
                next(field for field in app.text_input if field.label == 'Your reviewer name (local demo)').set_value('Test reviewer')
                next(button for button in app.button if button.label == 'Acknowledge review').click().run()
                self.assertFalse(app.exception)
                self.assertEqual(list_incidents(db)[0]['acknowledgement']['reviewer'], 'Test reviewer')
                self.assertTrue(any('candidate was saved' in item.value for item in app.caption))

    def test_add_and_remove_camera_without_opening_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'incidents.sqlite3'
            persist_events(db, [])
            with patch.dict(os.environ, {'ROAD_DEMO_DATABASE': str(db)}):
                app = signed_in_app(str(APP), default_timeout=10).run()
                next(field for field in app.text_input if field.label == 'Camera name').set_value('Second camera')
                next(button for button in app.button if button.label == 'Add camera').click().run()
                self.assertFalse(app.exception)
                hub = app.session_state['camera_hub']
                self.assertEqual(set(hub.workers), {'Laptop camera', 'Second camera'})
                self.assertIsNone(hub.models)
                self.assertTrue(all(worker.thread.ident is None for worker in hub.workers.values()))
                self.assertEqual(sum('Measured accuracy: Not evaluated' in item.value for item in app.markdown), 2)
                next(button for button in app.button if button.key == 'remove_Second camera').click().run()
                self.assertFalse(app.exception)
                self.assertEqual(set(hub.workers), {'Laptop camera'})

    def test_review_flow_survives_app_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'incidents.sqlite3'
            event = {'event_id': 'ui-test', 'incident_type': 'Suspected accident',
                     'camera_id': 'REPLAY-TEST', 'start_seconds': 0, 'end_seconds': 0.2,
                     'sample_count': 2, 'maximum_model_score': 0.76, 'model_version': 'test',
                     'evidence': {'path': 'storage/evidence/nonexistent-test.gif', 'kind': 'Test boxes'}}
            persist_events(db, [event])
            with patch.dict(os.environ, {'ROAD_DEMO_DATABASE': str(db)}):
                app = signed_in_app(str(APP), role='operator', default_timeout=10).run()
                self.assertFalse(app.exception)
                metric = lambda run, label: next(m.value for m in run.metric if m.label == label)
                self.assertEqual(metric(app, 'Awaiting acknowledgement'), '1')
                self.assertTrue(any('1 alert awaiting review' in e.value for e in app.error))
                # Empty names are rejected by the actual form.
                next(button for button in app.button if button.label == 'Acknowledge review').click().run()
                self.assertFalse(app.exception)
                self.assertTrue(app.error)
                self.assertIsNone(list_incidents(db)[0]['acknowledgement'])
                next(field for field in app.text_input if field.label == 'Your reviewer name (local demo)').set_value('Demo reviewer')
                next(button for button in app.button if button.label == 'Acknowledge review').click().run()
                self.assertFalse(app.exception)
                self.assertEqual(metric(app, 'Acknowledged'), '1')
                restarted = signed_in_app(str(APP), default_timeout=10).run()
                self.assertFalse(restarted.exception)
                self.assertEqual(metric(restarted, 'Acknowledged'), '1')
                self.assertTrue(any('No alerts awaiting review' in e.value for e in restarted.success))
                self.assertFalse(any(field.label == 'Your reviewer name (local demo)' for field in restarted.text_input))
                next(field for field in restarted.radio if field.label == 'Show').set_value('Awaiting acknowledgement').run()
                self.assertFalse(restarted.exception)
                self.assertTrue(any('No records match' in item.value for item in restarted.info))

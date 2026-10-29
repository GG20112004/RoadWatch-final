import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from edge.live_monitor import CameraHub
from shared.camera_locations import get_camera_location, save_camera_location, validate_location
from shared.incidents import persist_events
from shared.live_incidents import LiveIncidentRecorder
from shared.review import acknowledge, list_incidents
from shared.simulated_response import create_simulated_request, list_simulated_requests, advance_simulation


class ResponseTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.database = self.root/'storage/incidents.sqlite3'
        self.event = {'event_id':'test-accident','incident_type':'Suspected accident','camera_id':'REPLAY-TEST',
                      'mode':'offline replay','location':None}
        persist_events(self.database,[self.event])

    def test_location_validation_and_persistence_without_incident_rows(self):
        db = self.root/'new.sqlite3'
        self.assertIsNone(get_camera_location(db,'Camera'))
        save_camera_location(db,'Camera','Demo junction','0','0')
        self.assertEqual(get_camera_location(db,'Camera')['latitude'],0)
        self.assertEqual(list_incidents(db),[])
        self.assertEqual(list_simulated_requests(db),[])
        for lat, lon in [('nan',0),(0,'inf'),(91,0),(0,181),(1,None),('abc','def')]:
            with self.subTest(lat=lat,lon=lon), self.assertRaises(ValueError):
                validate_location('Demo junction',lat,lon)
        for label in ('','x'*121,'Bad\nlabel'):
            with self.assertRaises(ValueError):
                validate_location(label)

    def test_camera_location_survives_hub_restart_and_cannot_change_while_active(self):
        with patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(self.database)}):
            hub = CameraHub()
            hub.add('Laptop camera',0)
            hub.set_location('Laptop camera','Demo junction')
            restarted = CameraHub()
            restarted.add('Laptop camera',0)
            self.assertEqual(restarted.workers['Laptop camera'].location['label'],'Demo junction')
            with patch.object(restarted.workers['Laptop camera'].thread,'is_alive',return_value=True):
                with self.assertRaisesRegex(ValueError,'Stop the camera'):
                    restarted.set_location('Laptop camera','Changed')

    def test_live_location_is_a_snapshot_not_rewritten_by_later_config(self):
        location = validate_location('Old junction',12,77)
        recorder = LiveIncidentRecorder(self.root,self.database,'Camera',{'accident':'test','fight':'test'},location=location)
        location['label']='Changed junction'
        for timestamp in (0,0.3):
            recorder.record(time_seconds=timestamp,observed_at_utc='2026-10-02T00:00:00Z',
                accident_score=0.7,fight_score=None,boxes=[],source_size=(640,360))
        recorder.flush()
        event = next(event for event in list_incidents(self.database) if event.get('mode')=='live camera')
        self.assertEqual(event['location']['label'],'Old junction')

    def test_review_location_and_supported_incident_are_required(self):
        with self.assertRaisesRegex(ValueError,'Acknowledge'):
            create_simulated_request(self.database,'test-accident','Tester',{'label':'Demo junction'})
        acknowledge(self.database,'test-accident','Reviewer')
        with self.assertRaisesRegex(ValueError,'location'):
            create_simulated_request(self.database,'test-accident','Tester')
        fight = {**self.event,'event_id':'test-fight','incident_type':'Suspected fight'}
        persist_events(self.database,[fight])
        acknowledge(self.database,'test-fight','Reviewer')
        with self.assertRaisesRegex(ValueError,'not recommended'):
            create_simulated_request(self.database,'test-fight','Tester',{'label':'Demo junction'})
        self.assertEqual(list_simulated_requests(self.database),[])

    def test_repeated_request_preserves_original_name_location_and_timestamp(self):
        acknowledge(self.database,'test-accident','Reviewer')
        request_id, created = create_simulated_request(self.database,'test-accident','Tester',{'label':'Demo junction'})
        original = list_simulated_requests(self.database)[0]
        duplicate_id, duplicate = create_simulated_request(self.database,'test-accident','Changed tester',{'label':'Different junction'})
        self.assertTrue(created)
        self.assertFalse(duplicate)
        self.assertEqual(request_id,duplicate_id)
        self.assertEqual(list_simulated_requests(self.database),[original])
        self.assertFalse(original['external_contacted'])
        self.assertIsNone(list_incidents(self.database)[0]['location'])

    def test_configured_event_location_is_used_instead_of_override(self):
        event = {**self.event,'event_id':'configured','location':validate_location('Recorded junction',12,77)}
        persist_events(self.database,[event])
        acknowledge(self.database,'configured','Reviewer')
        create_simulated_request(self.database,'configured','Tester',{'label':'Different junction'})
        request = list_simulated_requests(self.database)[0]
        self.assertEqual(request['location']['label'],'Recorded junction')
        self.assertIn('captured with the incident',request['location_basis'])

    def test_transition_order_idempotency_and_history_survive_reads(self):
        acknowledge(self.database,'test-accident','Reviewer')
        request_id, _ = create_simulated_request(self.database,'test-accident','Tester',{'label':'Demo junction'})
        with self.assertRaisesRegex(ValueError,'in order'):
            advance_simulation(self.database,request_id,'completed','Crew')
        with self.assertRaises(ValueError):
            advance_simulation(self.database,request_id,'accepted','')
        self.assertTrue(advance_simulation(self.database,request_id,'accepted','Dispatcher'))
        self.assertFalse(advance_simulation(self.database,request_id,'accepted','Changed dispatcher'))
        self.assertTrue(advance_simulation(self.database,request_id,'completed','Crew'))
        self.assertFalse(advance_simulation(self.database,request_id,'completed','Changed crew'))
        with self.assertRaises(ValueError):
            advance_simulation(self.database,request_id,'accepted','Dispatcher')
        request = list_simulated_requests(self.database)[0]
        self.assertEqual(request['state'],'completed')
        self.assertEqual([step['actor'] for step in request['history']],['Tester','Dispatcher','Crew'])
        self.assertEqual([step['state'] for step in request['history']],['queued','accepted','completed'])

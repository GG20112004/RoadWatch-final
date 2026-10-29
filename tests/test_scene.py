import json
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from shared.scene_rules import SceneRules, scene_context, validate_zone
from shared.scene_events import SceneEventRecorder
from shared.live_incidents import LiveIncidentRecorder
from shared.scene_config import get_scene_config
from edge.live_monitor import CameraHub
from shared.incidents import persist_events, sha256_file
from shared.review import acknowledge, list_incidents
from shared.simulated_response import create_simulated_request, list_simulated_requests, advance_simulation, response_schema


def person(box=(.4,.2,.6,.6), identifier='1:1', pose=None):
    return {'box':box,'track_id':identifier,'class_name':'person','kind':'Tracked object','score':.9,'keypoints':pose}


def pose(shoulder, hip, confidence=.9):
    points = [[.5,.5,confidence] for _ in range(17)]
    for index in (5,6): points[index] = [*shoulder,confidence]
    for index in (11,12): points[index] = [*hip,confidence]
    return points


class SceneTests(unittest.TestCase):
    def test_accident_candidates_retain_object_context_without_claiming_contact(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); db = root/'test.sqlite3'
            recorder = LiveIncidentRecorder(root,db,'Test',{'accident':'test','fight':'test'})
            boxes = [person(),{**person(identifier='1:2'),'class_name':'car'}]
            for timestamp in (0.,.3):
                recorder.record(time_seconds=timestamp,observed_at_utc='2026-10-03T00:00:00Z',accident_score=.7,fight_score=0,boxes=boxes,source_size=(100,100))
            recorder.flush()
            event = list_incidents(db)[0]
            self.assertEqual(event['tracked_objects'],[['1:1','person'],['1:2','car']])
            self.assertIn('do not identify participants',event['tracking_context_meaning'])

    def test_overlap_never_creates_a_collision(self):
        objects = [person(),{**person(identifier='1:2'),'class_name':'car'},person(identifier='1:3')]
        context = scene_context(objects)
        self.assertEqual((context['people'],context['vehicles']),(2,1))
        self.assertEqual(len(context['overlap_pairs']),3)
        self.assertFalse(context['collision_established'])
        rules = SceneRules()
        for time in (0,.3,.6): self.assertEqual(rules.update(time,objects,(100,100)),[])

    def test_zone_confirmation_missing_samples_reentry_and_camera_isolation(self):
        zone = {'rectangle':[.3,.3,.8,.8],'classes':['person']}
        rules, other = SceneRules(zone), SceneRules(zone)
        self.assertEqual(rules.update(0,[person()],(100,100)),[])
        self.assertEqual(other.update(0,[person()],(100,100)),[])
        events = rules.update(.3,[person()],(100,100))
        self.assertEqual(len(events),1)
        self.assertEqual(events[0]['kind'],'intrusion')
        self.assertEqual(rules.update(.6,[person()],(100,100)),[])
        self.assertEqual(rules.update(.9,[person(box=(.1,.1,.2,.2))],(100,100)),[])
        self.assertEqual(rules.update(1.2,[person(box=(.1,.1,.2,.2))],(100,100)),[])
        rules.update(1.5,[person()],(100,100))
        self.assertEqual(len(rules.update(1.8,[person()],(100,100))),1)
        missing = SceneRules(zone)
        missing.update(0,[person()],(100,100))
        missing.update(.3,[],(100,100))
        # Missing the middle observation must not count as consecutive.
        self.assertEqual(missing.update(.6,[person()],(100,100)),[])

    def test_bottom_point_classes_and_invalid_zone(self):
        zone = {'rectangle':[.3,.3,.8,.8],'classes':['person']}
        rules = SceneRules(zone)
        objects = [person(box=(.4,.1,.6,.95)),{**person(),'class_name':'car'}]
        for time in (0,.3): self.assertEqual(rules.update(time,objects,(100,100)),[])
        for rectangle in ([.5,0,.5,1],[0,0,float('nan'),1],[-1,0,1,1]):
            with self.assertRaises(ValueError): validate_zone({'rectangle':rectangle,'classes':['person']})

    def test_fall_requires_previous_upright_drop_pose_quality_and_two_samples(self):
        upright = person(pose=pose((.5,.3),(.5,.5)))
        lying = person(box=(.2,.6,.8,.85),pose=pose((.3,.73),(.6,.75)))
        rules = SceneRules(fall_enabled=True)
        self.assertEqual(rules.update(0,[upright],(100,100)),[])
        self.assertEqual(rules.update(.3,[lying],(100,100)),[])
        events = rules.update(.6,[lying],(100,100))
        self.assertEqual(len(events),1)
        self.assertEqual(events[0]['kind'],'fall')
        self.assertEqual(rules.update(.9,[lying],(100,100)),[])
        for bad in (person(pose=pose((.3,.48),(.6,.5))),person(pose=pose((.3,.73),(.6,.75),.1))):
            rejected = SceneRules(fall_enabled=True)
            rejected.update(0,[upright],(100,100))
            for time in (.3,.6): self.assertEqual(rejected.update(time,[bad],(100,100)),[])
        already_lying = SceneRules(fall_enabled=True)
        for time in (0,.3): self.assertEqual(already_lying.update(time,[lying],(100,100)),[])
        gap = SceneRules(fall_enabled=True)
        gap.update(0,[upright],(100,100))
        for time in (1.,1.3): self.assertEqual(gap.update(time,[lying],(100,100)),[])

    def test_scene_configuration_persists_and_requires_stopped_camera(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory)/'incidents.sqlite3'
            with patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(database)}):
                hub = CameraHub(); hub.add('Test',0)
                hub.set_scene_config('Test',{'rectangle':[0,0,1,1],'classes':['person']},True)
                restarted = CameraHub(); restarted.add('Test',0)
                self.assertEqual(restarted.workers['Test'].scene_config,get_scene_config(database,'Test'))
                self.assertTrue(restarted.workers['Test'].window.fall_enabled)
                with patch.object(restarted.workers['Test'].thread,'is_alive',return_value=True):
                    with self.assertRaisesRegex(ValueError,'Stop the camera'): restarted.set_scene_config('Test')

    def test_rule_evidence_is_private_hashed_and_deduplicated(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); db = root/'storage/incidents.sqlite3'
            recorder = SceneEventRecorder(root,db,'Test',{'objects':'test'},config={'zone':None,'fall_enabled':False})
            candidate = {'kind':'intrusion','track_id':'1:1','start':0.,'end':.3,'object':person(),'reason':'Test rule'}
            event = recorder.save(candidate,'2026-10-03T00:00:00Z',(100,100))
            recorder.save(candidate,'2026-10-03T00:00:00Z',(100,100))
            self.assertEqual(recorder.saved_count,1)
            self.assertEqual(len(list_incidents(db)),1)
            self.assertEqual(sha256_file(root/event['evidence']['path']),event['evidence']['sha256'])
            from PIL import Image
            with Image.open(root/event['evidence']['path']) as image:
                self.assertTrue(set(image.convert('RGB').get_flattened_data()) <= {(12,16,28),(84,220,182)})

    def test_real_bytetrack_ids_are_camera_local_and_class_separated(self):
        from shared.evaluation import ROOT
        os.environ['YOLO_CONFIG_DIR'] = str(ROOT/'.ultralytics')
        os.environ['YOLO_AUTOINSTALL'] = 'false'
        import torch
        from ultralytics.engine.results import Boxes
        from edge.scene_tracker import SceneTracker
        boxes = Boxes(torch.tensor([[20.,20.,70.,70.,.9,0.],[20.,20.,70.,70.,.9,2.]]),(100,100))
        first, second = SceneTracker(), SceneTracker()
        before = first.update(boxes,0.,(100,100))
        second.update(boxes,0.,(100,100))
        after = first.update(boxes,.3,(100,100))
        self.assertEqual({o['track_id'] for o in before},{o['track_id'] for o in after})
        self.assertEqual(len({o['track_id'] for o in after}),2)
        self.assertEqual({o['class_name'] for o in after},{'person','car'})
        reset = first.update(boxes,2.,(100,100))
        self.assertFalse({o['track_id'] for o in before} & {o['track_id'] for o in reset})


class RoutingTests(unittest.TestCase):
    def test_services_deduplicate_independently_and_do_not_change_detector_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory)/'test.sqlite3'
            events = [{'event_id':kind,'incident_type':kind,'camera_id':'Test','mode':'test','location':{'label':'Test location'}}
                for kind in ('Suspected accident','Suspected fight','Possible fall','Suspected restricted-zone intrusion')]
            persist_events(db,events)
            for event in events: acknowledge(db,event['event_id'],'Reviewer')
            accident = 'Suspected accident'
            police, _ = create_simulated_request(db,accident,'Reviewer',request_type='police')
            ambulance, _ = create_simulated_request(db,accident,'Reviewer')
            self.assertNotEqual(police,ambulance)
            self.assertFalse(create_simulated_request(db,accident,'Again',request_type='police')[1])
            advance_simulation(db,police,'accepted','Test dispatcher')
            records = list_simulated_requests(db)
            self.assertEqual(next(r for r in records if r['request_id']==ambulance)['state'],'queued')
            create_simulated_request(db,'Possible fall','Reviewer')
            create_simulated_request(db,'Suspected restricted-zone intrusion','Reviewer',request_type='police')
            with self.assertRaisesRegex(ValueError,'Confirm your manual'):
                create_simulated_request(db,'Suspected fight','Reviewer',request_type='police',reviewed_type='Reviewer suspects mugging')
            create_simulated_request(db,'Suspected fight','Reviewer',request_type='police',reviewed_type='Reviewer suspects mugging',classification_confirmed=True)
            with self.assertRaisesRegex(ValueError,'not recommended'):
                create_simulated_request(db,'Suspected fight','Reviewer')
            create_simulated_request(db,'Suspected fight','Reviewer',medical_needed=True)
            self.assertTrue(all(not r['external_contacted'] for r in list_simulated_requests(db)))
            self.assertEqual(next(e for e in list_incidents(db) if e['event_id']=='Suspected fight')['incident_type'],'Suspected fight')

    def test_legacy_ambulance_requests_are_preserved_and_not_duplicated(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory)/'test.sqlite3'
            event = {'event_id':'old','incident_type':'Suspected accident','camera_id':'Test','location':{'label':'Test'}}
            persist_events(db,[event]); acknowledge(db,'old','Reviewer')
            payload = {'request_id':'legacy','event_id':'old','request_type':'ambulance','incident_type':'Suspected accident','external_contacted':False}
            with closing(sqlite3.connect(db)) as connection, connection:
                response_schema(connection)
                connection.execute('INSERT INTO simulated_requests VALUES (?,?,?,?,?)',('legacy','old','2026-10-03T00:00:00Z','queued',json.dumps(payload)))
                connection.execute('INSERT INTO simulated_request_updates VALUES (?,?,?,?)',('legacy','queued','Original','2026-10-03T00:00:00Z'))
            self.assertEqual(create_simulated_request(db,'old','Again'),('legacy',False))
            create_simulated_request(db,'old','Reviewer',request_type='police')
            advance_simulation(db,'legacy','accepted','Test dispatcher')
            self.assertEqual(len(list_simulated_requests(db)),2)
            self.assertEqual(next(r for r in list_simulated_requests(db) if r['request_id']=='legacy')['state'],'accepted')

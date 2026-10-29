import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from shared.traffic_rules import TrafficRules, validate_traffic_config
from shared.scene_events import SceneEventRecorder
from shared.alert_policy import LiveAlertGate
from shared.incidents import sha256_file
from shared.review import list_incidents, acknowledge
from shared.simulated_response import recommended_services, create_simulated_request, list_simulated_requests
from edge.live_monitor import CameraHub
from dashboard.alarm_panel import fresh_alerts
from streamlit.testing.v1 import AppTest
from auth_test_support import signed_in_app  # dashboard login gate (25 Oct 2026)

APP = Path(__file__).resolve().parents[1]/'dashboard/app.py'


def obj(x=.5, y=.7, key='1:1', label='car'):
    return {'track_id':key, 'class_name':label, 'box':[x-.025,y-.08,x+.025,y], 'score':.9, 'kind':'Tracked object'}


def config(**kwargs):
    return {'fixed_camera':True, 'lane':[0,0,1,1], 'crowd_zone':[0,0,1,1], **kwargs}


def crowd(t, conflicting=False):
    return [obj(x=.4+(1 if i%2 else -1)*.006*t if conflicting else .4+.006*t,
                y=.3+i*.03, key=f'p{i}', label='person') for i in range(8)]


class TrafficTests(unittest.TestCase):
    def test_stalled_timer_is_continuous_latched_and_movement_rearms(self):
        rules = TrafficRules(config(stalled_enabled=True,stalled_seconds=5.))
        events = []
        for i in range(18):
            found, report = rules.update(i*.3,[obj(x=.5+.0002*(i%2))],(1920,1080))
            events.extend(found)
        self.assertEqual([event['kind'] for event in events],['stalled'])
        self.assertGreaterEqual(events[0]['end']-events[0]['start'],5)
        self.assertEqual(report['stalled']['index'],100)
        for i in range(18,25):
            self.assertEqual(rules.update(i*.3,[obj()],(1920,1080))[0],[])
        _, report = rules.update(7.5,[obj(.7)],(1920,1080))
        self.assertEqual(report['stalled']['index'],0)
        for i in range(26,44):
            found, _ = rules.update(i*.3,[obj(.7)],(1920,1080))
            events.extend(found)
        self.assertEqual(len(events),2)

    def test_moving_outside_missing_or_gap_cannot_confirm_stalled(self):
        for situation in ('moving','outside','missing','gap','new_id'):
            rules = TrafficRules(config(stalled_enabled=True,stalled_seconds=5.,lane=[.2,.2,.8,.95]))
            for i in range(30):
                timestamp = i*.3 if situation!='gap' else i*1.
                objects = [obj(x=.3+i*.015)] if situation=='moving' else [obj(.9)] if situation=='outside' else [] if situation=='missing' and i%4==0 else [obj(key=str(i) if situation=='new_id' else '1:1')]
                self.assertEqual(rules.update(timestamp,objects,(100,100))[0],[],situation)

    def test_wrong_way_requires_opposite_direction_distance_and_continuity(self):
        warmup = TrafficRules(config(wrong_way_enabled=True, direction='Right'))
        self.assertIsNone(warmup.update(0, [obj()], (100,100))[1]['wrong_way']['index'])
        self.assertEqual(warmup.update(.3, [obj(.2)], (100,100))[0], [])
        for expected_sign, events_expected in ((-1,1),(1,0)):
            rules = TrafficRules(config(wrong_way_enabled=True,direction='Right',wrong_way_distance=.04))
            events=[]
            for i in range(9):
                found, _ = rules.update(i*.3,[obj(.5+expected_sign*i*.02)],(100,100))
                events.extend(found)
            self.assertEqual(len(events),events_expected)
        for mode in ('gap','jitter','outside'):
            rules = TrafficRules(config(wrong_way_enabled=True,direction='Right',lane=[.2,.2,.8,.95]))
            for i in range(10):
                self.assertEqual(rules.update(i*(1 if mode=='gap' else .3),[obj(.5-.02*i if mode=='gap' else .5+.0001*(i%2) if mode=='jitter' else .9)],(100,100))[0],[])

    def test_crowd_dense_orderly_is_not_a_stampede_and_conflict_needs_duration(self):
        orderly = TrafficRules(config(crowd_enabled=True))
        conflict = TrafficRules(config(crowd_enabled=True))
        events=[]
        for i in range(22):
            time=i*.3
            self.assertEqual(orderly.update(time,crowd(time),(100,100))[0],[])
            found, report = conflict.update(time,crowd(time,True),(100,100))
            events.extend(found)
        self.assertEqual(len(events),1)
        self.assertEqual(events[0]['kind'],'crowd')
        self.assertGreaterEqual(events[0]['end']-events[0]['start'],2)
        self.assertGreaterEqual(report['crowd']['index'],70)
        self.assertIn('Not people/m² or stampede probability',report['crowd']['reason'])
        self.assertEqual(orderly.update(6.6,crowd(6.6),(100,100))[1]['crowd']['index'],45)
        # Tracking loss never becomes a reassuring 0%.
        _, report = conflict.update(6.6,[obj(key='new',label='person')],(100,100))
        self.assertIsNone(report['crowd']['index'])
        self.assertEqual(report['crowd']['status'],'Insufficient data')

    def test_slow_wrong_way_accumulates_beyond_eight_samples_and_loss_resets_it(self):
        rules=TrafficRules(config(wrong_way_enabled=True,direction='Right'))
        events=[]
        for i in range(30):
            found,_=rules.update(i*.3,[obj(.8-.008*i)],(100,100))
            events.extend(found)
        self.assertEqual(len(events),1)
        self.assertGreater(events[0]['sample_count'],8)
        self.assertGreater(events[0]['end']-events[0]['start'],2.1)
        interrupted=TrafficRules(config(wrong_way_enabled=True,direction='Right'))
        for i in range(30):
            objects=[] if i%8==0 else [obj(.8-.008*i)]
            self.assertEqual(interrupted.update(i*.3,objects,(100,100))[0],[])

    def test_wrong_way_confirmation_latches_and_expected_movement_rearms(self):
        rules=TrafficRules(config(wrong_way_enabled=True,direction='Right'))
        events=[]
        positions=[.8-.008*i for i in range(30)]+[.568+.008*i for i in range(1,30)]+[.8-.008*i for i in range(1,30)]
        for i,x in enumerate(positions):
            found,_=rules.update(i*.3,[obj(x)],(100,100));events.extend(found)
        self.assertEqual(len(events),2)

    def test_crowd_clear_hysteresis_rearms_and_capacity_is_unknown(self):
        rules=TrafficRules(config(crowd_enabled=True))
        events=[]
        for i in range(16):
            found,_=rules.update(i*.3,crowd(i*.3,True),(100,100)); events.extend(found)
        for i in range(16,32): rules.update(i*.3,[],(100,100))
        for i in range(32,50):
            found,_=rules.update(i*.3,crowd(i*.3,True),(100,100)); events.extend(found)
        self.assertEqual(len(events),2)
        objects=[obj(key=str(i),label='person') for i in range(100)]
        _,report=rules.update(15,objects,(100,100))
        self.assertIsNone(report['crowd']['index'])

    def test_defaults_isolation_and_validation(self):
        disabled=TrafficRules()
        for i in range(25):
            events,report=disabled.update(i*.3,[obj()],(100,100))
            self.assertEqual(events,[])
            self.assertTrue(all(report[k]['index'] is None for k in ('stalled','wrong_way','crowd')))
        for bad in ({'stalled_enabled':True},{'crowd_count':3.2},{'direction':'North'},
                    {'stationary_tolerance':float('nan')},{'lane':[0,0,0,1]}):
            with self.assertRaises(ValueError):validate_traffic_config(bad)
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(Path(directory)/'db.sqlite3')}):
            hub=CameraHub();hub.add('A',0);hub.add('B',1)
            hub.set_scene_config('A',traffic=config(stalled_enabled=True))
            hub.set_scene_config('A',fall_enabled=True)  # Saving old controls preserves new rules.
            new=CameraHub();new.add('A',0);new.add('B',1)
            self.assertTrue(new.workers['A'].traffic_rules.config['stalled_enabled'])
            self.assertFalse(new.workers['B'].traffic_rules.config['stalled_enabled'])
            self.assertTrue(new.workers['A'].window.fall_enabled)
            with patch.object(hub.workers['A'].thread,'is_alive',return_value=True):
                with self.assertRaisesRegex(ValueError,'Stop the camera'):hub.set_scene_config('A',traffic=config())

    def test_crowd_evidence_hash_multiple_boxes_and_reviewed_police_route(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);database=root/'db.sqlite3'
            recorder=SceneEventRecorder(root,database,'Test',{'objects':'test'},location={'label':'Demo road'})
            objects=crowd(0)
            candidate={'kind':'crowd','track_id':'crowd-1','start':1.,'end':3.,'objects':objects,'object':objects[0],
                       'sample_count':8,'risk_index':85.,'reason':'Synthetic conflict','policy':'traffic-rules-v1'}
            event=recorder.save(candidate,'2026-10-08T00:00:00Z',(100,100))
            recorder.save(candidate,'2026-10-08T00:00:00Z',(100,100))
            self.assertEqual(recorder.saved_count,1)
            self.assertEqual(event['risk_index'],85)
            self.assertEqual(len(list_incidents(database)[0]['tracked_objects']),8)
            self.assertEqual(event['sample_count'],8)
            self.assertEqual(sha256_file(root/event['evidence']['path']),event['evidence']['sha256'])
            from PIL import Image
            with Image.open(root/event['evidence']['path']) as image:
                self.assertTrue(set(image.convert('RGB').get_flattened_data()) <= {(12,16,28),(84,220,182)})
            self.assertEqual(recommended_services(event['incident_type']),['police'])
            self.assertEqual(recommended_services(event['incident_type'],True),['police','ambulance'])
            with self.assertRaises(ValueError):create_simulated_request(database,event['event_id'],'Test',request_type='police')
            acknowledge(database,event['event_id'],'Test')
            create_simulated_request(database,event['event_id'],'Test',request_type='police')
            self.assertFalse(list_simulated_requests(database)[0]['external_contacted'])

    def test_alarm_confirmation_gap_dedup_and_stale_snapshot_filter(self):
        gate=LiveAlertGate()
        self.assertEqual(gate.update(10,'A',.7,.9,[]),[])
        alerts=gate.update(10.3,'A',.7,.9,[])
        self.assertEqual(len(alerts),2)
        self.assertEqual(len(gate.update(10.6,'A',.7,.9,[])),2)
        gate.update(11,'A',0,0,[])
        gate.update(12,'A',.7,.9,[])
        self.assertEqual(len(gate.update(13,'A',.7,.9,[])),2)  # gap breaks run
        self.assertEqual(len(gate.update(13.3,'A',.7,.9,[])),4)
        worker=SimpleNamespace(snapshot=lambda:{'status':'Monitoring','updated_at':13.3,'alerts':list(gate.alerts)})
        hub=SimpleNamespace(workers={'A':worker})
        self.assertEqual(len(fresh_alerts(hub,now=13.4)),2)
        self.assertEqual(fresh_alerts(hub,now=17),[])

    def test_alarm_exact_thresholds_confirm_twice_and_scene_candidate_triggers_immediately(self):
        gate=LiveAlertGate()
        self.assertEqual(gate.update(0,'Test',.6,.8,[]),[])
        alerts=gate.update(.3,'Test',.6,.8,[])
        self.assertEqual([alert['category'] for alert in alerts],['Suspected accident'])
        gate.update(.6,'Test',0,.801,[])
        alerts=gate.update(.9,'Test',0,.801,[])
        self.assertEqual([alert['category'] for alert in alerts],['Suspected accident','Suspected fight'])
        alerts=gate.update(1.2,'Test',0,0,[{'kind':'crowd'}])
        self.assertEqual(alerts[-1]['category'],'crowd candidate')

    def test_dashboard_opt_in_save_preserves_old_rules_and_survives_reload(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(Path(directory)/'db.sqlite3')}):
            app=signed_in_app(str(APP),default_timeout=10).run()
            next(item for item in app.checkbox if item.label=='Enable stalled-vehicle monitoring').check()
            next(item for item in app.button if item.label=='Save highway and crowd rules').click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any('Confirm a fixed camera' in item.value for item in app.error))
            next(item for item in app.checkbox if item.label=='This is a fixed camera (no panning or shaking)').check()
            next(item for item in app.checkbox if item.label=='Enable wrong-way monitoring').check()
            next(item for item in app.checkbox if item.label=='Enable experimental crowd-risk monitoring').check()
            next(item for item in app.button if item.label=='Save highway and crowd rules').click().run()
            self.assertFalse(app.exception)
            next(item for item in app.button if item.label=='Save scene rules').click().run()
            restarted=signed_in_app(str(APP),default_timeout=10).run()
            self.assertFalse(restarted.exception)
            for label in ('Enable stalled-vehicle monitoring','Enable wrong-way monitoring','Enable experimental crowd-risk monitoring'):
                self.assertTrue(next(item for item in restarted.checkbox if item.label==label).value)

    def test_dashboard_stale_indices_hidden_and_actual_worker_records_new_candidate(self):
        import numpy as np
        from unittest.mock import Mock
        from edge.live_monitor import CameraWorker
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ,{'ROAD_DEMO_DATABASE':str(Path(directory)/'db.sqlite3')}):
            root=Path(directory);db=root/'db.sqlite3'
            clock=[0.]
            frame=np.full((100,100,3),77,dtype=np.uint8)
            capture=Mock();capture.isOpened.return_value=True
            def read():
                clock[0]+=.3
                return (True,frame) if clock[0]<7 else (False,None)
            # Capture is .3s but worker samples .3125s apart, hence .6s rule observations.
            capture.read.side_effect=read
            models=Mock();models.infer.return_value=(0.,0.,[obj()])
            recorder=SceneEventRecorder(root,db,'Test',{'objects':'test'})
            with patch('edge.live_monitor.time.monotonic',side_effect=lambda:clock[0]):
                worker=CameraWorker('Test',0,models,capture_factory=lambda source:capture,
                    scene_config={'zone':None,'fall_enabled':False,'traffic':config(stalled_enabled=True,stalled_seconds=5.)},scene_recorder=recorder)
                worker.run()
                snapshot=worker.snapshot()
            self.assertEqual(recorder.saved_count,1)
            self.assertEqual(list_incidents(db)[0]['incident_type'],'Possible stalled vehicle')
            self.assertIsNone(snapshot['traffic_report'])
            self.assertEqual(snapshot['alerts'],[])
            self.assertTrue(any(row['stalled_index']==100 for row in snapshot['history']))
            # Render the stopped camera: stale history may remain, current indices must be unavailable.
            hub=CameraHub();hub.workers['Test']=worker
            app=signed_in_app(str(APP),default_timeout=10)
            app.session_state['camera_hub']=hub
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(next(item for item in app.metric if item.label=='Stalled timer').value,'—')

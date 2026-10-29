import copy
from pathlib import Path
import tempfile
import unittest

from edge.check_fall_workflow import replay_candidate_packets, validate_rows, verify_confirmation_evidence
from shared.incidents import sha256_file
from shared.review import acknowledge, list_incidents
from shared.scene_events import SceneEventRecorder


def person(shoulder, hip):
    points=[[.5,.5,.9] for _ in range(17)]
    for i in (5,6):points[i]=[*shoulder,.9]
    for i in (11,12):points[i]=[*hip,.9]
    return {'track_id':'one','box':[.1,.1,.9,.9],'keypoints':points}


class FallWorkflowTests(unittest.TestCase):
    def test_alarm_packets_follow_rule_confirmation_without_early_or_repeated_ids(self):
        upright=person((.5,.3),(.5,.5));falling=person((.3,.65),(.6,.66))
        raw={'samples':[{'time_seconds':t,'people':[p]} for t,p in
                        ((0,upright),(.3,falling),(.6,falling),(.9,falling))]}
        candidates,packets=replay_candidate_packets(raw,(640,480))
        self.assertEqual(len(candidates),1)
        self.assertEqual(candidates[0]['end'],.6)
        self.assertEqual(packets[0]['alerts'],[])
        self.assertEqual(packets[1]['alerts'],[])
        self.assertEqual(packets[2]['alerts'][0]['category'],'fall candidate')
        self.assertEqual(packets[2]['alerts'],packets[3]['alerts'])
        quiet={'samples':[{'time_seconds':t,'people':[]} for t in (0,.3,.6)]}
        candidates,packets=replay_candidate_packets(quiet,(640,480))
        self.assertEqual(candidates,[])
        self.assertTrue(all(not p['alerts'] for p in packets))

    def test_missing_duplicate_clock_and_fabricated_event_inputs_fail_closed(self):
        times=[i/30 for i in range(60)]
        clip={'id':'fall','source_sha256':'source','source_times_seconds':times,
              'frame_count':60,'size_hw':[480,640],'labels':{'fall':True}}
        raw={'id':'fall','policy':'script-default-stride3','source_sha256':'source',
             'decoded_frames':60,'sampled_frames':20,'fall_reference':True,
             'usable_person_observations':0,'no_usable_pose_samples':20,'events':[],
             'samples':[{'frame_number':i+1,'time_seconds':times[i],'people':[]} for i in range(0,60,3)]}
        result={'baseline_reproduced':True,'external_alerts':'disabled',
                'parameters':{'sampling':['script-default-stride3']},
                'clips':[{'id':'fall','policy':'script-default-stride3','source_sha256':'source',
                          'fall_reference':True,'events':{'baseline':[],'torso_experiment':[]}}]}
        for key in ('live_settings_modified','checkpoint_modified','training_performed',
                    'camera_started','production_database_modified'):result[key]=False
        validate_rows(result,{'clips':[clip]},{'clips':[raw]})
        for kind in ('missing','duplicate','clock','fabricated'):
            report,numeric=copy.deepcopy(result),{'clips':[copy.deepcopy(raw)]}
            if kind=='missing':numeric['clips']=[]
            if kind=='duplicate':numeric['clips'].append(copy.deepcopy(raw))
            if kind=='clock':numeric['clips'][0]['samples'][0]['time_seconds']=.01
            if kind=='fabricated':report['clips'][0]['events']['torso_experiment']=[{'kind':'fall'}]
            with self.assertRaises(ValueError):validate_rows(report,{'clips':[clip]},numeric)

    def test_confirmation_evidence_and_review_remain_offline_and_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);database=root/'incidents.sqlite3'
            recorder=SceneEventRecorder(root,database,'OFFLINE',{'pose':'test'},
                config={'source_path':'research.zip','sampling_policy':'offline'},mode='offline video replay')
            candidate={'kind':'fall','track_id':'one','start':.3,'end':.6,
                       'object':{'box':[.2,.2,.8,.8]},'reason':'test confirmation','policy':'offline-torso-fall-v1'}
            event=recorder.save(candidate,'2026-10-14T00:00:00Z',(640,480))
            recorder.save(candidate,'2026-10-14T00:00:00Z',(640,480))
            self.assertEqual(recorder.saved_count,1)
            check=verify_confirmation_evidence(root,event)
            self.assertEqual(check['gif_frames'],1)
            self.assertTrue(check['tampered_copy_rejected'])
            self.assertEqual(sha256_file(root/event['evidence']['path']),event['evidence']['sha256'])
            self.assertTrue(acknowledge(database,event['event_id'],'Automated test'))
            self.assertFalse(acknowledge(database,event['event_id'],'Duplicate'))
            reloaded=list_incidents(database)
            self.assertEqual(len(reloaded),1)
            self.assertEqual(reloaded[0]['mode'],'offline video replay')
            self.assertEqual(reloaded[0]['scene_config']['source_path'],'research.zip')
            self.assertEqual(reloaded[0]['acknowledgement']['reviewer'],'Automated test')
            self.assertEqual(reloaded[0]['emergency_request_status'],'Not submitted')

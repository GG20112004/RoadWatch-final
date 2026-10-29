import unittest
from edge.rules_demo import DemoRules, DEFAULT_POLYGON, LABEL, inside_polygon


def obj(key,x,y=.5,kind='person',width=.10,height=.20,points=None):
    r=dict(track_id=str(key),class_name=kind,box=[x-width/2,y-height/2,x+width/2,y+height/2])
    if points is not None:r['keypoints']=points
    return r


class DemoRulesTests(unittest.TestCase):
    def test_opt_in_and_invalid_clock(self):
        rule=DemoRules();self.assertEqual(rule.update(0,[],(640,360)),[])
        with self.assertRaises(ValueError):rule.update(0,[],(640,360))
        with self.assertRaises(ValueError):DemoRules(['accident'])

    def test_polygon_edges_and_zone_dwell_are_explicit(self):
        self.assertTrue(inside_polygon((.3,.4),DEFAULT_POLYGON));self.assertFalse(inside_polygon((.1,.5),DEFAULT_POLYGON))
        rule=DemoRules(['restricted_zone']);rows=[rule.update(i/5,[obj(1,.45)],(1000,1000))[0] for i in range(8)]
        self.assertEqual(sum(r['alarm'] for r in rows),1)
        self.assertFalse(rows[4]['alarm']);self.assertTrue(rows[5]['alarm'])
        self.assertTrue(all(r['status']==LABEL for r in rows))

    def test_track_loss_does_not_preserve_zone_dwell(self):
        rule=DemoRules(['restricted_zone'])
        for i in range(5):rule.update(i/5,[obj(1,.45)],(640,360))
        rule.update(1,[],(640,360))
        self.assertFalse(rule.update(1.2,[obj(1,.45)],(640,360))[0]['alarm'])

    def test_stationary_needs_same_track_and_other_moving_vehicles(self):
        rule=DemoRules(['stopped_vehicle'],stationary_seconds=5)
        alarms=[]
        for i in range(30):
            t=i/5;rows=[obj('s',.5,kind='car'),obj('a',.1+t*.02,kind='car'),obj('b',.8-t*.03,kind='truck')]
            if rule.update(t,rows,(640,360))[0]['alarm']:alarms.append(t)
        self.assertEqual(alarms,[5.])
        quiet=DemoRules(['stopped_vehicle'],stationary_seconds=5)
        self.assertFalse(any(quiet.update(i/5,[obj(1,.5,kind='car')],(640,360))[0]['alarm'] for i in range(35)))

    def test_camera_motion_and_missing_tracks_reset_stationary_timer(self):
        rule=DemoRules(['stopped_vehicle'],stationary_seconds=5)
        for i in range(24):rule.update(i/5,[obj(1,.5,kind='car')],(640,360))
        self.assertIsNone(rule.update(4.8,[],(640,360),camera_motion=.2)[0]['index'])
        row=rule.update(5,[obj(1,.5,kind='car')],(640,360))[0]
        self.assertEqual(row['longest_stationary_seconds'],0)

    def test_fall_requires_upright_then_horizontal_hold_and_reliable_pose(self):
        def person(horizontal):
            p=[[.45,.4,.9] for _ in range(17)]
            for i in [5,6]:p[i]=[.44,.55,.9] if horizontal else [.45,.3,.9]
            for i in [11,12]:p[i]=[.60,.55,.9] if horizontal else [.45,.45,.9]
            return dict(track_id='p',class_name='person',box=[.38,.5,.68,.6] if horizontal else [.4,.2,.5,.6],keypoints=p)
        rule=DemoRules(['fall']);rule.update(0,[person(False)],(1000,1000))
        rows=[rule.update(t,[person(True)],(1000,1000))[0] for t in [.2,.4,.6,.8,1.]]
        self.assertEqual(sum(r['alarm'] for r in rows),1);self.assertTrue(rows[3]['alarm'])
        no_transition=DemoRules(['fall'])
        self.assertFalse(any(no_transition.update(i/5,[person(True)],(1000,1000))[0]['alarm'] for i in range(10)))
        missing=DemoRules(['fall']);self.assertIsNone(missing.update(0,[obj('p',.5)],(640,360))[0]['index'])

    def test_crowd_requires_count_density_baseline_and_sustained_motion(self):
        rule=DemoRules(['crowd_risk']);alarms=[]
        for i in range(12):
            t=i/5;offset=i*.001 if i<7 else .006+(i-6)*.02
            row=rule.update(t,[obj(k,.12+k*.20+offset) for k in range(4)],(1000,1000))[0]
            if row['alarm']:alarms.append(t)
        self.assertTrue(alarms)
        quiet=DemoRules(['crowd_risk'])
        self.assertFalse(any(quiet.update(i/5,[obj(k,.12+k*.20) for k in range(4)],(1000,1000))[0]['alarm'] for i in range(20)))

    def test_mugging_needs_approach_encounter_then_flee_not_overlap_alone(self):
        rule=DemoRules(['mugging']);rows=[]
        positions=[(.2,.8),(.3,.7),(.4,.6),(.43,.57),(.44,.56),(.45,.55),(.3,.7)]
        for i,(a,b) in enumerate(positions):rows.append(rule.update(i/5,[obj(1,a),obj(2,b)],(1000,1000))[0])
        self.assertTrue(rows[-1]['alarm']);self.assertIn('WEAK',rows[-1]['reason'])
        overlap=DemoRules(['mugging'])
        self.assertFalse(any(overlap.update(i/5,[obj(1,.48),obj(2,.52)],(1000,1000))[0]['alarm'] for i in range(15)))

    def test_no_models_or_probability_claim_in_rule_results(self):
        rows=DemoRules(['crowd_risk','mugging']).update(0,[],(640,360))
        self.assertTrue(all(not r['alarm'] and r['status']==LABEL for r in rows))
        self.assertIsNone(rows[0]['index']);self.assertIn('not stampede',rows[0]['reason'])


if __name__=='__main__':unittest.main()

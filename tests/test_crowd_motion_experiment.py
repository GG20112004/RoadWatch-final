import math
import unittest

from shared.crowd_motion_experiment import AxialCrowdExperiment
from shared.traffic_rules import TrafficRules


class CrowdMotionExperimentTests(unittest.TestCase):
    def test_axial_comparison_ignores_benign_counterflow_but_live_rule_is_unchanged(self):
        velocities=[(.006,0),(-.006,0)]*4
        self.assertAlmostEqual(TrafficRules._direction_disagreement(velocities),1.)
        self.assertAlmostEqual(AxialCrowdExperiment._direction_disagreement(velocities),0.)
        self.assertAlmostEqual(AxialCrowdExperiment._direction_disagreement([(0,.006),(0,-.006)]*4),0.)

    def test_generated_diverse_motion_confirms_and_opposed_streams_remain_quiet(self):
        cfg={'fixed_camera':True,'crowd_enabled':True,'crowd_zone':[0,0,1,1]}
        for diverse in (False,True):
            rules=AxialCrowdExperiment(cfg);events=[]
            for n in range(22):
                t=n*.3;objects=[]
                for i in range(8):
                    angle=i*math.pi/4 if diverse else (i%2)*math.pi
                    x=.4+.006*t*math.cos(angle);y=.4+.006*t*math.sin(angle)+i*.015
                    objects.append({'track_id':str(i),'class_name':'person','box':[x-.025,y-.08,x+.025,y]})
                found,_=rules.update(t,objects,(100,100));events+=found
            self.assertEqual(len(events),1 if diverse else 0)

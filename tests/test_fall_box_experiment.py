import unittest
from shared.fall_box_experiment import BoxCollapseExperiment


def person(box,angle_horizontal=False,identifier='one',confidence=.9):
    points=[[.5,.5,confidence] for _ in range(17)]
    for i in (5,6): points[i]=[.3,.6,confidence] if angle_horizontal else [.5,.25,confidence]
    for i in (11,12): points[i]=[.6,.65,confidence] if angle_horizontal else [.5,.45,confidence]
    return {'box':box,'track_id':identifier,'class_name':'person','keypoints':points}


class BoxFallTests(unittest.TestCase):
    def test_clipped_anchor_shortcut_is_rejected_by_border_guard(self):
        loose,guard=BoxCollapseExperiment(True),BoxCollapseExperiment(False)
        tall=person([.4,0,.6,.99]);low=person([.25,.6,.75,.85],True)
        for rules in (loose,guard):
            rules.update(0,[tall],(640,480));rules.update(.1,[tall],(640,480))
            self.assertEqual(rules.update(.2,[low],(640,480)),[])
        self.assertTrue(loose.update(.3,[low],(640,480))[0]['anchor_clipped'])
        self.assertEqual(guard.update(.3,[low],(640,480)),[])

    def test_already_low_pose_and_one_observation_do_not_confirm(self):
        low=person([.25,.6,.75,.85],True)
        rules=BoxCollapseExperiment(False)
        for t in (0,.1,.2):self.assertEqual(rules.update(t,[low],(640,480)),[])
        tall=person([.4,.1,.6,.9]);rules=BoxCollapseExperiment(False)
        rules.update(0,[tall],(640,480))
        for t in (.1,.2): self.assertEqual(rules.update(t,[low],(640,480)),[])

    def test_missing_track_gap_low_pose_and_identity_cannot_fake_confirmation(self):
        tall=person([.4,.1,.6,.9]);low=person([.25,.6,.75,.85],True)
        for mode in ('missing','gap','other','low_quality'):
            rules=BoxCollapseExperiment(False)
            rules.update(0,[tall],(640,480));rules.update(.1,[tall],(640,480))
            if mode=='missing': rules.update(.2,[],(640,480))
            target={**low,'track_id':'other'} if mode=='other' else low
            if mode=='low_quality':target=person(low['box'],True,confidence=.1)
            start=1 if mode=='gap' else .3
            for t in (start,start+.1):self.assertEqual(rules.update(t,[target],(640,480)),[])

    def test_duplicate_ids_and_invalid_boxes_fail_explicitly(self):
        rules=BoxCollapseExperiment()
        item=person([.4,.1,.6,.9])
        with self.assertRaises(ValueError):rules.update(0,[item,item],(640,480))
        with self.assertRaises(ValueError):BoxCollapseExperiment().update(0,[person([0,0,0,1])],(640,480))

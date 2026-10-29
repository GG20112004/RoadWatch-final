import unittest

from shared.experimental_fall_rules import TorsoFallRules
from shared.scene_rules import SceneRules


def person(shoulder,hip,identifier='one',confidence=.9):
    points = [[.5,.5,confidence] for _ in range(17)]
    for i in (5,6): points[i]=[*shoulder,confidence]
    for i in (11,12): points[i]=[*hip,confidence]
    return {'track_id':identifier,'class_name':'person','box':[.1,.1,.9,.9],'keypoints':points}


class TorsoFallTests(unittest.TestCase):
    def test_seated_scale_confirms_only_after_two_horizontal_observations(self):
        old,new = SceneRules(fall_enabled=True),TorsoFallRules()
        upright = person((.5,.3),(.5,.5))
        falling = person((.3,.65),(.6,.66))
        old.update(0,[upright],(640,480)); new.update(0,[upright],(640,480))
        self.assertEqual(new.update(.3,[falling],(640,480)),[])
        self.assertEqual(old.update(.3,[falling],(640,480)),[])
        self.assertEqual(old.update(.6,[falling],(640,480)),[])
        self.assertEqual(len(new.update(.6,[falling],(640,480))),1)

    def test_crouch_and_already_horizontal_do_not_establish_fall(self):
        crouch = TorsoFallRules()
        for t in (0,.2,.4,.6):
            self.assertEqual(crouch.update(t,[person((.5,.3+t*.4),(.5,.5+t*.4))],(640,480)),[])
        lying = TorsoFallRules()
        for t in (0,.2,.4):
            self.assertEqual(lying.update(t,[person((.3,.65),(.6,.66))],(640,480)),[])

    def test_missing_pose_gap_and_different_person_cannot_reuse_anchor(self):
        upright,falling=person((.5,.3),(.5,.5)),person((.3,.65),(.6,.66))
        for mode in ('missing','gap','other','low_quality'):
            rules=TorsoFallRules(); rules.update(0,[upright],(640,480))
            if mode=='missing': rules.update(.1,[],(640,480))
            if mode=='low_quality': rules.update(.1,[person((.5,.3),(.5,.5),confidence=.1)],(640,480))
            target={**falling,'track_id':'two'} if mode=='other' else falling
            first=1 if mode=='gap' else .2
            for t in (first,first+.2): self.assertEqual(rules.update(t,[target],(640,480)),[])

    def test_collapsed_and_nonfinite_torso_cannot_be_an_anchor(self):
        for shoulder,hip in (((.5,.5),(.5,.5)),((float('nan'),.3),(.5,.5))):
            rules=TorsoFallRules()
            rules.update(0,[person(shoulder,hip)],(640,480))
            for t in (.2,.4): self.assertEqual(rules.update(t,[person((.3,.65),(.6,.66))],(640,480)),[])

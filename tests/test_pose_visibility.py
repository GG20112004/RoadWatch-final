import unittest
from shared.pose_visibility import person_border_coverage


class PoseVisibilityTests(unittest.TestCase):
    def test_only_tracked_people_contribute_to_border_hint(self):
        boxes=[{'track_id':'person','class_name':'person','box':[.2,0,.6,.9]},
               {'track_id':'car','class_name':'car','box':[0,0,1,1]},
               {'kind':'Accident region','box':[0,0,1,1]}]
        result=person_border_coverage(boxes)
        self.assertEqual(result['tracked_people'],1)
        self.assertEqual(result['border_tracks'],['person'])

    def test_bad_coordinates_are_unavailable_not_a_clear_visibility_claim(self):
        rows=[{'track_id':'bad','class_name':'person','box':[.1,.2,float('nan'),.8]},
              {'track_id':'inside','class_name':'person','box':[.2,.2,.8,.8]}]
        result=person_border_coverage(rows)
        self.assertEqual(result['border_tracks'],[])
        self.assertEqual(result['unavailable_tracks'],['bad'])

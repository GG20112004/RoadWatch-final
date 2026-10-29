import unittest

from shared.detrac_data import score_frame
from shared.tracker_comparison import PairedIdentityCheck, difficult_targets


def targets():
    return [{'track_id':1,'box':[0,0,20,20],'annotated_occlusion':False},
            {'track_id':2,'box':[10,0,30,20],'annotated_occlusion':True}]


class TrackerComparisonTests(unittest.TestCase):
    def test_two_overlapping_vehicles_remain_two_scored_objects(self):
        ground = targets()
        overlap,occluded = difficult_targets(ground)
        self.assertEqual(overlap,{1,2})
        self.assertEqual(occluded,{2})
        predictions = [{'box':t['box'],'score':.9,'track_id':'pred-'+str(t['track_id'])} for t in ground]
        scored = score_frame(ground,predictions,[])
        self.assertEqual((scored['tp'],scored['fn']),(2,0))
        self.assertEqual(len({p['prediction']['track_id'] for p in scored['pairs']}),2)
        self.assertEqual(score_frame(ground,predictions[:1],[])['fn'],1)

    def test_common_pair_counts_reveal_swaps_but_exclude_missing_matches(self):
        paired = PairedIdentityCheck()
        paired.update(0,targets(),{'baseline':{1:'a',2:'b'},'iou_matching':{1:'x',2:'y'}})
        paired.update(8,targets(),{'baseline':{1:'a',2:'b'},'iou_matching':{1:'y',2:'x'}})
        self.assertEqual(paired.summary()['overlap_or_occluded'],
                         {'common_adjacent_pairs':2,'baseline_id_changes':0,'iou_matching_id_changes':2})
        paired.update(16,targets(),{'baseline':{1:'a'},'iou_matching':{1:'y',2:'x'}})
        self.assertEqual(paired.summary()['all']['common_adjacent_pairs'],3)

    def test_sampling_gaps_and_duplicate_identity_assignments_are_not_scored(self):
        paired = PairedIdentityCheck()
        matched = {'baseline':{1:'a',2:'b'},'iou_matching':{1:'x',2:'y'}}
        paired.update(0,targets(),matched)
        paired.update(16,targets(),matched)
        self.assertEqual(paired.summary()['all']['common_adjacent_pairs'],0)
        with self.assertRaises(ValueError):
            paired.update(24,targets(),{'baseline':{1:'a',2:'a'},'iou_matching':{1:'x',2:'y'}})

import copy
import unittest

from edge.compare_pose_falls import paired_replay,validate_pose_cache


class PoseFallCacheTests(unittest.TestCase):
    def test_missing_samples_changed_clocks_or_labels_cannot_be_quiet_replays(self):
        clip={'source_times_seconds':[i/30 for i in range(60)],'frame_count':60,'labels':{'fall':True}}
        row={'policy':'script-default-stride3','decoded_frames':60,'sampled_frames':20,'fall_reference':True,
             'samples':[{'frame_number':i+1,'time_seconds':i/30} for i in range(0,60,3)]}
        validate_pose_cache(row,clip)
        for kind in ('missing','clock','label','decode'):
            altered=copy.deepcopy(row)
            if kind=='missing': altered['samples'].pop()
            if kind=='clock': altered['samples'][0]['time_seconds']=.01
            if kind=='label': altered['fall_reference']=False
            if kind=='decode': altered['decoded_frames']=59
            with self.assertRaises(ValueError): validate_pose_cache(altered,clip)

    def test_inconsistent_original_candidate_claim_is_rejected(self):
        row={'samples':[{'time_seconds':0,'people':[]},{'time_seconds':.1,'people':[]}],
             'events':[{'kind':'fall','track_id':'nonexistent','start':0,'end':.1}]}
        with self.assertRaisesRegex(ValueError,'reproduce'): paired_replay(row,(640,480))

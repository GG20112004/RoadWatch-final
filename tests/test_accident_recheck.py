import copy
import unittest

from shared.accident_recheck import reference_grid,score_summary,validate_paired_samples


class AccidentRecheckTests(unittest.TestCase):
    def test_incomplete_duplicate_clock_or_changed_label_baseline_is_rejected(self):
        clip={'source_sha256':'source','source_group':'original','labels':{'accident':True,'fight':None}}
        saved={**clip,'status':'complete','source_fps':30.,'duration_seconds':1.,'sampled_frames':4,
               'samples':[{'video_time_seconds':i/30,'accident':0.} for i in (0,9,18,27)],
               'predictions':{'accident':False}}
        self.assertEqual(reference_grid(clip,saved)['indices'],[0,9,18,27])
        for kind in ('missing','duplicate','label','prediction','duration'):
            changed=copy.deepcopy(saved)
            if kind=='missing':changed['samples'].pop()
            if kind=='duplicate':changed['samples'][1]['video_time_seconds']=0.
            if kind=='label':changed['labels']['accident']=False
            if kind=='prediction':changed['predictions']['accident']=True
            if kind=='duration':changed['duration_seconds']=1.01
            with self.assertRaises(ValueError):reference_grid(clip,changed)

    def test_single_high_score_does_not_become_a_candidate_or_latency_claim(self):
        single=score_summary([{'video_time_seconds':0.,'score':.95},{'video_time_seconds':.3,'score':.1}])
        self.assertFalse(single['prediction']);self.assertIsNone(single['first_confirmation_seconds'])
        pair=score_summary([{'video_time_seconds':0.,'score':.6},{'video_time_seconds':.3,'score':.6}])
        self.assertTrue(pair['prediction']);self.assertEqual(pair['first_confirmation_seconds'],.3)
        gap=score_summary([{'video_time_seconds':0.,'score':.9},{'video_time_seconds':.8,'score':.9}])
        self.assertIsNone(gap['prediction']);self.assertIsNone(gap['first_confirmation_seconds'])
        self.assertIn('not verified incident onset',pair['meaning'])

    def test_only_identical_frames_with_reproduced_existing_scores_can_be_paired(self):
        reference=[{'video_time_seconds':0.,'accident':.2},{'video_time_seconds':.3,'accident':.5}]
        old=[{'video_time_seconds':s['video_time_seconds'],'score':s['accident']+1e-6} for s in reference]
        candidate=[{'video_time_seconds':s['video_time_seconds'],'score':.9} for s in reference]
        self.assertLess(validate_paired_samples(reference,old,candidate),1e-4)
        altered=copy.deepcopy(candidate);altered[1]['video_time_seconds']=.31
        with self.assertRaises(ValueError):validate_paired_samples(reference,old,altered)
        altered=copy.deepcopy(old);altered[0]['score']+=.001
        with self.assertRaises(ValueError):validate_paired_samples(reference,altered,candidate)
        altered=copy.deepcopy(candidate);altered[0]['score']=float('nan')
        with self.assertRaises(ValueError):validate_paired_samples(reference,old,altered)

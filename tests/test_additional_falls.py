import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from edge.check_additional_falls import summarize,reference_coverage
from edge.prepare_additional_falls import freeze_plan


class AdditionalFallTests(unittest.TestCase):
    def test_rule_or_selection_change_cannot_silently_reuse_frozen_plan(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'frozen-plan.json'
            with patch('edge.prepare_additional_falls.DIRECTORY',Path(directory)), \
                 patch('edge.prepare_additional_falls.FREEZE',path), \
                 patch('edge.prepare_additional_falls.sha256_file',return_value='initial-rule'):
                original=freeze_plan()
                self.assertEqual(freeze_plan(),original)
                with patch('edge.prepare_additional_falls.sha256_file',return_value='changed-rule'):
                    with self.assertRaises(ValueError): freeze_plan()
                altered={**original,'plan':['adl-01']}
                path.write_text(json.dumps(altered),encoding='utf-8')
                with self.assertRaises(ValueError): freeze_plan()

    def test_operational_misses_and_control_warnings_are_separate_from_coverage(self):
        rows=[{'fall_reference':True,'events':{'baseline':[],'torso_experiment':[]},'no_usable_pose_samples':10},
              {'fall_reference':False,'events':{'baseline':[],'torso_experiment':[{'kind':'fall'}]},'no_usable_pose_samples':2}]
        summary=summarize(rows,'torso_experiment')
        self.assertEqual(summary['falls_without_candidate'],1)
        self.assertEqual(summary['daily_activity_warnings'],1)
        self.assertEqual(summary['samples_without_usable_pose'],12)
        self.assertNotIn('accuracy',summary)

    def test_missing_poses_do_not_count_as_observed_lying_controls(self):
        clip={'depth_posture_reference':[{'frame_number':1,'depth_posture':-1},
              {'frame_number':2,'depth_posture':1},{'frame_number':3,'depth_posture':1}]}
        row={'samples':[{'frame_number':1,'people':[{'usable_pose':True}]},
             {'frame_number':2,'people':[]},{'frame_number':3,'people':[{'usable_pose':False}]}]}
        coverage=reference_coverage(row,clip)
        self.assertEqual(coverage['depth_lying_reference_samples'],2)
        self.assertEqual(coverage['depth_lying_reference_samples_with_usable_pose'],0)

    def test_multiple_usable_people_do_not_inflate_sample_coverage(self):
        clip={'depth_posture_reference':[{'frame_number':1,'depth_posture':1}]}
        row={'samples':[{'frame_number':1,'people':[{'usable_pose':True},{'usable_pose':True}]}]}
        self.assertEqual(reference_coverage(row,clip)['depth_lying_reference_samples_with_usable_pose'],1)

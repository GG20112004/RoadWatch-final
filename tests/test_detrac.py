"""Checks for annotation exclusions and one-to-one vehicle scoring."""
from pathlib import Path
import tempfile
import unittest

import numpy as np
import torch

from shared.detrac_data import (frame_labels, ignored_fraction, read_sequence,
                               score_frame, summarize, training_image)
from edge.detrac_ignore_loss import IgnoreBCE, mapped_regions, supervised_anchors
from edge.evaluate_detrac import select_training_threshold


class DetracTests(unittest.TestCase):
    def test_xml_clipping_truncation_and_original_track_ids(self):
        xml = '''<sequence name="MVI_1"><sequence_attribute sence_weather="rainy"/>
        <ignored_region><box left="60" top="0" width="40" height="100"/></ignored_region>
        <frame num="1"><target_list>
        <target id="7"><box left="-10" top="20" width="40" height="40"/>
        <attribute vehicle_type="van" truncation_ratio="0.2"/>
        <occlusion><region_overlap left="0" top="20" width="10" height="10"/></occlusion></target>
        <target id="8"><box left="0" top="0" width="10" height="10"/>
        <attribute vehicle_type="bus" truncation_ratio="0.6"/></target>
        </target_list></frame></sequence>'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'sample.xml'
            path.write_text(xml, encoding='utf-8')
            seq = read_sequence(path, 'MVI_1')
            targets, ignored = frame_labels(seq, 1, 100, 100)
            self.assertEqual(targets[0]['track_id'], 7)
            self.assertEqual(targets[0]['box'], [0., 20., 30., 60.])
            self.assertTrue(targets[0]['annotated_occlusion'])
            self.assertEqual(len(targets), 1)
            self.assertIn([0., 0., 10., 10.], ignored)
            with self.assertRaises(ValueError):
                read_sequence(path, 'MVI_2')
            path.write_text(xml.replace('vehicle_type="van"', 'vehicle_type="person"'), encoding='utf-8')
            with self.assertRaises(ValueError):
                read_sequence(path)

    def test_entity_declarations_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'sample.xml'
            path.write_text('<!DOCTYPE sequence [<!ENTITY test "x">]><sequence name="x"/>')
            with self.assertRaises(ValueError):
                read_sequence(path)

    def test_duplicate_detections_cannot_match_one_target_twice(self):
        targets = [{'box': [0, 0, 10, 10], 'track_id': 3, 'annotated_occlusion': True}]
        predictions = [{'box': [0, 0, 10, 10], 'score': .8},
                       {'box': [0, 0, 10, 10], 'score': .9}]
        row = score_frame(targets, predictions, [])
        self.assertEqual((row['tp'], row['fp'], row['fn']), (1, 1, 0))
        self.assertEqual(row['pairs'][0]['prediction']['score'], .9)
        self.assertEqual(row['matched_occluded_boxes'], 1)

    def test_ignored_overlap_union_and_match_before_ignore(self):
        ignored = [[0, 0, 4, 10], [2, 0, 6, 10]]
        self.assertAlmostEqual(ignored_fraction([0, 0, 10, 10], ignored), .6)
        predictions = [{'box': [0, 0, 10, 10], 'score': .9}]
        empty = score_frame([], predictions, ignored)
        self.assertEqual((empty['fp'], empty['ignored_predictions']), (0, 1))
        targets = [{'box': [0, 0, 10, 10], 'track_id': 1, 'annotated_occlusion': False}]
        row = score_frame(targets, predictions, ignored)
        self.assertEqual((row['tp'], row['ignored_predictions']), (1, 0))

    def test_training_mask_preserves_labelled_vehicle_pixels(self):
        image = np.full((10, 10, 3), 200, dtype=np.uint8)
        targets = [{'box': [3, 3, 6, 6]}]
        result = training_image(image, targets, [[0, 0, 8, 8]])
        self.assertTrue((result[3:6, 3:6] == 200).all())
        self.assertTrue((result[:3, :3] == 0).all())
        self.assertTrue((result[8:, 8:] == 200).all())
        self.assertTrue((image == 200).all())

    def test_missing_vehicles_and_summary_denominators(self):
        targets = [{'box': [0, 0, 10, 10], 'track_id': 1, 'annotated_occlusion': True},
                   {'box': [20, 20, 30, 30], 'track_id': 2, 'annotated_occlusion': False}]
        row = score_frame(targets, [{'box': [0, 0, 10, 10], 'score': .9}], [])
        summary = summarize([row])
        self.assertEqual((summary['precision'], summary['recall'], summary['occluded_recall']), (1., .5, 1.))
        self.assertIsNone(summarize([])['recall'])
        self.assertIsNone(summarize([])['precision'])

    def test_ignore_loss_zeroes_only_unlabelled_negative_gradients(self):
        points = torch.tensor([[5., 5.], [25., 25.], [50., 50.], [75., 75.]])
        mask = supervised_anchors(points, [[0, 0, 60, 60]], [[20, 20, 30, 30]])
        self.assertEqual(mask.tolist(), [False, True, False, True])
        logits = torch.zeros((1, 4, 1), requires_grad=True)
        targets = torch.tensor([[[0.], [0.], [.8], [0.]]])
        criterion = IgnoreBCE()
        criterion.mask = mask.unsqueeze(0)
        criterion(logits, targets).sum().backward()
        self.assertEqual(logits.grad[0, 0, 0].item(), 0.)
        self.assertGreater(logits.grad[0, 1, 0].item(), 0.)
        self.assertLess(logits.grad[0, 2, 0].item(), 0.)
        self.assertGreater(logits.grad[0, 3, 0].item(), 0.)
        criterion.mask = None
        with self.assertRaises(ValueError):
            criterion(logits, targets)

    def test_ignore_regions_follow_anisotropic_resize_and_letterbox(self):
        result = mapped_regions([[12, 30, 60, 90]], ((.5, 2 / 3), (0, 140)))
        self.assertEqual(result, [[8., 155., 40., 185.]])

    def test_threshold_selection_uses_training_metric_and_fixed_tie_break(self):
        rows = {.1: {'f1': .6}, .2: {'f1': .8}, .3: {'f1': .8}, .4: {'f1': None}}
        self.assertEqual(select_training_threshold(rows), .2)


if __name__ == '__main__':
    unittest.main()

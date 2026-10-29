import unittest
import torch
from ultralytics.engine.results import Boxes

from edge.offline_scene_tracker import OfflineSceneTracker
from edge.scene_tracker import SceneTracker


def boxes(weak=True):
    rows = [[20,30,42,45,.9,2]]
    if weak:
        rows.append([200,70,222,83,.27,2])
    return Boxes(torch.tensor(rows),orig_shape=(180,320))


class OfflineSceneTrackerTests(unittest.TestCase):
    def test_iou_hypothesis_retains_weak_later_vehicle_without_changing_default(self):
        baseline, experiment = SceneTracker(), OfflineSceneTracker(.25,False)
        baseline.update(boxes(False),0.,(320,180))
        experiment.update(boxes(False),0.,(320,180))
        ids = []
        for n in range(1,12):
            normal = baseline.update(boxes(),n*.3,(320,180))
            improved = experiment.update(boxes(),n*.3,(320,180))
            self.assertFalse([o for o in normal if o['box'][0]>.5])
            ids.extend(o['track_id'] for o in improved if o['box'][0]>.5)
        self.assertGreater(len(ids),8)
        self.assertEqual(len(set(ids)),1)
        self.assertTrue(baseline.trackers[2].args.fuse_score)
        self.assertEqual(baseline.trackers[2].args.track_high_thresh,.25)

    def test_single_frame_vehicle_is_not_confirmed_and_reset_preserves_offline_settings(self):
        tracker = OfflineSceneTracker(.25,False)
        tracker.update(boxes(False),0.,(320,180))
        self.assertFalse([o for o in tracker.update(boxes(),.3,(320,180)) if o['box'][0]>.5])
        self.assertFalse([o for o in tracker.update(boxes(False),.6,(320,180)) if o['box'][0]>.5])
        tracker.update(boxes(False),2.,(320,180))
        self.assertFalse(tracker.trackers[2].args.fuse_score)
        self.assertEqual(tracker.epoch,2)
        with self.assertRaises(ValueError):
            OfflineSceneTracker(.05,False)

"""Explicitly isolated tracking hypotheses, never used by camera workers."""
import math

from edge.scene_tracker import SceneTracker


class OfflineSceneTracker(SceneTracker):
    def __init__(self, activation=.25, fuse_score=True):
        if not math.isfinite(activation) or not .1 < activation <= .5 or type(fuse_score) is not bool:
            raise ValueError('Offline tracking settings must have a valid threshold and boolean score fusion.')
        self.activation = activation
        self.fuse_score = fuse_score
        super().__init__()

    def reset(self):
        super().reset()
        for tracker in self.trackers.values():
            tracker.args.track_high_thresh = self.activation
            tracker.args.new_track_thresh = self.activation
            tracker.args.fuse_score = self.fuse_score

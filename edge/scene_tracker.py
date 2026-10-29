"""Class-separated ByteTrack instances with camera-local counters and no frames."""
import numpy as np

CLASSES = {0:'person', 1:'bicycle', 2:'car', 3:'motorcycle', 5:'bus', 7:'truck'}


class SceneTracker:
    def __init__(self):
        self.last_time = None
        self.epoch = 0
        self.trackers = None

    def reset(self):
        from types import SimpleNamespace
        from ultralytics.trackers.byte_tracker import BYTETracker, STrack
        counter = [0]
        class LocalTrack(STrack):
            @staticmethod
            def next_id():
                counter[0] += 1
                return counter[0]
            @staticmethod
            def reset_id():
                pass
        class LocalTracker(BYTETracker):
            track_class = LocalTrack
        args = SimpleNamespace(track_high_thresh=.25, track_low_thresh=.1, new_track_thresh=.25,
            track_buffer=6, match_thresh=.8, fuse_score=True)
        self.trackers = {label:LocalTracker(args) for label in CLASSES}
        self.epoch += 1

    def update(self, boxes, timestamp, source_size):
        if self.trackers is None or self.last_time is not None and timestamp-self.last_time > .7:
            self.reset()
        self.last_time = timestamp
        width, height = source_size
        objects = []
        numeric = boxes.cpu().numpy()
        for label, tracker in self.trackers.items():
            # Separate trackers prevent a person ID becoming a vehicle ID when
            # their boxes overlap. Each camera owns its own counter and states.
            for row in tracker.update(numeric[numeric.cls == label]):
                x1, y1, x2, y2, track_id, confidence, _, _ = row
                objects.append({'box':np.clip([x1/width,y1/height,x2/width,y2/height],0,1).tolist(),
                    'kind':'Tracked object', 'class_name':CLASSES[label], 'score':float(confidence),
                    'track_id':f'{self.epoch}:{int(track_id)}'})
        return objects

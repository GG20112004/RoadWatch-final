"""Offline torso-scaled fall experiment; never installed by camera workers."""
import math

from shared.scene_rules import SceneRules


class TorsoFallRules(SceneRules):
    """Retain existing gates; replace whole-box drop scale with measured torso."""
    def __init__(self):
        super().__init__(fall_enabled=True)

    def update(self,timestamp,objects,source_size):
        width,height = source_size
        clean = []
        for obj in objects:
            pose = obj.get('keypoints')
            valid = (pose is not None and len(pose)==17 and
                     all(len(p)==3 and all(math.isfinite(v) for v in p) for p in pose))
            clean.append({**obj,'keypoints':pose if valid else None})
        events = super().update(timestamp,clean,source_size)
        for obj in clean:
            state = self.tracks[obj['track_id']]
            anchor = state['upright']
            if anchor is None or anchor[0] != timestamp:
                continue
            pose = obj['keypoints']
            shoulder = [(pose[5][j]+pose[6][j])/2 for j in (0,1)]
            hip = [(pose[11][j]+pose[12][j])/2 for j in (0,1)]
            torso_pixels = math.hypot((hip[0]-shoulder[0])*width,(hip[1]-shoulder[1])*height)
            if torso_pixels < 12:
                state['upright'] = None
            else:
                state['upright'] = (anchor[0],anchor[1],torso_pixels/height)
        for event in events:
            event.update(policy='offline-torso-fall-v1',
                reason='Offline experiment: recent hip drop >= 0.35 torso lengths and horizontal torso in two usable observations. Unvalidated sensitivity.')
        return events

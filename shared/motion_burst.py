"""Offline crowd motion-burst confirmation; no physical-risk probability."""
import math


class MotionBurst:
    def __init__(self, threshold):
        if not math.isfinite(threshold) or threshold <= 0:
            raise ValueError('Motion threshold must be positive.')
        self.threshold = threshold
        self.first = None
        self.sent = False
        self.clear = None
        self.last = None

    def update(self, time, speed, recent_people):
        if (not math.isfinite(time) or time < 0 or
                self.last is not None and time <= self.last):
            raise ValueError('Motion timestamps must be nonnegative and increase.')
        if speed is not None and (not math.isfinite(speed) or speed < 0):
            raise ValueError('Motion speed must be finite and nonnegative, or unavailable.')
        if self.last is not None and time - self.last > .7:
            self.first = None
            self.clear = None
            self.sent = False
        self.last = time
        high = speed is not None and speed >= self.threshold and recent_people >= 8
        if high:
            self.clear = None
            if self.first is None:
                self.first = time
            if time - self.first >= .6 and not self.sent:
                self.sent = True
                return {'confirmed_at': time, 'speed_body_heights_per_second': speed,
                        'threshold': self.threshold}
        else:
            self.first = None
            if self.clear is None:
                self.clear = time
            if time - self.clear >= 3:
                self.sent = False
        return None

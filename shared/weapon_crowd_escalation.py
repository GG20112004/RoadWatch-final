"""Temporal escalation for experimental possible-weapon detections.

This is a rule for deciding when to sound a review alarm. It cannot establish
that a detected object is a real weapon or that crowd behavior was caused by it.
"""
import math


class WeaponCrowdEscalation:
    """Require a recent, repeated possible-weapon signal and sustained crowd risk."""

    def __init__(self, hold_seconds=5.0, weapon_memory_seconds=10.0, max_sample_gap=1.5,
                 weapon_samples=2):
        if not math.isfinite(hold_seconds) or hold_seconds <= 0:
            raise ValueError('hold_seconds must be positive and finite.')
        if not math.isfinite(weapon_memory_seconds) or weapon_memory_seconds <= 0:
            raise ValueError('weapon_memory_seconds must be positive and finite.')
        if not math.isfinite(max_sample_gap) or max_sample_gap <= 0:
            raise ValueError('max_sample_gap must be positive and finite.')
        if type(weapon_samples) is not int or weapon_samples < 1:
            raise ValueError('weapon_samples must be a positive integer.')
        self.hold_seconds = float(hold_seconds)
        self.weapon_memory_seconds = float(weapon_memory_seconds)
        self.max_sample_gap = float(max_sample_gap)
        self.weapon_samples_required = weapon_samples
        self.reset()

    def reset(self):
        self.last_timestamp = None
        self.weapon_run = 0
        self.weapon_until = None
        self.crowd_since = None
        self.alarm_sent = False

    def update(self, timestamp, weapon_detected, crowd_index, crowd_threshold):
        """Return state for one sample; `alarm` is true once per weapon episode."""
        if not isinstance(timestamp, (int, float)) or not math.isfinite(timestamp):
            raise ValueError('timestamp must be finite.')
        if self.last_timestamp is not None and timestamp <= self.last_timestamp:
            raise ValueError('timestamps must increase.')
        if type(weapon_detected) is not bool:
            raise ValueError('weapon_detected must be boolean.')
        if not isinstance(crowd_threshold, (int, float)) or not math.isfinite(crowd_threshold):
            raise ValueError('crowd_threshold must be finite.')
        if crowd_index is not None and (not isinstance(crowd_index, (int, float)) or
                                        not math.isfinite(crowd_index)):
            raise ValueError('crowd_index must be finite or None.')

        if self.last_timestamp is not None and timestamp - self.last_timestamp > self.max_sample_gap:
            # A long sampling gap means we cannot claim the condition persisted.
            self.weapon_run = 0
            self.crowd_since = None
        self.last_timestamp = float(timestamp)

        self.weapon_run = self.weapon_run + 1 if weapon_detected else 0
        if self.weapon_run >= self.weapon_samples_required:
            if self.weapon_until is None or timestamp > self.weapon_until:
                self.alarm_sent = False
                self.crowd_since = None
            self.weapon_until = timestamp + self.weapon_memory_seconds

        weapon_active = self.weapon_until is not None and timestamp <= self.weapon_until
        crowd_high = crowd_index is not None and crowd_index >= crowd_threshold
        if weapon_active and crowd_high:
            if self.crowd_since is None:
                self.crowd_since = float(timestamp)
        else:
            self.crowd_since = None

        seconds_high = (max(0.0, float(timestamp) - self.crowd_since)
                        if self.crowd_since is not None else 0.0)
        alarm = weapon_active and crowd_high and seconds_high >= self.hold_seconds and not self.alarm_sent
        if alarm:
            self.alarm_sent = True
        if not weapon_active:
            self.alarm_sent = False

        if weapon_detected and not weapon_active:
            status = 'Possible weapon seen; confirming repeated detection.'
        elif weapon_active and crowd_high:
            status = (f'Possible weapon and elevated crowd index; observing for '
                      f'{self.hold_seconds:.0f} seconds ({min(seconds_high, self.hold_seconds):.1f}/'
                      f'{self.hold_seconds:.1f} s).')
        elif weapon_active:
            status = 'Possible weapon seen; crowd index is below its configured threshold.'
        else:
            status = 'No active possible-weapon candidate.'

        return {'weapon_seen': weapon_detected, 'weapon_active': weapon_active,
                'crowd_high': bool(crowd_high), 'seconds_high': seconds_high,
                'alarm': bool(alarm), 'alarm_active': self.alarm_sent and weapon_active,
                'status': status}

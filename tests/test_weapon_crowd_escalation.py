import unittest
from unittest.mock import Mock

import numpy as np

from edge.live_monitor import CameraWorker
from shared.weapon_crowd_escalation import WeaponCrowdEscalation


class WeaponCrowdEscalationTests(unittest.TestCase):
    def test_requires_two_weapon_samples_and_five_continuous_crowd_seconds(self):
        gate = WeaponCrowdEscalation()
        first = gate.update(0.0, True, 90, 70)
        self.assertFalse(first['weapon_active'])
        self.assertFalse(first['alarm'])
        second = gate.update(0.5, True, 90, 70)
        self.assertTrue(second['weapon_active'])
        self.assertFalse(second['alarm'])
        for timestamp in (1.5, 2.5, 3.5, 4.5):
            self.assertFalse(gate.update(timestamp, True, 90, 70)['alarm'])
        alarm = gate.update(5.5, True, 90, 70)
        self.assertTrue(alarm['alarm'])
        self.assertTrue(alarm['alarm_active'])
        self.assertFalse(gate.update(6.0, True, 90, 70)['alarm'])  # one alarm per episode

    def test_crowd_below_threshold_resets_five_second_timer(self):
        gate = WeaponCrowdEscalation()
        gate.update(0.0, True, 90, 70)
        gate.update(0.5, True, 90, 70)
        gate.update(2.0, True, 90, 70)
        gate.update(2.5, True, 69.9, 70)
        for timestamp in (3.0, 4.0, 5.0, 6.0, 7.0):
            state = gate.update(timestamp, True, 90, 70)
        self.assertTrue(state['alarm'])

    def test_no_alarm_without_repeated_weapon_signal(self):
        gate = WeaponCrowdEscalation()
        gate.update(0.0, True, 95, 70)
        for timestamp in (0.5, 1.0, 2.0, 3.0, 4.0, 5.0):
            state = gate.update(timestamp, False, 95, 70)
        self.assertFalse(state['alarm'])
        self.assertFalse(state['weapon_active'])

    def test_sampling_gap_resets_continuity(self):
        gate = WeaponCrowdEscalation()
        gate.update(0.0, True, 90, 70)
        gate.update(0.5, True, 90, 70)
        gate.update(1.5, True, 90, 70)
        state = gate.update(4.0, True, 90, 70)
        self.assertFalse(state['alarm'])
        self.assertEqual(state['seconds_high'], 0.0)

    def test_live_worker_sounds_only_for_weapon_plus_sustained_crowd(self):
        clock = [0.0]

        class Capture:
            def __init__(self):
                self.reads = 0
            def isOpened(self):
                return True
            def read(self):
                self.reads += 1
                clock[0] += .4
                if self.reads > 18:
                    return False, None
                return True, np.zeros((24, 32, 3), dtype=np.uint8)
            def release(self):
                pass

        weapon_box = {'kind': 'possible weapon', 'box': [.1, .1, .3, .3], 'score': .8}
        models = Mock()
        models.infer.return_value = (0.0, 0.0, [weapon_box])
        worker = CameraWorker('Test video', 0, models, capture_factory=lambda _: Capture(),
                              weapon_crowd_enabled=True,
                              scene_config={'zone': None, 'fall_enabled': False,
                                            'traffic': {'fixed_camera': True, 'crowd_enabled': True}})

        class HighCrowd:
            config = {'fixed_camera': True, 'crowd_enabled': True, 'crowd_alert_index': 70.0}
            def update(self, timestamp, objects, size):
                candidate = {'kind': 'crowd', 'track_id': 'crowd-1'}
                return [candidate], {'crowd': {'index': 90, 'status': 'Elevated — needs review'}, 'stalled': {'index': None},
                                     'wrong_way': {'index': None}}

        worker.traffic_rules = HighCrowd()
        from unittest.mock import patch
        with patch('edge.live_monitor.time.monotonic', side_effect=lambda: clock[0]):
            worker.start()
            worker.thread.join(timeout=3)
        self.assertFalse(worker.thread.is_alive())
        matching = [a for a in worker.alert_gate.alerts if 'sustained crowd disturbance' in a['category']]
        self.assertEqual(len(matching), 1)
        self.assertGreaterEqual(matching[0]['clock'], 5.5)

        models.infer.return_value = (0.0, 0.0, [])
        no_weapon = CameraWorker('Crowd only', 0, models, capture_factory=lambda _: Capture(),
                                 weapon_crowd_enabled=True,
                                 scene_config={'zone': None, 'fall_enabled': False,
                                               'traffic': {'fixed_camera': True, 'crowd_enabled': True}})
        no_weapon.traffic_rules = HighCrowd()
        clock[0] = 0.0
        with patch('edge.live_monitor.time.monotonic', side_effect=lambda: clock[0]):
            no_weapon.start()
            no_weapon.thread.join(timeout=3)
        self.assertEqual(list(no_weapon.alert_gate.alerts), [])


if __name__ == '__main__':
    unittest.main()

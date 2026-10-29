"""Pure unit tests for the time-based possible-weapon escalation rule."""
import unittest

from shared.weapon_crowd_escalation import WeaponCrowdEscalation


class WeaponCrowdRuleTests(unittest.TestCase):
    def test_needs_repeated_weapon_and_five_seconds_high_crowd(self):
        rule = WeaponCrowdEscalation()
        self.assertFalse(rule.update(0.0, True, 90, 70)['weapon_active'])
        self.assertTrue(rule.update(0.5, True, 90, 70)['weapon_active'])
        for second in (1.5, 2.5, 3.5, 4.5):
            self.assertFalse(rule.update(second, False, 90, 70)['alarm'])
        self.assertTrue(rule.update(5.5, False, 90, 70)['alarm'])
        self.assertFalse(rule.update(6.0, False, 90, 70)['alarm'])

    def test_below_threshold_resets_continuous_crowd_timer(self):
        rule = WeaponCrowdEscalation()
        rule.update(0.0, True, 90, 70)
        rule.update(0.5, True, 90, 70)
        rule.update(2.0, False, 90, 70)
        rule.update(2.5, False, None, 70)
        for second in (3.0, 4.0, 5.0, 6.0, 7.0):
            self.assertFalse(rule.update(second, False, 90, 70)['alarm'])
        self.assertTrue(rule.update(8.0, False, 90, 70)['alarm'])

    def test_a_sampling_gap_prevents_claiming_continuity(self):
        rule = WeaponCrowdEscalation()
        rule.update(0.0, True, 90, 70)
        rule.update(0.5, True, 90, 70)
        rule.update(1.5, False, 90, 70)
        state = rule.update(4.0, False, 90, 70)
        self.assertEqual(state['seconds_high'], 0.0)
        self.assertFalse(state['alarm'])


if __name__ == '__main__':
    unittest.main()

"""Boundary tests for the pure session idle-timeout calculation."""
from datetime import datetime, timedelta, timezone
import unittest

from shared.session_timeout import is_expired


class SessionIdleTimeoutTests(unittest.TestCase):
    def setUp(self):
        self.last = datetime(2026, 10, 26, 12, 0, tzinfo=timezone.utc)

    def test_just_under_timeout_is_not_expired(self):
        self.assertFalse(is_expired(self.last, self.last + timedelta(minutes=15, microseconds=-1), 15))

    def test_exact_timeout_is_not_expired(self):
        self.assertFalse(is_expired(self.last, self.last + timedelta(minutes=15), 15))

    def test_over_timeout_is_expired(self):
        self.assertTrue(is_expired(self.last, self.last + timedelta(minutes=15, microseconds=1), 15))


if __name__ == '__main__':
    unittest.main()

from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageSequence

from shared.incidents import sha256_file
from shared.live_incidents import LiveIncidentRecorder, PALETTE
from shared.review import list_incidents


class LiveIncidentTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.database = self.root/'storage/incidents.sqlite3'
        self.recorder = LiveIncidentRecorder(self.root, self.database, 'Laptop camera',
                                             {'accident': 'model-a', 'fight': 'model-f'}, session_id='test-session')

    def sample(self, timestamp, accident=0, fight=0, recorder=None):
        observed = datetime(2026, 10, 2, tzinfo=timezone.utc) + timedelta(seconds=timestamp)
        (recorder or self.recorder).record(time_seconds=timestamp, observed_at_utc=observed.isoformat(),
            accident_score=accident, fight_score=fight,
            boxes=[{'box': (0.1+timestamp/1000, 0.1, 0.4, 0.5), 'kind': 'Accident region'}], source_size=(1280,720))

    def test_confirmed_sample_group_saves_private_evidence_and_hash(self):
        self.sample(0, accident=0.7)
        self.sample(0.3, accident=0.8)
        self.assertFalse(self.database.exists())
        self.sample(0.6)
        events = list_incidents(self.database)
        self.assertEqual(len(events), 1)
        event = events[0]
        self.assertEqual(event['mode'], 'live camera')
        self.assertEqual(event['sample_count'], 2)
        self.assertEqual(event['maximum_model_score'], 0.8)
        self.assertEqual(event['emergency_request_status'], 'Not submitted')
        self.assertIn('observed_start_utc', event)
        path = self.root/event['evidence']['path']
        self.assertEqual(sha256_file(path), event['evidence']['sha256'])
        with Image.open(path) as image:
            for frame in ImageSequence.Iterator(image):
                self.assertLessEqual(set(frame.convert('RGB').get_flattened_data()), set(PALETTE.values()))
        self.recorder.flush()
        self.assertEqual(len(list_incidents(self.database)), 1)

    def test_spikes_unknowns_and_gaps_cannot_confirm_a_group(self):
        self.sample(0, accident=0.9, fight=0.9)
        self.sample(0.3, accident=None, fight=None)
        self.sample(0.6, accident=0.9, fight=0.9)
        self.sample(2, accident=0.9, fight=0.9)
        self.recorder.flush()
        self.assertFalse(self.database.exists())
        self.assertEqual(self.recorder.saved_count, 0)

    def test_fight_threshold_is_strict_and_stop_flushes_valid_group(self):
        self.sample(0, fight=0.8)
        self.sample(0.3, fight=0.8)
        self.sample(0.6, fight=0.81)
        self.sample(0.9, fight=0.9)
        self.recorder.flush()
        event = list_incidents(self.database)[0]
        self.assertEqual(event['incident_type'], 'Suspected fight')
        self.assertEqual(event['start_seconds'], 0.6)
        self.assertEqual(event['sample_count'], 2)

    def test_continuous_groups_are_bounded_and_sessions_are_distinct(self):
        for index in range(32):
            self.sample(index*0.3, accident=0.7)
        self.assertEqual(self.recorder.saved_count, 1)
        self.assertEqual(self.recorder.groups['accident'], [])
        other = LiveIncidentRecorder(self.root, self.database, 'Laptop camera',
                                       {'accident':'model-a','fight':'model-f'}, session_id='new-session')
        self.sample(0, accident=0.7, recorder=other)
        self.sample(0.3, accident=0.8, recorder=other)
        other.flush()
        self.assertEqual(len(list_incidents(self.database)), 2)

    def test_repeated_save_is_idempotent_and_tampering_is_not_overwritten(self):
        self.sample(0, accident=0.7)
        self.sample(0.3, accident=0.8)
        group = list(self.recorder.groups['accident'])
        self.recorder.flush()
        self.assertIsNone(self.recorder.save_group('accident', group, 'retry'))
        event = list_incidents(self.database)[0]
        path = self.root/event['evidence']['path']
        path.write_bytes(b'changed evidence')
        with self.assertRaisesRegex(RuntimeError, 'refusing to overwrite'):
            self.recorder.save_group('accident', group, 'retry')
        self.assertEqual(path.read_bytes(), b'changed evidence')

    def test_invalid_score_cannot_modify_group_state(self):
        self.sample(0, accident=0.7)
        with self.assertRaises(ValueError):
            self.sample(0.3, accident=float('nan'))
        self.assertEqual(len(self.recorder.groups['accident']), 1)

    def test_offline_replay_requires_source_and_keeps_live_identity_separate(self):
        with self.assertRaises(ValueError):
            LiveIncidentRecorder(self.root, self.database, 'Test', {'fight':'model-f'}, mode='offline video replay')
        offline = LiveIncidentRecorder(self.root, self.database, 'Laptop camera',
                                       {'accident':'model-a','fight':'model-f'}, session_id='test-session',
                                       mode='offline video replay', source='reviewed-video.mp4', source_sha256='a'*64)
        for recorder in (self.recorder, offline):
            self.sample(0, fight=.9, recorder=recorder)
            self.sample(.3, fight=.9, recorder=recorder)
            recorder.flush()
        events = list_incidents(self.database)
        self.assertEqual(len(events), 2)
        self.assertEqual({e['mode'] for e in events}, {'live camera','offline video replay'})
        replay = next(e for e in events if e['mode'] == 'offline video replay')
        self.assertEqual(replay['source_sha256'], 'a'*64)
        self.assertEqual(replay['source'], 'reviewed-video.mp4')
        self.assertIn('Source video sample times', replay['time_meaning'])

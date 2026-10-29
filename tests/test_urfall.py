import io
import unittest
import zipfile

from edge.prepare_urfall import image_entries,posture_rows,source_clock
from edge.evaluate_urfall import summarize


class UrfallTests(unittest.TestCase):
    def test_published_clock_rejects_duplicate_or_nonincreasing_frames(self):
        self.assertEqual(source_clock('1,0\n2,33\n3,67\n'),{1:0,2:.033,3:.067})
        for text in ('1,0\n1,33\n','2,0\n1,33\n','1,0\n2,0\n','1,0\n2,nan\n'):
            with self.assertRaises(ValueError): source_clock(text)

    def test_depth_postures_keep_transition_distinct_from_lying(self):
        rows = posture_rows('fall-01,1,-1,x\nfall-01,2,0,x\nfall-01,3,1,x\nfall-02,1,1,x\n','fall-01')
        self.assertEqual([r['depth_posture'] for r in rows],[-1,0,1])
        with self.assertRaises(ValueError): posture_rows('fall-01,1,2\n','fall-01')

    def test_archive_members_cannot_escape_or_fake_complete_sequence(self):
        for invalid in ('../fall-01-cam0-rgb-001.png','fall-01-cam1-rgb-031.png','other.png'):
            memory = io.BytesIO()
            with zipfile.ZipFile(memory,'w') as archive:
                for i in range(1,31): archive.writestr(f'fall-01-cam0-rgb-{i:03}.png',b'test')
                archive.writestr(invalid,b'test')
            with zipfile.ZipFile(memory) as archive:
                with self.assertRaises(ValueError): image_entries(archive,'fall-01')

    def test_unavailable_normal_is_excluded_and_unavailable_fall_is_missed(self):
        rows = [dict(fall_reference=True,fall_prediction=None,positive_without_candidate=True,scored_person_windows=0),
                dict(fall_reference=False,fall_prediction=None,positive_without_candidate=False,scored_person_windows=0),
                dict(fall_reference=False,fall_prediction=False,positive_without_candidate=False,scored_person_windows=2)]
        result = summarize(rows)
        self.assertEqual(result['fall_sequences_without_candidate'],1)
        self.assertEqual(result['adl_sequences_with_usable_quiet_decision'],1)
        self.assertEqual(result['sequences_without_usable_decision'],2)

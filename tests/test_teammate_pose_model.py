import tempfile
import unittest
from pathlib import Path

import numpy as np

from edge.teammate_pose_model import MODEL_DIR, PINNED_FILES, TeammatePoseModel, normalize_pose_batch


class TeammatePoseModelTests(unittest.TestCase):
    def test_requires_complete_finite_pose_window(self):
        for values in [np.zeros((1, 29, 17, 3)), np.zeros((0, 30, 17, 3)),
                       np.full((1, 30, 17, 3), np.nan)]:
            with self.assertRaises(ValueError):
                normalize_pose_batch(values)

    def test_invalid_confidence_is_not_silently_clipped(self):
        values = np.zeros((1, 30, 17, 3))
        values[0, 0, 0, 2] = 1.1
        with self.assertRaises(ValueError):
            normalize_pose_batch(values)

    def test_normalization_preserves_input_and_isotropic_translation_scale(self):
        values = np.random.default_rng(42).uniform(0.1, 0.9, (2, 30, 17, 3)).astype(np.float32)
        original = values.copy()
        transformed = values.copy()
        transformed[..., :2] = transformed[..., :2] * 1.5 + np.array([0.1, -0.2])
        normalized = normalize_pose_batch(values)
        np.testing.assert_array_equal(values, original)
        np.testing.assert_array_equal(normalized[..., 2], original[..., 2])
        np.testing.assert_allclose(normalized, normalize_pose_batch(transformed), atol=1e-5, rtol=1e-5)

    def test_zero_shoulder_width_uses_torso_then_floor(self):
        values = np.zeros((1, 30, 17, 3), dtype=np.float32)
        values[:, :, 5:7, 1] = 0.5
        result = normalize_pose_batch(values)
        self.assertEqual(float(result[0, 0, 5, 1]), 1.0)
        self.assertTrue(np.isfinite(normalize_pose_batch(np.zeros_like(values))).all())

    def test_changed_weight_shard_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            for name in PINNED_FILES:
                data = (MODEL_DIR / name).read_bytes()
                if name.endswith('.bin'):
                    data = bytes([data[0] ^ 1]) + data[1:]
                (target / name).write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'fingerprint mismatch'):
                TeammatePoseModel(target)


if __name__ == '__main__':
    unittest.main()

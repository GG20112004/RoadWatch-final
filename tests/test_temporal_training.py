"""Generated-video training checks; temporary outputs are not anomaly weights."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cv2
import numpy as np
import torch
from torch import nn

from edge import train_temporal as trainer
from shared.incidents import sha256_file


class TemporalTrainingTests(unittest.TestCase):
    def test_validation_masks_unknown_labels_instead_of_counting_as_normal(self):
        class ConstantModel(nn.Module):
            def forward(self, x):
                return torch.ones((len(x), 1))
        data = torch.utils.data.TensorDataset(torch.zeros(3, 16, 512),
                                             torch.tensor([[1.], [0.], [0.]]),
                                             torch.tensor([[1.], [1.], [0.]]))
        loss, metrics = trainer.validation_metrics(ConstantModel(), data, ['accident'], torch.device('cpu'))
        self.assertGreater(loss, 0)
        self.assertEqual(metrics['accident']['tp'], 1)
        self.assertEqual(metrics['accident']['fp'], 1)
        self.assertEqual(metrics['accident']['accuracy'], .5)

    @unittest.skipUnless(trainer.BACKBONE.is_file(), 'Official backbone not locally installed; tests never download it.')
    def test_generated_video_training_saves_provenance_and_never_scores_test(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            videos = root / 'data/training/videos'
            videos.mkdir(parents=True)
            manifest = {'schema_version': 1, 'classes': ['accident'], 'windows': []}
            for index in range(9):
                split = 'train' if index < 4 else 'val' if index < 8 else 'test'
                identifier = f'{split}-{index}'
                file = videos / f'{identifier}.avi'
                writer = cv2.VideoWriter(str(file), cv2.VideoWriter_fourcc(*'MJPG'), 25., (96, 64))
                self.assertTrue(writer.isOpened())
                try:
                    for frame_number in range(75):
                        frame = np.full((64, 96, 3), index * 21, dtype=np.uint8)
                        cv2.rectangle(frame, (frame_number % 50, 12), (frame_number % 50 + 20, 40),
                                      (index * 17, 100, 230), -1)
                        writer.write(frame)
                finally:
                    writer.release()
                manifest['windows'].append({'id': identifier, 'path': file.relative_to(root).as_posix(),
                    'split': split, 'source_group': identifier, 'source_sha256': sha256_file(file),
                    'start_seconds': .5, 'end_seconds': 2.5,
                    'labels': {'accident': index % 4 < 2}, 'reviewer': 'Software test fixture',
                    'label_basis': 'Artificial labels on generated pixels, not real accidents'})
            path = root / 'data/training/manifest.json'
            path.write_text(json.dumps(manifest), encoding='utf-8')
            with patch.object(trainer, 'ROOT', root), patch.object(trainer, 'sample_window', wraps=trainer.sample_window) as decode:
                with contextlib.redirect_stdout(io.StringIO()):
                    trainer.train(argparse.Namespace(manifest=path, seed=154, frames=16, epochs=1))
                self.assertEqual(decode.call_count, 8)
                self.assertFalse(any(call.args[0]['split'] == 'test' for call in decode.call_args_list))
                first = manifest['windows'][0]
                # Reuse valid cache, but reject a malformed cache rather than silently using it.
                with patch.object(trainer, 'encode_window', side_effect=AssertionError('Cache should prevent decoding')):
                    cached = trainer.features_for(None, first, torch.device('cpu'), 16)
                self.assertEqual(tuple(cached.shape), (16, 512))
                cache = root / 'storage/training/features' / (trainer.cache_identity(first, 16) + '.npz')
                np.savez_compressed(cache, features=np.full((16, 512), np.nan, dtype=np.float32))
                with self.assertRaisesRegex(ValueError, 'Invalid feature cache'):
                    trainer.features_for(None, first, torch.device('cpu'), 16)
                outside = {**first, 'end_seconds': 10}
                with self.assertRaisesRegex(ValueError, 'beyond the video'):
                    trainer.sample_window(outside)
                too_short = {**first, 'end_seconds': .52}
                with self.assertRaisesRegex(ValueError, 'too short'):
                    trainer.sample_window(too_short)
            report_path, = (root / 'artifacts/models/training/runs').glob('*/report.json')
            report = json.loads(report_path.read_text())
            self.assertFalse(report['test_evaluated'])
            self.assertEqual(report['selected_epoch'], 1)
            self.assertEqual(report['history'][0]['validation']['accident']['tp'] +
                             report['history'][0]['validation']['accident']['fn'], 2)
            self.assertEqual(len(report['checkpoint_sha256']), 64)
            self.assertTrue((report_path.parent / 'manifest.snapshot.json').is_file())
            checkpoint = torch.load(report_path.parent / 'candidate.pt', map_location='cpu', weights_only=True)
            self.assertEqual(checkpoint['status'], 'Offline candidate only; not approved for live alerts')


if __name__ == '__main__':
    unittest.main()

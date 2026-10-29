"""Offline PyTorch adapter for the pinned teammate TFjs pose checkpoint.

Consumes numeric, already-normalized pose windows only. No camera, YOLO pose
substitution, alert policy or live model replacement is performed here.
"""
from pathlib import Path
import hashlib
import json

import numpy as np
import torch
from torch import nn


ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / 'third_party/teammate-hads/public/models/cnn-lstm'
PINNED_FILES = {
    'model.json': '6bb22473cd317b363809a9778f166c15d64e77054d053c8f8b9ea3dbfaacb3ca',
    'class_names.json': '18a7de308e6bb254dfb7be978d51fecf0bb6a0ec1890e9230e31bf1b5a9c6c42',
    'group1-shard1of1.bin': 'deaddfb24632ff4bd6cfdd7f3c33ff319756f2e79fdc2678874405dea69cac24',
}
CLASSES = ('normal', 'fighting', 'fall')


def _pose_batch(values):
    batch = np.array(values, dtype=np.float32, copy=True)
    if batch.ndim != 4 or batch.shape[0] < 1 or batch.shape[1:] != (30, 17, 3):
        raise ValueError('Expected a nonempty batch of exactly 30 x 17 x 3 pose values')
    if not np.isfinite(batch).all():
        raise ValueError('Pose values must be finite')
    if np.any((batch[..., 2] < 0) | (batch[..., 2] > 1)):
        raise ValueError('Keypoint confidence must be in 0..1')
    return batch


def normalize_pose_batch(values):
    """Mirror the checkpoint's hip/shoulder transform; never mutate the caller.

The caller must first supply the checkpoint's coordinate convention, cadence,
single-person history and missing-joint policy. This transform alone cannot
make different pose extractors or padded/image coordinates equivalent.
"""
    batch = _pose_batch(values)
    xy = batch[..., :2]
    center = (xy[:, :, 11] + xy[:, :, 12]) / 2
    shoulder_width = np.linalg.norm(xy[:, :, 5] - xy[:, :, 6], axis=-1)
    torso = np.linalg.norm(xy[:, :, 5] - xy[:, :, 11], axis=-1)
    scale = np.maximum(np.where(shoulder_width > 1e-4, shoulder_width, torso), 1e-4)
    batch[..., :2] = (xy - center[:, :, None, :]) / scale[:, :, None, None]
    return batch


class _PoseNetwork(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv1 = nn.Conv1d(3, 32, 3, padding=1)
        self.bn = nn.BatchNorm1d(32, eps=0.001)
        self.conv2 = nn.Conv1d(32, 64, 3, padding=1)
        self.lstm1 = nn.LSTM(64, 64, batch_first=True)
        self.lstm2 = nn.LSTM(64, 32, batch_first=True)
        self.dense1 = nn.Linear(32, 32)
        self.dense2 = nn.Linear(32, 3)

    def forward(self, poses):
        batch, frames = poses.shape[:2]
        features = poses.reshape(batch * frames, 17, 3).transpose(1, 2)
        features = torch.relu(self.conv1(features))
        features = self.bn(features)
        features = torch.relu(self.conv2(features)).mean(dim=2).reshape(batch, frames, 64)
        features, _ = self.lstm1(features)
        features, _ = self.lstm2(features)
        return torch.softmax(self.dense2(torch.relu(self.dense1(features[:, -1]))), dim=-1)


class TeammatePoseModel:
    """Pinned inference candidate. Scores are uncalibrated, not accuracy."""
    classes = CLASSES

    def __init__(self, model_dir=MODEL_DIR, device='cpu'):
        self.device = torch.device(device)
        model_dir = Path(model_dir)
        files = {}
        for name, expected in PINNED_FILES.items():
            data = (model_dir / name).read_bytes()
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f'Teammate checkpoint fingerprint mismatch: {name}')
            files[name] = data
        if tuple(json.loads(files['class_names.json'])) != CLASSES:
            raise ValueError('Unexpected class order')
        manifest = json.loads(files['model.json'])['weightsManifest']
        tensors = {}
        for group in manifest:
            data = b''.join(files[name] for name in group['paths'])
            offset = 0
            for spec in group['weights']:
                if spec['dtype'] != 'float32':
                    raise ValueError('Only the pinned float32 checkpoint is supported')
                count = int(np.prod(spec['shape']))
                array = np.frombuffer(data, dtype='<f4', count=count, offset=offset).copy()
                tensors[spec['name']] = torch.from_numpy(array.reshape(spec['shape']))
                offset += count * 4
            if offset != len(data):
                raise ValueError('Weight shard length mismatch')
        self.network = _PoseNetwork()
        with torch.no_grad():
            for module, name in [(self.network.conv1, 'conv1d'), (self.network.conv2, 'conv1d_1')]:
                module.weight.copy_(tensors[f'{name}/kernel'].permute(2, 1, 0))
                module.bias.copy_(tensors[f'{name}/bias'])
            for destination, role in [('weight', 'gamma'), ('bias', 'beta'),
                                      ('running_mean', 'moving_mean'), ('running_var', 'moving_variance')]:
                getattr(self.network.bn, destination).copy_(tensors[f'batch_normalization/{role}'])
            for module, name in [(self.network.lstm1, 'lstm'), (self.network.lstm2, 'lstm_1')]:
                prefix = f'sequential/{name}/lstm_cell'
                # Keras i/f/c/o gates match PyTorch i/f/g/o. PyTorch sums two biases.
                module.weight_ih_l0.copy_(tensors[f'{prefix}/kernel'].T)
                module.weight_hh_l0.copy_(tensors[f'{prefix}/recurrent_kernel'].T)
                module.bias_ih_l0.copy_(tensors[f'{prefix}/bias'])
                module.bias_hh_l0.zero_()
            for module, name in [(self.network.dense1, 'dense'), (self.network.dense2, 'dense_1')]:
                module.weight.copy_(tensors[f'sequential/{name}/kernel'].T)
                module.bias.copy_(tensors[f'sequential/{name}/bias'])
        self.network.to(self.device).eval()

    def predict_normalized(self, values):
        """Return [people, normal/fighting/fall] scores for complete pose windows."""
        batch = _pose_batch(values)
        with torch.inference_mode():
            scores = self.network(torch.from_numpy(batch).to(self.device)).cpu().numpy()
        if not np.isfinite(scores).all():
            raise RuntimeError('Teammate model returned nonfinite scores')
        return scores

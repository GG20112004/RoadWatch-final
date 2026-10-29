"""Offline 4 s video accident candidate for the road-video check (Claude, 19 Oct 2026).

Wraps the R(2+1)D-18 candidate from artifacts/models/training/video_runs/<run>/ (4 s causal context).
Current run 20261020T143059165725Z: TAD + reviewed new accident clips (incl. 50 second-pass street crashes) +
street negatives, frozen street test's recordings held out; chosen on validation (val P .778 R .912 F1 .840, n=346).
At 0.5: street P .857 R .857 F1 .857 (n=134); traffic P .654 R .911 F1 .761 (n=187). Decision threshold 0.70 chosen
on validation (threshold-selection.json); at 0.70: street P .897 R .743 F1 .813; traffic P .731 R .875 F1 .797. It is an OFFLINE option: its scores and
candidates are recorded and charted beside accident.pt, but never routed into the alarm gate.

Input matches training (edge/train_video.py + work/tad_accident/make_context4.py): the 4 s ending at
the current sample, 16 frames at the eval positions, RGB resized to 128x171, centre 112 crop, Kinetics
mean/std. Only past frames are used; with less than 4 s of history the earliest frame is repeated, as
in training. The road check samples ~3.2 frames/s, so each of the 16 positions takes the latest sampled
frame at or before it (training clips were denser; scores are indicative, not re-validated per cadence).
"""
from bisect import bisect_right
from collections import deque
import json
from pathlib import Path

import cv2
import numpy as np

from shared.incidents import sha256_file
from shared.training_data import ROOT

DEFAULT_RUN = ROOT / 'artifacts/models/training/video_runs/20261020T143059165725Z'  # + second-pass street crashes, street test held out
CONTEXT = 4.0
# training clips: 32 frames uniformly over [0.05, 3.85] s, eval keeps every 2nd -> 16 positions
POSITIONS = np.linspace(.05, CONTEXT - .15, 32, endpoint=False)[::2] - CONTEXT
RESIZE, CROP = (128, 171), 112
MEAN = np.array([0.43216, 0.394666, 0.37645], dtype=np.float32)
STD = np.array([0.22803, 0.22145, 0.216989], dtype=np.float32)


def select_frames(times, now):
    """Indices of buffered frames for the 16 causal positions ending at `now` (front-padded)."""
    picks = []
    for offset in POSITIONS:
        k = bisect_right(times, now + offset) - 1
        picks.append(max(k, 0))
    return picks


class VideoAccidentScorer:
    """Loads the pinned candidate after verifying its checkpoint hash against the run report."""

    def __init__(self, run=DEFAULT_RUN, device=None, model=None):
        run = Path(run)
        report = json.loads((run / 'report.json').read_text(encoding='utf-8'))
        checkpoint_path = run / 'candidate.pt'
        if sha256_file(checkpoint_path) != report['checkpoint_sha256']:
            raise ValueError('Video accident candidate differs from its training report.')
        import torch
        checkpoint = torch.load(checkpoint_path, map_location='cpu', weights_only=False)
        if checkpoint.get('classes') != ['accident']:
            raise ValueError('Video accident candidate has unexpected classes.')
        self.torch = torch
        self.device = torch.device(device or ('cuda' if torch.cuda.is_available() else 'cpu'))
        if model is None:
            from torch import nn
            from torchvision.models.video import r2plus1d_18
            model = r2plus1d_18(weights=None)
            model.fc = nn.Sequential(nn.Dropout(.5), nn.Linear(model.fc.in_features, 1))
            model.load_state_dict(checkpoint['state_dict'])
        self.model = model.to(self.device).eval()
        self.threshold = float(checkpoint.get('candidate_threshold', .5))
        selection = run / 'threshold-selection.json'
        if selection.is_file():  # threshold chosen on validation (edge.val_threshold); never below 0.5
            chosen = json.loads(selection.read_text(encoding='utf-8'))
            if chosen.get('checkpoint_sha256') == report['checkpoint_sha256'] and chosen['selected_threshold'] >= .5:
                self.threshold = float(chosen['selected_threshold'])
        self.version = f'r2plus1d18-tad-context4:{report["checkpoint_sha256"]}'
        self.run = run
        self.reset()

    def reset(self):
        self.times, self.frames = deque(), deque()

    def update(self, frame, timestamp):
        """Add one sampled BGR frame; return P(accident) for the 4 s ending now."""
        if self.times and timestamp <= self.times[-1]:
            self.reset()  # replay restarted or clock went backwards
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        self.frames.append(cv2.resize(rgb, (RESIZE[1], RESIZE[0]), interpolation=cv2.INTER_LINEAR))
        self.times.append(timestamp)
        # drop frames no position can select: the next frame already covers the earliest position
        while len(self.times) > 1 and self.times[1] <= timestamp + POSITIONS[0]:
            self.times.popleft(); self.frames.popleft()
        picks = select_frames(list(self.times), timestamp)
        top, left = (RESIZE[0] - CROP) // 2, (RESIZE[1] - CROP) // 2
        clip = np.stack([self.frames[i][top:top + CROP, left:left + CROP] for i in picks]).astype(np.float32) / 255.
        clip = (clip - MEAN) / STD                                  # T,H,W,C
        tensor = self.torch.from_numpy(clip).permute(3, 0, 1, 2).unsqueeze(0).to(self.device)
        with self.torch.inference_mode():
            return float(self.torch.sigmoid(self.model(tensor).float())[0, 0])

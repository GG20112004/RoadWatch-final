"""Gowri's pinned trained fight candidate, demo inference only; never test scoring.

Reads causal 2 s context at the original 16-frame evaluation positions. No early
padding: warmup stays unavailable. Existing checkpoint threshold remains 0.50.
"""
from bisect import bisect_right
from collections import deque
from pathlib import Path
import json
import math
import cv2
import numpy as np
from shared.incidents import sha256_file

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'artifacts/models/training/video_runs/20261020T090129666898Z'
THRESHOLD = 0.50


class FightDemoScorer:
    def __init__(self, run=RUN, device=None):
        import torch
        from torch import nn
        from torchvision.models.video import r2plus1d_18
        report = json.loads((Path(run) / 'report.json').read_text(encoding='utf-8'))
        path = Path(run) / 'candidate.pt'
        if sha256_file(path) != report['checkpoint_sha256']:
            raise ValueError('Fight checkpoint fingerprint differs from its report.')
        checkpoint = torch.load(path, map_location='cpu', weights_only=False)
        if checkpoint['classes'] != ['fight'] or checkpoint.get('candidate_threshold') != THRESHOLD:
            raise ValueError('Unexpected fight classes or checkpoint threshold.')
        model = r2plus1d_18(weights=None)
        model.fc = nn.Sequential(nn.Dropout(.5), nn.Linear(model.fc.in_features, 1))
        model.load_state_dict(checkpoint['state_dict'])
        self.torch = torch
        self.device = torch.device(device or ('cuda' if torch.cuda.is_available() else 'cpu'))
        self.model = model.to(self.device).eval()
        self.version = 'gowri-fight-r2plus1d18:' + report['checkpoint_sha256']
        self.reset()

    def reset(self):
        self.times, self.frames = deque(), deque()
        self.last_scored = None
        self.high = 0
        self.alerted = False

    def update(self, frame, seconds):
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError('Invalid video time.')
        if self.times and seconds <= self.times[-1]:
            self.reset()
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        self.frames.append(cv2.resize(rgb, (171, 128), interpolation=cv2.INTER_LINEAR))
        self.times.append(seconds)
        while len(self.times) > 1 and self.times[1] <= seconds - 2:
            self.times.popleft(); self.frames.popleft()
        if seconds < 2 or self.times[0] > seconds - 2 + .08:
            return None
        if self.last_scored is not None and seconds - self.last_scored < .5 - 1e-7:
            return None
        targets = seconds - 2 + np.linspace(0, 2, 32, endpoint=False)[::2]
        positions = [max(0, bisect_right(self.times, t) - 1) for t in targets]
        clip = np.stack([self.frames[i][8:120, 29:141] for i in positions]).astype(np.float32) / 255
        clip = (clip - np.array([.43216, .394666, .37645], np.float32)) / np.array([.22803, .22145, .216989], np.float32)
        tensor = self.torch.from_numpy(clip).permute(3, 0, 1, 2).unsqueeze(0).to(self.device)
        with self.torch.inference_mode():
            score = float(self.torch.sigmoid(self.model(tensor).float())[0, 0])
        self.last_scored = seconds
        self.high = self.high + 1 if score >= THRESHOLD else 0
        alarm = self.high >= 2 and not self.alerted
        if alarm: self.alerted = True
        if self.high == 0: self.alerted = False
        return {'seconds': seconds, 'score': score, 'threshold': THRESHOLD, 'alarm': alarm,
                'kind': 'fight', 'status': 'trained video model, demo replay; not remeasured'}

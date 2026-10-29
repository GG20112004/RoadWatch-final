"""GPU/CNN/gradient software check using generated pixels/features, not traffic labels."""
import json
import time

import numpy as np
import torch
from torch import nn

from edge.train_temporal import BACKBONE_SHA256, ROOT, TemporalHead, make_backbone, preprocess


def main():
    torch.manual_seed(154)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    start = time.perf_counter()
    backbone = make_backbone(device)
    image = np.zeros((360, 640, 3), dtype=np.uint8)
    image[60:250, 180:400] = (100, 180, 220)
    with torch.inference_mode():
        feature = backbone(preprocess(image).unsqueeze(0).to(device))
    if feature.shape != (1, 512) or not torch.isfinite(feature).all():
        raise ValueError('CNN forward computation failed.')
    del backbone
    model = TemporalHead(1).to(device)
    # Artificial separable features only verify optimizer/gradients, not anomaly recognition.
    x = torch.randn(8, 16, 512, device=device) * .05
    labels = torch.tensor([[0.]] * 4 + [[1.]] * 4, device=device)
    x[4:] += .5
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001)
    loss_fn = nn.BCEWithLogitsLoss()
    first = float(loss_fn(model(x), labels).detach())
    for _ in range(12):
        optimizer.zero_grad(set_to_none=True)
        loss = loss_fn(model(x), labels)
        loss.backward()
        if not all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters()):
            raise ValueError('Non-finite or missing temporal-head gradient.')
        optimizer.step()
    last = float(loss_fn(model(x), labels).detach())
    if not last < first:
        raise ValueError('Optimizer did not reduce the artificial-example loss.')
    report = {'test': 'Generated-pixel CNN forward and artificial-feature LSTM optimizer software check',
              'device': str(device), 'gpu': torch.cuda.get_device_name(0) if device.type == 'cuda' else None,
              'backbone_sha256': BACKBONE_SHA256, 'feature_shape': list(feature.shape),
              'artificial_loss_before': first, 'artificial_loss_after': last,
              'seconds': time.perf_counter() - start, 'anomaly_training_performed': False,
              'candidate_checkpoint_saved': False, 'detection_accuracy_measured': False,
              'live_models_modified': False}
    path = ROOT / 'storage/training/setup_check.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()

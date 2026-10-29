"""Ignore-region training for the pinned Ultralytics 8.4.170 loss interface.

Images are unmasked. Geometry augmentation is disabled so XML exclusions can be
mapped exactly through the dataset's recorded resize and letterbox transform.
Positive assignments and labelled target regions always retain supervision.
"""
import json
from pathlib import Path

import torch
from torch import nn
import ultralytics
from ultralytics.models.yolo.detect.train import DetectionTrainer
from ultralytics.utils.loss import v8DetectionLoss
from ultralytics.utils.tal import make_anchors


def mapped_regions(regions, ratio_pad):
    (scale_y, scale_x), (pad_x, pad_y) = ratio_pad
    return [[x1 * scale_x + pad_x, y1 * scale_y + pad_y,
             x2 * scale_x + pad_x, y2 * scale_y + pad_y]
            for x1, y1, x2, y2 in regions]


def inside_regions(points, boxes):
    mask = torch.zeros(points.shape[0], dtype=torch.bool, device=points.device)
    for x1, y1, x2, y2 in boxes:
        mask |= ((points[:, 0] >= x1) & (points[:, 0] < x2)
                 & (points[:, 1] >= y1) & (points[:, 1] < y2))
    return mask


def supervised_anchors(points, ignored, labelled):
    return ~inside_regions(points, ignored) | inside_regions(points, labelled)


class IgnoreBCE(nn.Module):
    def __init__(self):
        super().__init__()
        self.mask = None

    def forward(self, logits, targets):
        if self.mask is None or self.mask.shape != logits.shape[:2]:
            raise ValueError('Missing or misaligned ignore-region classification mask.')
        loss = nn.functional.binary_cross_entropy_with_logits(logits, targets, reduction='none')
        # A positive target remains supervised even if its anchor centre is outside
        # its GT rectangle and inside an ignored area.
        weights = self.mask.unsqueeze(-1) | (targets > 0)
        return loss * weights


class IgnoreRegionLoss(v8DetectionLoss):
    def __init__(self, model, manifest):
        if ultralytics.__version__ != '8.4.170':
            raise ValueError('Ignore-region loss requires reviewed Ultralytics 8.4.170.')
        super().__init__(model)
        self.bce = IgnoreBCE()
        self.rows = {Path(r['prepared_image']).name: r for r in manifest['frames']}
        self.batches_seen = 0
        self.ignored_anchor_visits = 0

    def get_assigned_targets_and_loss(self, preds, batch):
        points, strides = make_anchors(preds['feats'], self.stride, .5)
        points = points * strides
        masks = []
        for index, filename in enumerate(batch['im_file']):
            row = self.rows[Path(filename).name]
            if tuple(batch['ori_shape'][index]) != (row['height'], row['width']):
                raise ValueError('Original training image shape differs from manifest.')
            transform = batch['ratio_pad'][index]
            ignored = mapped_regions(row['ignored_regions'], transform)
            targets = mapped_regions([t['box'] for t in row['targets']], transform)
            # Check that the actual training label transform agrees with our XML
            # transform. A changed augmentation pipeline must fail closed.
            indices = batch['batch_idx'].view(-1) == index
            boxes = batch['bboxes'][indices].to(points.device)
            if len(boxes) != len(targets):
                raise ValueError('Training augmentation removed or added target boxes.')
            if len(boxes):
                height, width = batch['img'].shape[-2:]
                xy, wh = boxes[:, :2], boxes[:, 2:]
                actual = torch.cat((xy - wh / 2, xy + wh / 2), dim=1)
                actual *= actual.new_tensor([width, height, width, height])
                expected = actual.new_tensor(targets)
                if not torch.allclose(actual, expected, atol=.05, rtol=0):
                    raise ValueError('XML ignored-region transform differs from actual training geometry.')
            masks.append(supervised_anchors(points, ignored, targets))
        self.bce.mask = torch.stack(masks)
        self.batches_seen += 1
        self.ignored_anchor_visits += int((~self.bce.mask).sum().item())
        try:
            return super().get_assigned_targets_and_loss(preds, batch)
        finally:
            self.bce.mask = None


def install_ignore_loss(trainer):
    manifest = json.loads((Path(trainer.args.data).parent.parent / 'manifest.json').read_text(encoding='utf-8'))
    if not manifest.get('ignore_aware_loss'):
        raise ValueError('Unmasked ignore-aware training requires an expanded manifest.')
    trainer.model.criterion = IgnoreRegionLoss(trainer.model, manifest)


class IgnoreRegionTrainer(DetectionTrainer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.add_callback('on_train_start', install_ignore_loss)

    def build_dataset(self, img_path, mode='train', batch=None):
        dataset = super().build_dataset(img_path, mode, batch)
        if mode == 'train':
            dataset.augment = False
            dataset.transforms = dataset.build_transforms(self.args)
        return dataset

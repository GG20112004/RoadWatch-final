"""Run a pretrained accident detector locally; no notifications or dispatch."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from time import perf_counter

import cv2
from PIL import Image, ImageDraw, ImageSequence
import torch
import ultralytics
from ultralytics import YOLO


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('data/source/accident_sample.mp4'))
    parser.add_argument('--seconds', type=float, default=10)
    parser.add_argument('--threshold', type=float, default=0.6)
    parser.add_argument('--output', type=Path, default=Path('storage/evidence/accident_smoke'))
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or not 0 < args.seconds <= 20:
        raise ValueError('Duration must be greater than 0 and at most 20 seconds.')
    if not 0 < args.threshold <= 1:
        raise ValueError('Threshold must be greater than 0 and at most 1.')
    if not args.source.is_file():
        raise FileNotFoundError(args.source)
    model_path = Path('artifacts/models/accident.pt')
    model = YOLO(str(model_path))
    print(f'Model classes: {model.names}', flush=True)
    accident_ids = {index for index, name in model.names.items() if name.lower() == 'accident'}
    if not accident_ids:
        raise RuntimeError('Model has no Accident class.')
    device = 0 if torch.cuda.is_available() else 'cpu'
    capture = cv2.VideoCapture(str(args.source))
    if not capture.isOpened():
        capture.release()
        raise RuntimeError('Video could not be opened.')
    rows = []
    images = []
    strongest_score = -1
    strongest_image = None
    started = perf_counter()
    try:
        source_fps = capture.get(cv2.CAP_PROP_FPS)
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if not math.isfinite(source_fps) or source_fps <= 0 or width < 1 or height < 1:
            raise RuntimeError('Invalid source video metadata.')
        canvas_size = (640, max(1, round(640 * height / width)))
        sample_stride = max(1, round(source_fps / 5))
        for index in range(math.ceil(args.seconds * source_fps)):
            ok, frame = capture.read()
            if not ok:
                break
            if index % sample_stride:
                del frame
                continue
            result = model.predict(frame, device=device, conf=0.1, verbose=False,
                                   save=False, show=False, save_txt=False, save_crop=False)[0]
            boxes = []
            if result.boxes is not None:
                xy = result.boxes.xyxyn.cpu().tolist()
                scores = result.boxes.conf.cpu().tolist()
                classes = result.boxes.cls.int().cpu().tolist()
                for coordinates, score, class_id in zip(xy, scores, classes):
                    if class_id in accident_ids:
                        boxes.append({'xyxyn': coordinates, 'score': score, 'class': model.names[class_id]})
            del result, frame
            score = max((box['score'] for box in boxes), default=0.0)
            candidate = score >= args.threshold
            rows.append({'frame_index': index, 'time_seconds': index / source_fps,
                         'candidate_accident': candidate, 'max_score': score, 'boxes': boxes})
            canvas = Image.new('RGB', canvas_size, (12, 16, 28))
            draw = ImageDraw.Draw(canvas)
            for box in boxes:
                if box['score'] < args.threshold:
                    continue
                x1, y1, x2, y2 = box['xyxyn']
                draw.rectangle((round(x1 * (canvas_size[0]-1)), round(y1 * (canvas_size[1]-1)),
                                round(x2 * (canvas_size[0]-1)), round(y2 * (canvas_size[1]-1))),
                               outline=(255, 165, 80), width=3)
            images.append(canvas)
            if score > strongest_score:
                strongest_score = score
                strongest_image = canvas.copy()
            if len(rows) % 5 == 0:
                print(f'{index/source_fps:.1f}s | model score {score:.3f} | candidate: {candidate}', flush=True)
    finally:
        capture.release()
    elapsed = perf_counter() - started
    if not rows:
        raise RuntimeError('No video frames processed.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    duration_ms = max(10, round(1000 * sample_stride / source_fps))
    gif_path = args.output.with_suffix('.gif')
    images[0].save(gif_path, save_all=True, append_images=images[1:], duration=duration_ms, loop=0, optimize=False)
    strongest_image.save(args.output.with_suffix('.png'))
    with Image.open(gif_path) as saved:
        saved_frames = saved.n_frames
        for frame in ImageSequence.Iterator(saved):
            colors = frame.convert('RGB').getcolors(maxcolors=3)
            if colors is None or not {color for _, color in colors} <= {(12,16,28), (255,165,80)}:
                raise RuntimeError('Derived evidence palette verification failed.')
    summary = {'test': 'Pretrained accident inference smoke test; not accuracy evaluation',
               'source': str(args.source), 'source_fps': source_fps, 'model_classes': model.names,
               'model_sha256': hashlib.sha256(model_path.read_bytes()).hexdigest(),
               'torch_version': torch.__version__, 'ultralytics_version': ultralytics.__version__,
               'device': torch.cuda.get_device_name(0) if device == 0 else 'CPU',
               'sampled_frames': len(rows), 'saved_gif_frames': saved_frames,
               'sampling_fps': source_fps/sample_stride, 'threshold': args.threshold,
               'candidate_frames': sum(row['candidate_accident'] for row in rows),
               'maximum_model_score': strongest_score, 'extraction_seconds': elapsed,
               'derived_evidence_palette_verified': True, 'external_alerts': 'disabled',
               'limitations': 'Scores are not calibrated probabilities. Smoke tests do not establish accuracy; the author-provided accident sample is not a held-out evaluation. Box animation loses scene context.'}
    args.output.with_suffix('.json').write_text(json.dumps({'summary': summary, 'frames': rows}, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2), flush=True)
    print(f'Predictions: {args.output.with_suffix(".json")}', flush=True)


if __name__ == '__main__':
    main()

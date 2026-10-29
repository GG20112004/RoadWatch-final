"""Headless pretrained fight inference; no source previews or notifications."""
import argparse
from collections import deque
import json
import math
from pathlib import Path
import sys
from time import perf_counter

import cv2
import numpy as np
import onnxruntime as ort

# Reuse the upstream MIT-licensed preprocessing helper without changing its files.
UPSTREAM = Path(__file__).resolve().parents[1] / 'third_party/fight-detection/ViolenceDetector'
sys.path.insert(0, str(UPSTREAM))
from utilities import letterbox_image


def fight_score(logits):
    logits = np.asarray(logits, dtype=np.float64)
    if logits.shape != (1, 2) or not np.isfinite(logits).all():
        raise ValueError('Expected two finite classifier logits')
    values = np.exp(logits - logits.max(axis=1, keepdims=True))
    return float((values / values.sum(axis=1, keepdims=True))[0, 1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=UPSTREAM / 'demo.mp4')
    parser.add_argument('--seconds', type=float, default=10)
    parser.add_argument('--start', type=float, default=0)
    parser.add_argument('--output', type=Path, default=Path('storage/evidence/fight_smoke.json'))
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or not 0 < args.seconds <= 30 or not math.isfinite(args.start) or args.start < 0:
        raise ValueError('Choose 0 to 30 seconds of video and a nonnegative start time.')
    if not args.source.is_file():
        raise FileNotFoundError(args.source)
    model_dir = Path('artifacts/models/fight')
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    detector = ort.InferenceSession(str(model_dir / 'violence_yolo.onnx'), sess_options=options, providers=['CPUExecutionProvider'])
    classifier = ort.InferenceSession(str(model_dir / 'temporal_classifier.onnx'), sess_options=options, providers=['CPUExecutionProvider'])
    _, channels, height, width = detector.get_inputs()[0].shape
    if channels != 3 or not isinstance(height, int) or not isinstance(width, int):
        raise RuntimeError('Unsupported detector input dimensions')
    capture = cv2.VideoCapture(str(args.source))
    if not capture.isOpened():
        capture.release()
        raise RuntimeError('Cannot open video')
    features = deque(maxlen=8)
    rows = []
    started = perf_counter()
    sampled_frames = 0
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        if not math.isfinite(fps) or fps <= 0:
            raise RuntimeError('Invalid source FPS')
        interval = max(1, int(fps * 2.5 / 8))
        start_frame = round(args.start * fps)
        if start_frame:
            capture.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
        for relative_index in range(math.ceil(args.seconds * fps)):
            ok, frame = capture.read()
            if not ok:
                break
            if relative_index % interval:
                del frame
                continue
            # Match upstream code's actual BGR input, letterbox, 0..1 scaling and CHW layout.
            image, _, _, _ = letterbox_image(frame, (width, height))
            tensor = np.ascontiguousarray(image.transpose(2, 0, 1)[None], dtype=np.float32) / 255.0
            del frame, image
            outputs = detector.run(None, {detector.get_inputs()[0].name: tensor})
            features.append(np.asarray(outputs[-1][0], dtype=np.float32).copy())
            del outputs, tensor
            sampled_frames += 1
            timestamp = (start_frame + relative_index) / fps
            if len(features) < 8:
                rows.append({'time_seconds': timestamp, 'status': 'Insufficient temporal data', 'reason': 'Waiting for eight sampled feature frames', 'fight_score': None})
                continue
            sequence = np.asarray(features, dtype=np.float32)[None]
            if sequence.shape != (1, 8, 896, 15):
                raise RuntimeError(f'Unexpected feature sequence shape: {sequence.shape}')
            logits = classifier.run(None, {classifier.get_inputs()[0].name: sequence})[0]
            score = fight_score(logits)
            status = 'Candidate physical altercation' if score > 0.8 else 'Below fight threshold'
            rows.append({'time_seconds': timestamp, 'status': status, 'fight_score': score})
            print(f'{timestamp:.2f}s | fight score {score:.3f} | {status}', flush=True)
    finally:
        capture.release()
    scores = [row['fight_score'] for row in rows if row['fight_score'] is not None]
    if not scores:
        raise RuntimeError('Not enough video for a full feature window; no classification performed.')
    summary = {'test': 'Pretrained fight inference smoke test, without tracking or accuracy evaluation',
               'source': str(args.source), 'provider': detector.get_providers(),
               'onnxruntime_version': ort.__version__, 'source_fps': fps, 'sample_interval_frames': interval,
               'preprocessing': 'Upstream BGR letterbox, actual model size 320 high x 256 wide, float32 0..1',
               'sampled_frames': sampled_frames, 'classified_windows': len(scores),
               'candidate_windows': sum(score > 0.8 for score in scores), 'maximum_fight_score': max(scores),
               'inference_seconds_excluding_model_load': perf_counter()-started,
               'external_alerts': 'disabled',
               'limitations': 'Scores are uncalibrated. Fight activity does not establish road-rage motive. This test has no person tracking or pose quality integration.'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({'summary': summary, 'windows': rows}, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2), flush=True)
    print(f'Results: {args.output}', flush=True)


if __name__ == '__main__':
    main()

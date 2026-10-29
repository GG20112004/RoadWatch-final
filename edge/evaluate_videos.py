"""Evaluate real models offline, without evidence/incident writes or notifications."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from time import perf_counter

import cv2

from edge.live_monitor import LiveModels, TemporalWindow
from shared.evaluation import ROOT, MANIFEST, REPORT, ClipDecision, load_manifest, manifest_hash, report_metrics, model_file_hashes
from shared.incidents import sha256_file
from shared.live_incidents import POLICY, THRESHOLDS

MAX_VIDEO_SECONDS = 300  # Allows the complete 262-second upstream demo, without cropping labels.


def evaluate_clip(clip, models, root=ROOT):
    row = {**clip, 'status': 'failed', 'predictions': {kind: None for kind in THRESHOLDS}, 'samples': []}
    path = Path(root)/clip['path']
    if sha256_file(path) != clip['source_sha256']:
        row['error'] = 'Source file differs from the manifest hash.'
        return row
    capture = cv2.VideoCapture(str(path))
    started = perf_counter()
    decisions = {kind: ClipDecision(kind) for kind in THRESHOLDS}
    window = TemporalWindow()
    try:
        if not capture.isOpened():
            raise RuntimeError('Video cannot be opened.')
        fps, frames = capture.get(cv2.CAP_PROP_FPS), capture.get(cv2.CAP_PROP_FRAME_COUNT)
        if not math.isfinite(fps) or fps <= 0 or not math.isfinite(frames) or frames < 1 or frames/fps > MAX_VIDEO_SECONDS:
            raise RuntimeError(f'Expected a readable video with a known duration of at most {MAX_VIDEO_SECONDS} seconds.')
        stride = max(1, round(fps*2.5/8))
        decoded = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            index = decoded
            decoded += 1
            if decoded > math.ceil(MAX_VIDEO_SECONDS*fps):
                raise RuntimeError(f'Decoded duration exceeded {MAX_VIDEO_SECONDS} seconds.')
            if index % stride:
                del frame
                continue
            timestamp = index/fps
            accident, fight, boxes = models.infer(frame, window, timestamp)
            del frame, boxes
            scores = {'accident': accident, 'fight': fight}
            for kind, decision in decisions.items():
                decision.append(timestamp, scores[kind])
            row['samples'].append({'video_time_seconds': timestamp, **scores})
        if decoded < frames-1 or not row['samples']:
            raise RuntimeError('Video ended before its expected frames; excluding this clip.')
        row.update(status='complete', source_fps=fps, duration_seconds=decoded/fps,
            sampled_frames=len(row['samples']), sampling_fps=fps/stride,
            predictions={kind: decision.prediction for kind, decision in decisions.items()},
            valid_samples={kind: decision.valid_samples for kind, decision in decisions.items()},
            maximum_scores={kind: decision.maximum_score for kind, decision in decisions.items()})
    except Exception as error:
        row['error'] = str(error) if isinstance(error, (RuntimeError, ValueError)) else 'Model inference or video decoding failed.'
    finally:
        capture.release()
    row['processing_seconds'] = perf_counter()-started
    row['offline_sample_throughput'] = len(row['samples'])/row['processing_seconds'] if row['processing_seconds'] else None
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, default=MANIFEST)
    parser.add_argument('--output', type=Path, default=REPORT)
    args = parser.parse_args()
    manifest = load_manifest(args.manifest)
    print('Loading existing models. Thresholds unchanged; no training.', flush=True)
    started = perf_counter()
    models = LiveModels(enable_objects=False)
    weights = model_file_hashes()
    loaded_seconds = perf_counter()-started
    rows = []
    for clip in manifest['clips']:
        if clip['split'] == 'train':
            continue
        print('Evaluating:', clip['id'], flush=True)
        row = evaluate_clip(clip, models)
        rows.append(row)
        print(f"  {row['status']} | candidate presence: {row['predictions']}", flush=True)
    report = {'schema_version': 1, 'run_at_utc': datetime.now(timezone.utc).isoformat(),
        'manifest_sha256': manifest_hash(manifest), 'model_versions': models.versions, 'model_file_hashes': weights,
        'policy_version': POLICY, 'minimum_consecutive_samples': 2,
        'thresholds': {kind: {'value': threshold, 'strict': strict} for kind, (threshold, strict) in THRESHOLDS.items()},
        'scope': 'Preliminary whole-clip candidate-presence evaluation. This is not spatial/temporal localization accuracy, calibrated probability or per-camera live accuracy.',
        'limitations': 'Curated small set; model training overlap unknown; unknown labels and failed/insufficient clips excluded explicitly. Accuracy withheld when either class is absent. Source grouping does not detect visually similar re-encodings.',
        'model_load_seconds': loaded_seconds, 'total_seconds_including_load': perf_counter()-started,
        'production_database_modified': False, 'source_frames_saved': False, 'external_alerts': 'disabled',
        'clips': rows, 'metrics': report_metrics(rows)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix('.json.part')
    temporary.write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    temporary.replace(args.output)
    print(json.dumps(report['metrics'], indent=2), flush=True)
    print('Report:', args.output)


if __name__ == '__main__':
    main()

"""Saved-video integration smoke test; no webcam, production writes or accuracy claim."""
import argparse
import json
from pathlib import Path
import time

import cv2

from edge.live_monitor import ROOT, LiveModels, TemporalWindow
from shared.incidents import sha256_file


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', default='data/evaluation/walking-review.mp4')
    parser.add_argument('--seconds', type=float, default=17.)
    parser.add_argument('--sampling-fps', type=float, default=3.2)
    args = parser.parse_args()
    source = Path(args.source).resolve()
    if not source.is_file() or not 0 < args.seconds <= 60 or not 2 <= args.sampling_fps <= 15:
        raise ValueError('Use a local video and a duration up to 60 seconds')
    capture = cv2.VideoCapture(str(source))
    if not capture.isOpened():
        raise ValueError('Cannot open local test video')
    fps = capture.get(cv2.CAP_PROP_FPS)
    if fps <= 0:
        raise ValueError('Test video has no valid frame rate')
    models = LiveModels()
    models.prepare_teammate()
    window = TemporalWindow()
    window.teammate_enabled = True
    samples, scored, candidates, rows = 0, 0, [], []
    latencies, peaks = [], dict.fromkeys(models.teammate.classifier.classes, None)
    started = time.perf_counter()
    try:
        step = max(1, round(fps / args.sampling_fps))
        for index in range(0, int(args.seconds * fps), step):
            capture.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, frame = capture.read()
            if not ok:
                break
            models.infer(frame, window, index / fps + .001)
            del frame
            report = window.human_report
            if window.human_failed:
                raise RuntimeError(report['status'])
            samples += 1
            candidates.extend(window.human_candidates)
            latencies.append(report['pose_inference_ms'])
            for person in report['people']:
                rows.append({'time_seconds': index / fps, **person})
                if person['scores']:
                    scored += 1
                    for label, score in person['scores'].items():
                        peaks[label] = score if peaks[label] is None else max(peaks[label], score)
        result = {'test': 'Real saved-video full-model integration; not live capture or accuracy evaluation',
            'source': str(source.relative_to(ROOT)) if source.is_relative_to(ROOT) else source.name,
            'source_sha256': sha256_file(source), 'source_fps': fps, 'sampling_fps': fps / step,
            'sampled_frames': samples, 'scored_person_windows': scored,
            'maximum_reliable_pose_run': max((row['frames'] for row in rows), default=0),
            'candidate_counts': {kind: sum(row['kind'] == kind for row in candidates) for kind in ('fight', 'fall')},
            'maximum_class_scores': peaks, 'pose_backend': report['backend'],
            'mean_pose_inference_ms': sum(latencies) / len(latencies),
            'total_inference_seconds': time.perf_counter() - started,
            'threshold': .8, 'weights_reused': True, 'new_training': False,
            'production_database_modified': False, 'external_alerts': 'disabled',
            'limitations': 'No accuracy measurement. Missing/ambiguous poses reset history. Checkpoint training cadence is unconfirmed.',
            'person_windows': rows}
        path = ROOT / 'storage/integration' / f'teammate_video_{source.stem}_{args.sampling_fps:g}fps.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({key: value for key, value in result.items() if key != 'person_windows'}, indent=2))
        print('Report:', path)
    finally:
        capture.release()
        if models.teammate:
            models.teammate.close()


if __name__ == '__main__':
    main()

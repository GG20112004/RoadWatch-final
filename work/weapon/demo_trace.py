"""Record the EXPERIMENTAL possible-weapon detector's actual output for a demo clip, and a browser copy with those boxes
drawn (Claude, 23 Oct 2026). Unchanged detector: current hash-checked weights, conf 0.30, imgsz 640, 10 samples/s, the
existing rule (a box is CONFIRMED from the 2nd consecutive sample with a box; one candidate per episode).

Writes, keyed by the source's SHA-256 (no filenames or times are hard-coded anywhere):
  work/weapon/demo_traces/<sha256>.json                       every sample, its boxes, and confirmed candidates
  storage/dashboard_demo_previews/<sha256>-weapon-boxes.mp4   H.264 copy: unconfirmed boxes thin/yellow,
                                                              confirmed boxes thick/red, held until the next sample
  storage/dashboard_demo_previews/<sha256>-weapon-boxes.json  receipt (trace + preview hashes)
Usage: python work/weapon/demo_trace.py <video path>"""
import bisect, json, subprocess, sys
from pathlib import Path

import cv2

from edge.weapon_detector import PossibleWeaponDetector
from shared.incidents import sha256_file

ROOT = Path(__file__).resolve().parents[2]


def record(source):
    source = Path(source).resolve(); digest = sha256_file(source)
    detector = PossibleWeaponDetector()
    cap = cv2.VideoCapture(str(source)); fps = cap.get(cv2.CAP_PROP_FPS); step = max(1, round(fps / 10))
    samples, index = [], 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if index % step == 0:
            t = round(index / fps, 3)
            score, boxes = detector.update(frame, t)
            # detector.run_length >= 2 means this sample's boxes satisfy the existing two-in-a-row rule
            samples.append({'seconds': t, 'score': round(score, 4), 'confirmed': detector.run_length >= 2,
                            'boxes': [{**b, 'box': [round(v, 4) for v in b['box']]} for b in boxes]})
        index += 1
    cap.release()
    trace = {'source_sha256': digest, 'model': detector.version, 'threshold': detector.threshold,
             'sample_rate_per_second': round(fps / step, 2), 'fps': fps, 'decoded_frames': index, 'samples': samples,
             'candidates': detector.candidates, 'first_box_seconds': next((s['seconds'] for s in samples if s['boxes']), None),
             'first_confirmed_seconds': next((s['seconds'] for s in samples if s['confirmed']), None),
             'rule': 'confirmed = boxes in this and the previous sample (2 in a row); candidate at the 2nd sample'}
    out = ROOT / 'work/weapon/demo_traces' / f'{digest}.json'; out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(trace, indent=1), encoding='utf-8')
    return source, trace, out


def draw(source, trace, trace_path):
    ffmpeg = next((ROOT / 'tools/video-runtime/imageio_ffmpeg/binaries').glob('ffmpeg*.exe'))
    target = ROOT / 'storage/dashboard_demo_previews' / f"{trace['source_sha256']}-weapon-boxes.mp4"
    raw = target.with_suffix('.building.avi')
    times = [s['seconds'] for s in trace['samples']]
    cap = cv2.VideoCapture(str(source)); fps = cap.get(cv2.CAP_PROP_FPS)
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    writer = cv2.VideoWriter(str(raw), cv2.VideoWriter_fourcc(*'MJPG'), fps, (w, h)); index = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        sample = trace['samples'][max(0, bisect.bisect_right(times, index / fps + 1e-6) - 1)]
        for b in sample['boxes']:
            x1, y1, x2, y2 = [round(v * s) for v, s in zip(b['box'], (w, h, w, h))]
            color, width, text = ((0, 0, 255), 3, f"possible weapon (experimental) {b['score']:.2f}") if sample['confirmed'] \
                else ((0, 220, 255), 1, f"unconfirmed {b['score']:.2f}")
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, width)
            cv2.putText(frame, text, (x1, max(16, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, .5, color, 1)
        writer.write(frame); index += 1
    cap.release(); writer.release()
    subprocess.run([str(ffmpeg), '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(raw), '-c:v', 'libx264',
                    '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-fps_mode', 'passthrough', '-movflags', '+faststart',
                    str(target)], check=True, timeout=600)
    raw.unlink()
    receipt = {'source_sha256': trace['source_sha256'], 'trace_sha256': sha256_file(trace_path), 'preview_sha256': sha256_file(target),
               'frames': index, 'fps': fps, 'purpose': 'Browser playback of recorded detector boxes; not an inference input'}
    target.with_suffix('.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    return target


if __name__ == '__main__':
    src, tr, path = record(sys.argv[1])
    print(json.dumps({k: tr[k] for k in ('first_box_seconds', 'first_confirmed_seconds', 'candidates', 'threshold', 'decoded_frames')}))
    print('boxes at:', [(s['seconds'], 'C' if s['confirmed'] else 'u') for s in tr['samples'] if s['boxes']])
    print('preview:', draw(src, tr, path))

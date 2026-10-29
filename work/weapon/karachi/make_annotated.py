"""Burn the detector's ACTUAL boxes (inference.json) into an H.264 copy of the Karachi clip for Demo mode (Claude, 23 Oct 2026).
Each sampled frame's boxes are drawn until the next sample (10 per second). Nothing is re-detected or edited.
Output: storage/dashboard_demo_previews/karachi-weapon-boxes.mp4 + .json receipt (browser playback only).
Usage: python work/weapon/karachi/make_annotated.py"""
import bisect, json, subprocess
from pathlib import Path

import cv2

from shared.incidents import sha256_file

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / 'storage/dashboard_demo_previews/karachi-weapon-boxes.mp4'


def main():
    result = json.loads((HERE / 'inference.json').read_text(encoding='utf-8'))
    source = ROOT / result['source']
    if sha256_file(source) != result['source_sha256']:
        raise SystemExit('Source differs from the inference record.')
    ffmpeg = next((ROOT / 'tools/video-runtime/imageio_ffmpeg/binaries').glob('ffmpeg*.exe'))
    times = [s['seconds'] for s in result['samples']]
    cap = cv2.VideoCapture(str(source)); fps = cap.get(cv2.CAP_PROP_FPS)
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    raw = OUT.with_suffix('.building.avi')
    writer = cv2.VideoWriter(str(raw), cv2.VideoWriter_fourcc(*'MJPG'), fps, (w, h))
    index = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        t = index / fps
        sample = result['samples'][max(0, bisect.bisect_right(times, t + 1e-6) - 1)]
        for b in sample['boxes']:
            x1, y1, x2, y2 = [round(v * s) for v, s in zip(b['box'], (w, h, w, h))]
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 3)
            cv2.putText(frame, f"possible weapon (experimental) {b['score']:.2f}", (x1, max(22, y1 - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, .7, (0, 0, 255), 2)
        cv2.rectangle(frame, (0, h - 34), (w, h), (0, 0, 0), -1)
        cv2.putText(frame, 'Actual output of the EXPERIMENTAL possible-weapon detector (conf 0.30). Boxes are unverified; '
                    'many are false.', (10, h - 11), cv2.FONT_HERSHEY_SIMPLEX, .62, (255, 255, 255), 1)
        writer.write(frame); index += 1
    cap.release(); writer.release()
    subprocess.run([str(ffmpeg), '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(raw), '-c:v', 'libx264',
                    '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-fps_mode', 'passthrough',
                    '-movflags', '+faststart', str(OUT)], check=True, timeout=900)
    raw.unlink()
    receipt = {'source_sha256': result['source_sha256'], 'inference_sha256': sha256_file(HERE / 'inference.json'),
               'preview_sha256': sha256_file(OUT), 'frames': index, 'fps': fps,
               'purpose': 'Browser playback of recorded detector boxes; not an inference or evaluation input'}
    OUT.with_suffix('.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    print(json.dumps(receipt))


if __name__ == '__main__':
    main()

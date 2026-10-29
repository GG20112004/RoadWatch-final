"""Pass-1 review pages for the accepted extra3 fight candidates (Claude, 20 Oct 2026).

Source: work/tad_review/extra3_timelines/index.json (Codex: dedup-screened, accepted only; sha verified here).
6 videos per page, 12 timed frames each (evenly over the video), with violent UCA caption times listed under
UCF rows so the reviewer knows where to look. Output work/fight_extra3/pages/NN.jpg + index.json.
Pass 1 records scene (street / indoor / unclear) and approximate fight time ranges; exact 2 s windows are
confirmed in pass 2 (strips.py)."""
import hashlib
import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'work/tad_accident'))
from make_sheets import grab  # noqa: E402

OUT = ROOT / 'work/fight_extra3/pages'
VIOLENT = re.compile(r'\b(fight|fought|hit|hits|hitting|beat|beating|punch\w*|kick\w*|attack\w*|assault\w*|'
                     r'struggl\w*|wrestl\w*|push\w*|pull\w*|grab\w*|knock\w*|threw|stab\w*|slash\w*)\b', re.I)
FR, TW = 12, 160
TH = 90


def sha256(path):
    with open(path, 'rb') as s:
        return hashlib.file_digest(s, 'sha256').hexdigest()


def main():
    vids = sorted(json.loads((ROOT / 'work/tad_review/extra3_timelines/index.json').read_text(encoding='utf-8'))['videos'],
                  key=lambda v: v['video_id'])
    OUT.mkdir(parents=True, exist_ok=True)
    index = []
    for page in range(0, len(vids), 6):
        chunk = vids[page:page + 6]
        canvas = np.full((len(chunk) * (TH + 40), FR * TW, 3), 30, np.uint8)
        for r, v in enumerate(chunk):
            if sha256(ROOT / v['path']) != v['sha256']:
                raise SystemExit('hash mismatch ' + v['path'])
            end = v['frame_count'] / v['fps'] - 1 / v['fps']
            times = [round(float(t), 1) for t in np.linspace(0, end, FR)]
            y = r * (TH + 40)
            violent = [(round(c['start_seconds']), round(c['end_seconds'])) for c in v.get('uca_caption_segments') or []
                       if VIOLENT.search(c['caption'])]
            label = f"{r}: {v['video_id']}  {v['duration_seconds']:.1f}s  {v['publisher_category_for_retrieval']}"
            cv2.putText(canvas, label, (4, y + 15), cv2.FONT_HERSHEY_SIMPLEX, .5, (255, 255, 255), 1, cv2.LINE_AA)
            if violent:
                cv2.putText(canvas, 'violent captions: ' + ' '.join(f'{a}-{b}' for a, b in violent[:8]), (4, y + 34),
                            cv2.FONT_HERSHEY_SIMPLEX, .45, (120, 200, 255), 1, cv2.LINE_AA)
            for c, (t, f) in enumerate(grab(ROOT / v['path'], times)):
                if f is not None:
                    canvas[y + 40:y + 40 + TH, c * TW:(c + 1) * TW] = cv2.resize(f, (TW, TH), interpolation=cv2.INTER_AREA)
                cv2.putText(canvas, f'{t:.1f}', (c * TW + 2, y + 53), cv2.FONT_HERSHEY_SIMPLEX, .4, (0, 255, 255), 1, cv2.LINE_AA)
            index.append({'page': page // 6, 'row': r, 'id': v['video_id'], 'path': v['path'], 'sha256': v['sha256'],
                          'dataset': v['dataset'], 'category': v['publisher_category_for_retrieval'],
                          'duration': v['frame_count'] / v['fps'], 'violent_captions': violent})
        cv2.imwrite(str(OUT / f'{page // 6:02d}.jpg'), canvas, [cv2.IMWRITE_JPEG_QUALITY, 82])
        print('page', page // 6, flush=True)
    (OUT / 'index.json').write_text(json.dumps(index, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()

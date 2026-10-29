"""Pass 2 (Claude, 20 Oct 2026): 2 s candidate windows for every pass-1 fight/calm video, each shown as a strip
of 5 frames over the window, 4 windows per image. Fight candidates: every 2 s inside the pass-1 fight ranges
(<= 5 per video); calm candidates: every 2 s inside calm ranges (<= 4 per video, evenly spread).
Only windows confirmed on these strips are used. Output work/fight_extra3/strips/NN.jpg + strips/index.json"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'work/tad_accident'))
from make_sheets import grab  # noqa: E402

HERE = Path(__file__).parent
OUT = HERE / 'strips'
TW, TH = 384, 216


def windows(spans, limit, end):
    slots = []
    for a, b in spans:
        t = a
        while t + 2 <= min(b, end) + 1e-6:
            slots.append(round(t, 2)); t += 2
    if len(slots) > limit:
        slots = [slots[int(i * len(slots) / limit)] for i in range(limit)]
    return slots


def main():
    review = json.loads((HERE / 'pass1.json').read_text(encoding='utf-8'))['videos']
    pages = {r['id']: r for r in json.loads((HERE / 'pages/index.json').read_text(encoding='utf-8'))}
    cands = []
    for vid, r in sorted(review.items()):
        if r['kind'] == 'skip':
            continue
        end = pages[vid]['duration'] - .05
        for s in windows(r['ranges'], 5 if r['kind'] == 'fight' else 4, end):
            cands.append({'video': vid, 'kind': r['kind'], 'start': s})
    OUT.mkdir(parents=True, exist_ok=True)
    for n in range(0, len(cands), 4):
        chunk = cands[n:n + 4]
        canvas = np.full((len(chunk) * (TH + 24), 5 * TW, 3), 30, np.uint8)
        for r, c in enumerate(chunk):
            c['sheet'], c['row'] = n // 4, r
            times = [round(c['start'] + k * .45, 2) for k in range(5)]
            y = r * (TH + 24)
            cv2.putText(canvas, f"{r}: {c['video']}  {c['kind']}  {c['start']:.1f}-{c['start'] + 2:.1f}s", (4, y + 17),
                        cv2.FONT_HERSHEY_SIMPLEX, .55, (255, 255, 255), 1, cv2.LINE_AA)
            for k, (t, f) in enumerate(grab(ROOT / pages[c['video']]['path'], times)):
                if f is not None:
                    canvas[y + 24:y + 24 + TH, k * TW:(k + 1) * TW] = cv2.resize(f, (TW, TH), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(OUT / f'{n // 4:02d}.jpg'), canvas, [cv2.IMWRITE_JPEG_QUALITY, 82])
    (OUT / 'index.json').write_text(json.dumps(cands, indent=1), encoding='utf-8')
    print(len(cands), 'candidates on', (len(cands) + 3) // 4, 'sheets;',
          sum(c['kind'] == 'fight' for c in cands), 'fight /', sum(c['kind'] == 'calm' for c in cands), 'calm')


if __name__ == '__main__':
    main()

"""Merge review verdicts into review_verdicts.json.
stdin: one video per line:  <video id> | <verdict> | <camera> | <confidence> | <acc ranges> | <clr ranges> | <flags> | <note>
ranges like "5-10,13-end" ("-" = none; "end" = video end); flags: comma list (overlay) or "-".
acc = times where a collision or its aftermath is visibly in frame; clr = times verified accident-free."""
import json, sys
from pathlib import Path
path = Path(__file__).with_name('review_verdicts.json')
data = json.loads(path.read_text(encoding='utf-8'))
inv = {i['id']: i for i in json.loads(path.with_name('inventory.json').read_text(encoding='utf-8'))['items']}
def ranges(text, end):
    if text.strip() == '-': return []
    out = []
    for part in text.split(','):
        a, b = part.strip().split('-')
        a, b = float(a), (end if b == 'end' else float(b))
        assert 0 <= a < b <= end + .01, (part, end)
        out.append([a, round(min(b, end), 2)])
    return out
for line in sys.stdin:
    if not line.strip(): continue
    vid, verdict, camera, conf, acc, clr, flags, note = [x.strip() for x in line.split('|', 7)]
    assert vid in inv and verdict in ('accident', 'normal', 'exclude') and camera in ('fixed', 'ptz', 'edited') and conf in ('high', 'low'), line
    end = inv[vid]['frames'] / inv[vid]['fps']
    rec = {'verdict': verdict, 'camera': camera, 'confidence': conf, 'acc': ranges(acc, end), 'clr': ranges(clr, end),
           'overlay': 'overlay' in flags, 'note': note}
    assert verdict != 'accident' or rec['acc'], line
    data['videos'][vid] = rec
path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding='utf-8')
print(len(data['videos']), 'videos reviewed')

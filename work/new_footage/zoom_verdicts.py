"""Record second-pass (zoom sheet) verdicts into work/new_footage/verdicts.json (Claude, 20 Oct 2026).
stdin lines:  <zoom index number> | accident|exclude | <note>
Accepted clip: acc = [max(0, t-0.5), min(t+2.5, end)] (one window around the impact; brief crashes leave
the frame), clr = [0, t-1.5] when t >= 3.5 (t = publisher accident time,
whose crash Claude confirmed visually on the zoom sheet). Marked second_pass=true; training only."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
path = HERE / 'verdicts.json'
data = json.loads(path.read_text(encoding='utf-8'))
index = json.loads((HERE / 'zoom/index.json').read_text(encoding='utf-8'))
for line in sys.stdin:
    if not line.strip():
        continue
    n, verdict, note = [x.strip() for x in line.split('|', 2)]
    row = index[int(n)]
    assert verdict in ('accident', 'exclude'), line
    t, end = row['accident_time'], round(row['duration'] - .05, 2)
    rec = {'verdict': verdict, 'acc': [], 'clr': [], 'note': note, 'second_pass': True,
           'basis': f"publisher accident_time {t:.2f}s + visual confirmation on zoom sheet"}
    if verdict == 'accident':
        rec['acc'] = [[round(max(0, t - .5), 2), round(min(t + 2.5, end), 2)]]
        rec['accident_time'] = t
        rec['clr'] = [[0.0, round(t - 1.5, 2)]] if t >= 3.5 else []
    data['videos'][row['id']] = rec
path.write_text(json.dumps(data, indent=1), encoding='utf-8')
print(sum(v.get('second_pass', False) for v in data['videos'].values()), 'second-pass verdicts')

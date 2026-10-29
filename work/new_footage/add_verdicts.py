"""Record quick, high-confidence-only verdicts for Codex's new footage (Claude, 20 Oct 2026).
usage: add_verdicts.py accident|normal   (stdin lines; first field = video id or page.row, e.g. 3.5)
stdin lines:  <video id or page.row> | <verdict accident|normal|exclude> | <acc ranges> | <clr ranges> | <note>
ranges "a-b,c-end" in source seconds ("-" = none). Anything not clearly visible is "exclude".
Writes work/new_footage/verdicts.json."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
path = HERE / 'verdicts.json'
data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {
    'reviewer': 'Claude (quick visual review of compact timed pages, 20 Oct 2026; high-confidence only)',
    'method': 'Accident pages: 12 evenly spaced timed frames per video; normal pages: 8. acc = collision or '
              'aftermath visibly in frame; clr = verified accident-free and fight-free street scene. Fixed '
              'cameras, no burned-in overlays, clearly visible events only; everything else excluded.',
    'videos': {}}
duration, position = {}, {}
for kind in ('accident', 'normal'):
    rows = json.loads((HERE / f'pages/{kind}_index.json').read_text(encoding='utf-8'))
    for n, row in enumerate(rows):
        duration[row['id']] = row['duration']
        position[(kind, row['page'], n - 6 * row['page'])] = row['id']
KIND = sys.argv[1] if len(sys.argv) > 1 else 'accident'


def ranges(text, end):
    if text.strip() == '-':
        return []
    out = []
    for part in text.split(','):
        a, b = part.strip().split('-')
        a, b = float(a), end if b == 'end' else float(b)
        assert 0 <= a < b <= end + .05, (part, end)
        out.append([a, round(min(b, end), 2)])
    return out


for line in sys.stdin:
    if not line.strip():
        continue
    vid, verdict, acc, clr, note = [x.strip() for x in line.split('|', 4)]
    if vid.replace('.', '').isdigit() and '.' in vid:
        page, row = map(int, vid.split('.'))
        vid = position[(KIND, page, row)]
    assert vid in duration and verdict in ('accident', 'normal', 'exclude'), line
    rec = {'verdict': verdict, 'acc': ranges(acc, duration[vid]), 'clr': ranges(clr, duration[vid]), 'note': note}
    assert verdict != 'accident' or rec['acc'], line
    assert verdict != 'normal' or rec['clr'], line
    data['videos'][vid] = rec
path.write_text(json.dumps(data, indent=1), encoding='utf-8')
print(len(data['videos']), 'reviewed')

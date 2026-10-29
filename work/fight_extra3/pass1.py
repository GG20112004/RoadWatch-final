"""Record pass-1 verdicts (Claude, 20 Oct 2026). stdin: <page.row> | <scene street|indoor|unclear> |
<kind fight|calm|skip> | <ranges a-b,c-d or -> | <note>.  fight = clear fight visible in those ranges;
calm = calm street, ranges are verified fight-free; skip = indoor / ambiguous / no clear event.
Writes work/fight_extra3/pass1.json"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
index = {(r['page'], r['row']): r for r in json.loads((HERE / 'pages/index.json').read_text(encoding='utf-8'))}
path = HERE / 'pass1.json'
data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {
    'reviewer': 'Claude (visual review of 12-frame timed pages, 20 Oct 2026)', 'videos': {}}
for line in sys.stdin:
    if not line.strip():
        continue
    ref, scene, kind, ranges, note = [x.strip() for x in line.split('|', 4)]
    page, row = map(int, ref.split('.'))
    item = index[(page, row)]
    assert scene in ('street', 'indoor', 'unclear') and kind in ('fight', 'calm', 'skip'), line
    spans = []
    if ranges != '-':
        for part in ranges.split(','):
            a, b = part.split('-')
            b = item['duration'] if b == 'end' else float(b)
            assert 0 <= float(a) < b <= item['duration'] + .1, line
            spans.append([float(a), round(min(b, item['duration']), 2)])
    assert kind == 'skip' or (scene == 'street' and spans), line
    data['videos'][item['id']] = {'scene': scene, 'kind': kind, 'ranges': spans, 'note': note}
path.write_text(json.dumps(data, indent=1), encoding='utf-8')
print(len(data['videos']), 'reviewed')

"""Record pass-2 window verdicts (Claude, 20 Oct 2026). stdin: <sheet.row> | fight|no_fight|exclude | note
fight = visible violence in the 2 s strip; no_fight = calm street, no violence; exclude = anything else.
Writes work/fight_extra3/pass2.json"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
cands = {(c['sheet'], c['row']): c for c in json.loads((HERE / 'strips/index.json').read_text(encoding='utf-8'))}
path = HERE / 'pass2.json'
data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {
    'reviewer': 'Claude (2 s window strips, 5 frames each, 20 Oct 2026)', 'windows': {}}
for line in sys.stdin:
    if not line.strip():
        continue
    ref, verdict, note = [x.strip() for x in line.split('|', 2)]
    c = cands[tuple(map(int, ref.split('.')))]
    assert verdict in ('fight', 'no_fight', 'exclude'), line
    assert not (verdict == 'fight' and c['kind'] == 'calm'), line
    data['windows'][f"{c['video']}@{c['start']:.2f}"] = {'video': c['video'], 'start': c['start'], 'verdict': verdict, 'note': note}
path.write_text(json.dumps(data, indent=1), encoding='utf-8')
print(len(data['windows']), 'windows reviewed')

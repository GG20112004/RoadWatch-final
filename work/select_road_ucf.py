import json
from pathlib import Path

p=Path('work/road-source-probe');combined={}
for file in p.glob('UCFCrime_*.json'):
    if file.stat().st_size:combined.update(json.loads(file.read_text()))
(p/'uca-combined.json').write_text(json.dumps(combined),encoding='utf-8')
matches=[]
for key,item in combined.items():
    if not any(kind in key.lower() for kind in ('fighting','robbery','burglary')):continue
    whole=' '.join(item['sentences']).lower()
    if not any(term in whole for term in ('street','sidewalk','road','fence')):continue
    selected=[(t,s)for t,s in zip(item['timestamps'],item['sentences'])if any(term in s.lower() for term in ('street','sidewalk','road','fence','crowd','fall','fell','fight','rob','snatch'))]
    matches.append({'id':key,'duration':item['duration'],'matches':selected})
(p/'uca-road-matches.json').write_text(json.dumps(matches,indent=2),encoding='utf-8')
for kind in ('fighting','robbery','burglary'):
    subset=[m for m in matches if kind in m['id'].lower()]
    print(kind,'COUNT',len(subset))
    for m in subset[:10]:print(json.dumps(m))

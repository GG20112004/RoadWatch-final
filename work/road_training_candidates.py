import json,re
from pathlib import Path
x=json.loads(Path('work/road-source-probe/uca-combined.json').read_text())
for key in ['Fighting017_x264','Fighting020_x264','Fighting036_x264','Fighting039_x264','Fighting048_x264','Fighting010_x264']:
 print(key,json.dumps(x[key]))
normal=[(k,v) for k,v in x.items() if k.startswith('Normal') and v['duration']<150 and any(re.search(r'\b(street|roadside|road)\b',s,re.I) for s in v['sentences'])]
for k,v in normal[:12]:print(k,json.dumps(v))

import json
from pathlib import Path
from shared.training_data import inspect_manifest
proposals=json.loads(Path('work/road-fight-trial-proposals.json').read_text());windows=[]
for item in proposals:
 for n,start in enumerate(item['starts']):
  windows.append(dict(id=item['id']+'-'+str(n),path=item['path'],source_group=item['source_group'],source_sha256=item['source_sha256'],source_url=item['source_url'],split=item['split'],start_seconds=start,end_seconds=start+6,labels={'fight':item['label']},reviewer='Codex AI-assisted sampled-frame review',label_basis='Four sampled frames per six-second road/street window inspected alongside publisher UCA temporal descriptions. '+('Fighting observed/annotated within this interval.' if item['label'] else 'Road/street activity; no fight observed in sampled frames or described in this interval.'),training_overlap='Unknown for upstream pretrained backbones; sources disjoint from current street-fight demo.'))
# Same-camera non-fight windows reduce the easiest background shortcut.
for name in ('Fighting017_x264','Fighting039_x264','Fighting048_x264'):
 item=next(p for p in proposals if p['id']==name)
 windows.append(dict(id=name+'-prefight',path=item['path'],source_group=item['source_group'],source_sha256=item['source_sha256'],source_url=item['source_url'],split=item['split'],start_seconds=0.,end_seconds=6.,labels={'fight':False},reviewer='Publisher-assisted; needs explicit frame review before training',label_basis='UCA temporal annotations describe roadside walking/conversation or traffic before physical fighting.',training_overlap='Unknown'))
manifest=dict(schema_version=1,classes=['fight'],windows=windows,scope='Small road-only CNN-LSTM pilot, not deployment training; no source in street-fight demo used. Splits by original recording.',reserved_demo_sources=['Fighting027_x264','Robbery032_x264'],source_annotation='https://github.com/Xuange923/Surveillance-Video-Understanding')
Path('data/training/road-fight-trial.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps(inspect_manifest(manifest),indent=2))

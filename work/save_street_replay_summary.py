import json
from pathlib import Path
qa=json.loads(Path('work/street-fight-pair-qa.json').read_text())
manifest=json.loads(Path('data/road_demo/manifest.json').read_text())
clips={c['id']:c for c in manifest['clips']}
for key,value in qa.items():
 report=json.loads(Path(value['report']).read_text())
 value.update(source_sha256=clips[key]['sha256'],model_versions=report['model_versions'],threshold=report['thresholds']['fight'],minimum_consecutive_samples=2,reference_label=key.endswith('incident'),accuracy_claim=False)
Path('data/road_demo/fight_replay.json').write_text(json.dumps(qa,indent=2))

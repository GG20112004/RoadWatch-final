"""Record the selected-frame inspection separately from formal publisher labels."""
import json
from datetime import datetime,timezone
from shared.evaluation import ROOT
from shared.incidents import sha256_file
from edge.prepare_detrac import write_json

manifest=json.loads((ROOT/'data/evaluation/urfall-floor-controls/manifest.json').read_text(encoding='utf-8'))
notes={
    'urfd-adl-31':'Selected frames show standing, lowering to the floor, supported or lying floor-level movement, and later rising. The publisher ADL label is retained. No usable pose was recorded during sampled lying references.',
    'urfd-adl-32':'Selected frames show standing, lowering to the floor, supported or lying floor-level movement, and later rising. The publisher ADL label is retained. Sampled lying-reference pose coverage is partial.',
}
clips=[]
for clip in manifest['clips']:
    sheet=f"work/{clip['sequence']}-floor-research-review.jpg"
    clips.append({'id':clip['id'],'source_sha256':clip['source_sha256'],
                  'contact_sheet':sheet,'contact_sheet_sha256':sha256_file(ROOT/sheet),
                  'observation':notes[clip['id']]})
write_json(ROOT/'docs/floor-control-source-review.json',{
    'reviewer':'Codex assistant','reviewed_at_utc':datetime.now(timezone.utc).isoformat(),
    'method':'Eight predetermined approximately evenly spaced original RGB frames inspected per sequence; not a full continuous-video review.',
    'label_basis':'Formal references are publisher ADL categories; published depth lying references provide context. No labels changed to fit model outputs.',
    'timing_scope':'No independently verified RGB event boundaries, intent, injury or medical cause added.',
    'clips':clips})
print('Two source-assisted review notes saved with source and contact-sheet fingerprints.')

"""Configure the existing bounded URFD preparer in its own CLI process."""
from datetime import datetime,timezone
import json

from edge import prepare_urfall as preparer
from edge.prepare_detrac import write_json
from shared.evaluation import ROOT
from shared.incidents import sha256_file

DIRECTORY = ROOT/'data/evaluation/urfall-additional'
MANIFEST = DIRECTORY/'manifest.json'
FREEZE = DIRECTORY/'frozen-plan.json'
PLAN = ('fall-03','fall-04','adl-10','adl-11')
RULE_FILES = ('shared/scene_rules.py','shared/experimental_fall_rules.py')
MAX_TOTAL_BYTES = 512*1024*1024
MAX_ARCHIVE_BYTES = 160*1024*1024


def freeze_plan():
    expected = {'plan':list(PLAN),'rule_sha256':{p:sha256_file(ROOT/p) for p in RULE_FILES},
                'selection':'Next two camera-0 fall sequences; first two previously unused ADL sequences with publisher lying-posture references. Chosen before new inference.',
                'source_page':preparer.PAGE,'maximum_download_bytes':MAX_TOTAL_BYTES,
                'parameters':{'minimum_torso_pixels':12,'drop_ratio':.35,'upright_angle_below':35,
                              'horizontal_angle_above':60,'confirmation_observations':2,
                              'maximum_sample_gap':.7,'anchor_maximum_age':1.5,
                              'sampling':['current-3.2fps','script-default-stride3']}}
    if FREEZE.exists():
        saved=json.loads(FREEZE.read_text(encoding='utf-8'))
        if any(saved.get(k)!=v for k,v in expected.items()):
            raise ValueError('Additional fall selection or frozen rule differs; refusing silent retuning.')
        return saved
    DIRECTORY.mkdir(parents=True,exist_ok=True)
    saved={**expected,'frozen_before_download_at_utc':datetime.now(timezone.utc).isoformat()}
    write_json(FREEZE,saved)
    return saved


def main():
    frozen=freeze_plan()
    # This is an isolated offline CLI process. Original modules/files and their
    # default profile are unchanged; the dashboard never invokes this function.
    preparer.DIRECTORY=DIRECTORY
    preparer.MANIFEST=MANIFEST
    preparer.PLAN=PLAN
    preparer.MAX_TOTAL_BYTES=MAX_TOTAL_BYTES
    original_download=preparer.download
    used=[0]
    def bounded_download(name,limit):
        bound=min(MAX_ARCHIVE_BYTES if name.endswith('.zip') else limit,MAX_TOTAL_BYTES-used[0])
        receipt=original_download(name,bound)
        used[0]+=receipt['bytes']
        return receipt
    preparer.download=bounded_download
    manifest=preparer.prepare()
    manifest.update(selection=frozen['selection'],frozen_plan_sha256=sha256_file(FREEZE),
                    evaluation_scope='Additional original sequences at frozen rule settings; same staged dataset/rooms, not an independent-subject or road/street benchmark.')
    for clip in manifest['clips']:
        clip['split']='additional-development-check'
    manifest=preparer.prepare_previews(manifest)
    write_json(MANIFEST,manifest)
    print('Additional fall/control inputs prepared; original four-sequence manifest preserved.',flush=True)


if __name__=='__main__':
    main()

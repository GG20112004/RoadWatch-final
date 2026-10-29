"""Two source-normal floor controls, using isolated existing CLI profiles."""
from datetime import datetime,timezone
import json

from edge import prepare_additional_falls as profile
from edge.prepare_detrac import write_json
from shared.evaluation import ROOT
from shared.incidents import sha256_file

DIRECTORY=ROOT/'data/evaluation/urfall-floor-controls'
MANIFEST=DIRECTORY/'manifest.json'
FREEZE=DIRECTORY/'frozen-plan.json'
PLAN=('adl-31','adl-32')
RULE_FILES=('shared/scene_rules.py','shared/experimental_fall_rules.py','shared/fall_box_experiment.py')


def freeze_plan():
    expected={'plan':list(PLAN),'rule_sha256':{p:sha256_file(ROOT/p) for p in RULE_FILES},
        'selection':'Two previously unused publisher ADL sequences with lying references, selected as floor-activity controls before new inference.',
        'parameters':{'minimum_torso_pixels':12,'drop_ratio':.35,'upright_angle_below':35,
            'horizontal_angle_above':60,'confirmation_observations':2,'maximum_sample_gap':.7,
            'anchor_maximum_age':1.5,'sampling':['current-3.2fps','script-default-stride3'],
            'box_hypothesis':{'height_ratio_at_most':.55,'pixel_aspect_above':1.1,
                              'upright_pixel_aspect_below':.8,'border_margin':.01,
                              'anchor_minimum_observations':2,'allow_clipped_anchor_variants':[True,False]}}}
    if FREEZE.exists():
        saved=json.loads(FREEZE.read_text(encoding='utf-8'))
        if any(saved.get(k)!=v for k,v in expected.items()): raise ValueError('Frozen floor-control selection/rules changed.')
        return saved
    DIRECTORY.mkdir(parents=True,exist_ok=True)
    saved={**expected,'frozen_before_download_at_utc':datetime.now(timezone.utc).isoformat()}
    write_json(FREEZE,saved)
    return saved


def main():
    profile.DIRECTORY=DIRECTORY; profile.MANIFEST=MANIFEST; profile.FREEZE=FREEZE
    profile.PLAN=PLAN; profile.MAX_TOTAL_BYTES=384*1024*1024
    profile.freeze_plan=freeze_plan
    profile.main()
    print('Two normal floor controls ready; previous profiles preserved.',flush=True)


if __name__=='__main__': main()

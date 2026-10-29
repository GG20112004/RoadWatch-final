"""Frozen torso and box-collapse hypotheses on new normal floor recordings."""
import json

from edge import check_additional_falls as runner
from edge.prepare_floor_controls import MANIFEST,FREEZE,freeze_plan
from edge.prepare_detrac import write_json
from shared.evaluation import ROOT
from shared.fall_box_experiment import BoxCollapseExperiment
from shared.incidents import sha256_file

OUTPUT=ROOT/'storage/teammate_evaluation/floor-controls.json'
CODE=('edge/check_floor_controls.py','edge/prepare_floor_controls.py','shared/fall_box_experiment.py')


def box_replay(raw,size):
    experiments={'box_loose':BoxCollapseExperiment(True),'box_border_guard':BoxCollapseExperiment(False)}
    events={name:[] for name in experiments}
    for s in raw['samples']:
        objects=[{'track_id':p['track_id'],'class_name':'person','box':p['box'],'keypoints':p.get('keypoints')} for p in s['people']]
        for name,rules in experiments.items(): events[name].extend(rules.update(s['time_seconds'],objects,size))
    return events


def main():
    runner.MANIFEST=MANIFEST; runner.FREEZE=FREEZE; runner.freeze_plan=freeze_plan
    runner.OUTPUT=OUTPUT; runner.CODE=(*runner.CODE,*CODE)
    result=runner.check()
    manifest=json.loads(MANIFEST.read_text(encoding='utf-8'))
    numeric=json.loads((ROOT/result['numeric_cache_path']).read_text(encoding='utf-8'))
    for row in result['clips']:
        clip=next(c for c in manifest['clips'] if c['id']==row['id'])
        raw=next(c for c in numeric['clips'] if c['id']==row['id'] and c['policy']==row['policy'])
        h,w=clip['size_hw']
        row['events'].update(box_replay(raw,(w,h)))
    # Diagnose the consumed missed-fall example without relabelling it or modifying its cache.
    earlier_path=ROOT/'storage/teammate_evaluation/additional-falls.json'
    earlier=json.loads(earlier_path.read_text(encoding='utf-8'))
    old_manifest_path=ROOT/earlier['manifest_path']
    if sha256_file(old_manifest_path)!=earlier['manifest_sha256']: raise ValueError('Earlier source manifest changed.')
    old_manifest=json.loads(old_manifest_path.read_text(encoding='utf-8'))
    earlier_cache=ROOT/earlier['numeric_cache_path']
    if sha256_file(earlier_cache)!=earlier['numeric_cache_sha256']: raise ValueError('Earlier numeric pose cache changed.')
    old=json.loads(earlier_cache.read_text(encoding='utf-8'))
    missed=next(r for r in old['clips'] if r['id']=='urfd-fall-03' and r['policy']=='script-default-stride3')
    missed_clip=next(c for c in old_manifest['clips'] if c['id']==missed['id'])
    if sha256_file(ROOT/missed_clip['path'])!=missed['source_sha256']: raise ValueError('Missed-fall source bytes changed.')
    h,w=missed_clip['size_hw']
    result['missed_fall_diagnostic']={'id':'urfd-fall-03','source_sha256':missed['source_sha256'],
        'earlier_report_sha256':sha256_file(earlier_path),
        'events':box_replay(missed,(w,h)),
        'scope':'Consumed development case; loose box anchors may be clipped and cannot establish a reliable fall.'}
    result['limitations'].append('Box-collapse hypotheses are offline and depend on image geometry; intentional floor movement may resemble falls.')
    result['test']='Normal floor controls and clipped-anchor diagnostic; all hypotheses remain offline'
    result['diagnostic_dependencies']={earlier_path.relative_to(ROOT).as_posix():sha256_file(earlier_path),
        old_manifest_path.relative_to(ROOT).as_posix():sha256_file(old_manifest_path),
        earlier_cache.relative_to(ROOT).as_posix():sha256_file(earlier_cache),missed_clip['path']:missed['source_sha256']}
    write_json(OUTPUT,result)
    # Save the final enriched report alongside this run's numeric cache.
    write_json((ROOT/result['numeric_cache_path']).parent/'report.json',result)
    print(json.dumps({'missed_fall_diagnostic':result['missed_fall_diagnostic'],
        'floor_events':[{'id':r['id'],'rate':r['policy'],'events':r['events']} for r in result['clips']]},indent=2),flush=True)


if __name__=='__main__': main()

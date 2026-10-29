"""Unchanged crowd-rule demo search. Frozen footage is dedup reference only."""
from pathlib import Path
from datetime import datetime,timezone
import json,sys,hashlib,shutil
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
OUT=ROOT/'work/demo_rules/clip_refresh';OUT.mkdir(exist_ok=True)
from edge.rules_extract import DemoObservations
from edge.rules_demo import DemoRules


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def frozen_media():
    paths=set();digests={}
    def walk(v):
        if isinstance(v,dict):
            for x in v.values():walk(x)
        elif isinstance(v,list):
            for x in v:walk(x)
        elif isinstance(v,str) and v.lower().endswith(('.mp4','.avi','.mov','.mkv')):
            p=ROOT/v
            if p.is_file():paths.add(p.resolve())
    for p in (ROOT/'data/evaluation').glob('*test*.json'):
        digests[p.relative_to(ROOT).as_posix()]=sha(p);walk(json.loads(p.read_text()))
    return paths,digests


def main():
    before=OUT/'before'
    if not before.exists():
        before.mkdir()
        for name in ['DEMO_VIDEOS/README.md','DEMO_VIDEOS/RULES_DEMOS.json','work/demo_rules/final-status.json','work/demo_rules/HANDOVER.md']:
            dest=before/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,dest)
        shutil.copytree(ROOT/'DEMO_VIDEOS/RULES_crowd_risk',before/'DEMO_VIDEOS/RULES_crowd_risk')
    frozen,digests=frozen_media()
    (OUT/'frozen-reference-manifests.json').write_text(json.dumps(dict(manifests=digests,media=[p.relative_to(ROOT).as_posix() for p in sorted(frozen)]),indent=2))
    candidates=[]
    for folder in ['mot20_street_pedestrians','mot20_outdoor','mot17_street_pedestrians','mot15_tud_pedestrians']:
        receipt=json.loads((ROOT/'data/external'/folder/'receipt.json').read_text())
        for row in receipt['files']:
            if str(row['path']).endswith('.mp4'):candidates.append(row['path'])
    candidates.extend(['data/external/mot15_waiting_controls/raw/PETS09-S2L1-raw.mp4',
                       'data/external/uhd_static_traffic/raw/Sc4_Road traffic.mp4'])
    # Whole existing sequences: no speed-up, camera crop, threshold changes or test scoring.
    model=DemoObservations();summaries=[]
    for path in candidates:
        p=ROOT/path
        if p.resolve() in frozen:raise ValueError('Candidate is frozen: '+path)
        identity=sha(p);out=OUT/(p.stem+'.json')
        if out.exists():
            result=json.loads(out.read_text());assert result['sha256']==identity
        else:
            cache=model.extract(p,pose=False,imgsz=640)
            rule=DemoRules(['crowd_risk']);rows=[]
            for r in cache['observations']:
                rows.append(dict(seconds=r['seconds'],**rule.update(r['seconds'],r['objects'],cache['size'],r['camera_motion'])[0]))
            result=dict(path=path,sha256=identity,model_settings=cache['identity'],size=cache['size'],duration_seconds=cache['duration_seconds'],
                        alarm_seconds=[r['seconds'] for r in rows if r['alarm']],samples=rows,
                        purpose='Crowded-scene development probe, not stampede-labelled or accuracy evaluation')
            out.write_text(json.dumps(result,indent=2))
        summary={k:result[k] for k in ['path','sha256','duration_seconds','alarm_seconds']}
        summary.update(max_people=max(r.get('people',0) for r in result['samples']),
                       max_speed=max((r['median_speed'] for r in result['samples'] if r.get('median_speed') is not None),default=0))
        summaries.append(summary);print(json.dumps(summary),flush=True)
        (OUT/'crowd-candidates.json').write_text(json.dumps(summaries,indent=2))
    assert all(sha(ROOT/p)==h for p,h in digests.items())


if __name__=='__main__':main()

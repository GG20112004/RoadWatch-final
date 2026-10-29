"""Run opt-in rules on consumed demos/declared controls, never frozen evaluation."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from edge.rules_extract import DemoObservations
from edge.rules_demo import DemoRules,LABEL


def main():
    out=ROOT/'work/demo_rules';library={c['id']:c for c in json.loads((ROOT/'data/road_demo/manifest.json').read_text())['clips']}
    # Fixed before observing results: normal pedestrian recordings and traffic controls.
    extra=json.loads((ROOT/'work/tad_review/street_negatives_timelines/index.json').read_text())['videos']
    tud=next(c for c in extra if 'TUD-Crossing' in c['path'])
    mot=next(c for c in extra if 'MOT17-08' in c['path'])
    controls={
        'restricted_zone':[library['street-mugging-normal'],dict(id='extra-TUD-Crossing',path=tud['path'],max_seconds=12)],
        'stopped_vehicle':[library['street-accident-normal'],library['street-wrong_way-normal']],
        'fall':[library['street-fight-normal'],dict(id='extra-TUD-Crossing',path=tud['path'],max_seconds=12)],
        'crowd_risk':[library['street-fight-normal'],dict(id='extra-MOT17-08',path=mot['path'],max_seconds=12)],
        'mugging':[library['street-fight-normal'],dict(id='extra-TUD-Crossing',path=tud['path'],max_seconds=12)]}
    (out/'predeclared-controls.json').write_text(json.dumps(controls,indent=2))
    model=DemoObservations();summary=[]
    for step,kind in enumerate(['restricted_zone','stopped_vehicle','fall','crowd_risk','mugging'],2):
        results=[];ids=['street-'+kind+'-incident','street-'+kind+'-normal']
        for clip in [library[k] for k in ids]+controls[kind]:
            pose=kind=='fall';imgsz=1280 if kind in ('stopped_vehicle','fall') else 640
            cache=model.extract(ROOT/clip['path'],pose=pose,imgsz=imgsz,max_seconds=clip.get('max_seconds'))
            rule=DemoRules([kind]);rows=[]
            for sample in cache['observations']:
                result=rule.update(sample['seconds'],sample['objects'],cache['size'],sample['camera_motion'])[0]
                rows.append(dict(seconds=sample['seconds'],**result))
            result=dict(id=clip['id'],kind=kind,path=clip['path'],sha256=cache['identity']['sha256'],status=LABEL,
                        purpose='initial tuning pair' if clip['id'] in ids else 'predeclared extra development check; not tuned on',
                        model_settings=cache['identity'],alarm_seconds=[r['seconds'] for r in rows if r['alarm']],samples=rows)
            (out/(kind+'-'+clip['id']+'.json')).write_text(json.dumps(result,indent=2));results.append(result)
            print('STEP',step,kind,clip['id'],'alarms',result['alarm_seconds'],flush=True)
        passed=bool(results[0]['alarm_seconds']) and not results[1]['alarm_seconds']
        report=dict(kind=kind,status=LABEL,pair_passed=passed,results=results)
        (out/(kind+'-summary.json')).write_text(json.dumps(report,indent=2));summary.append(report)
        with (ROOT/'CODEX_WORKLOG.md').open('a',encoding='utf-8') as f:f.write(f'\n22 October 2026 — Step{step} {kind} initial demo checks: pair_passed={passed}; '+str([(r['id'],r['alarm_seconds']) for r in results])+'. Default new-rule configuration; no original policy/model/threshold edits. Extra checks are development probes, not labelled held-out accuracy tests.\n')
    (out/'rules-summary.json').write_text(json.dumps(summary,indent=2))
if __name__=='__main__':main()

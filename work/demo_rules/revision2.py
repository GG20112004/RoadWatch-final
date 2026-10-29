"""One bounded demo-pair revision; all control responses reported unchanged."""
from pathlib import Path
import sys,json,shutil
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from edge.rules_extract import DemoObservations
from edge.rules_demo import DemoRules,LABEL

def main():
    out=ROOT/'work/demo_rules';old=out/'initial-reports';old.mkdir(exist_ok=True)
    for f in out.glob('*-summary.json'):
        if f.is_file() and not (old/f.name).exists():shutil.copy2(f,old/f.name)
    library={c['id']:c for c in json.loads((ROOT/'data/road_demo/manifest.json').read_text())['clips']}
    controls=json.loads((out/'predeclared-controls.json').read_text());model=DemoObservations();summaries=[]
    with (ROOT/'CODEX_WORKLOG.md').open('a',encoding='utf-8') as f:f.write('\n22 October 2026 — Bounded revision2, chosen from initial demo-pair diagnostics only: fall upright uses reliable torso angle +20px body height (removes box-width arm-spread rejection); crowd sudden-motion ratio1.5 instead of initial2.0, same0.4s dwell/count/density; stopped-video same8s timer, fixed far-road ROI [.25,.18,.95,.75] for both incident and comparison; mugging uses1280px inference to probe tiny-person recall. Original detector confidence, tracker settings, weights and all existing thresholds unchanged. Initial reports preserved. Controls are not used to choose changes; report every response.\n')
    for kind in ['stopped_vehicle','fall','crowd_risk','mugging']:
        ids=['street-'+kind+'-incident','street-'+kind+'-normal'];results=[]
        cases=[library[i] for i in ids]+controls[kind]
        for clip in cases:
            roi=[.25,.18,.95,.75] if kind=='stopped_vehicle' else None
            img=1280 if kind in ('stopped_vehicle','fall','mugging') else 640
            cache=model.extract(ROOT/clip['path'],pose=kind=='fall',imgsz=img,max_seconds=clip.get('max_seconds'),roi=roi)
            rule=DemoRules([kind]);samples=[]
            for r in cache['observations']:samples.append(dict(seconds=r['seconds'],**rule.update(r['seconds'],r['objects'],cache['size'],r['camera_motion'])[0]))
            result=dict(id=clip['id'],kind=kind,path=clip['path'],sha256=cache['identity']['sha256'],status=LABEL,purpose='tuning pair' if clip['id'] in ids else 'predeclared development control, not tuned on',model_settings=cache['identity'],alarm_seconds=[r['seconds'] for r in samples if r['alarm']],samples=samples)
            results.append(result);print('REVISION2',kind,clip['id'],result['alarm_seconds'],flush=True)
        report=dict(kind=kind,status=LABEL,revision=2,pair_passed=bool(results[0]['alarm_seconds']) and not results[1]['alarm_seconds'],results=results)
        (out/(kind+'-summary.json')).write_text(json.dumps(report,indent=2));summaries.append(report)
        with (ROOT/'CODEX_WORKLOG.md').open('a',encoding='utf-8') as f:f.write('\n22 October 2026 — Revision2 '+kind+': '+str([(r['id'],r['alarm_seconds']) for r in results])+f'; pair_passed={report["pair_passed"]}. No held-out accuracy metric computed.\n')
    (out/'revision2-summary.json').write_text(json.dumps(summaries,indent=2))
if __name__=='__main__':main()

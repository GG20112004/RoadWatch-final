"""Replace only the new crowd demo, preserving its previous source and trace."""
from pathlib import Path
import sys,json,hashlib,shutil
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
OUT=ROOT/'work/demo_rules/clip_refresh'
from edge.rules_runner import run_case


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    dedup=json.loads((OUT/'dedup-report.json').read_text())
    data=json.loads((ROOT/'DEMO_VIDEOS/RULES_DEMOS.json').read_text())
    choices={'incident':'MOT20-04-raw','normal':'MOT17-04-DPM-raw'}
    traces=OUT/'pack_traces';traces.mkdir(exist_ok=True)
    fresh=[]
    for role,name in choices.items():
        result=json.loads((OUT/(name+'.json')).read_text())
        screening=next(r for r in dedup['queries'] if r['sha256']==result['sha256'])
        if not screening['no_frozen_match']:raise ValueError('Frozen-test lookalike cannot be installed.')
        if bool(result['alarm_seconds'])!=(role=='incident'):raise ValueError('Pair does not qualify.')
        result.update(kind='crowd_risk',status='rule-based, demo-tuned, not measured',
                      purpose='Selected development demonstration; MOT tracking footage has no stampede ground truth')
        path=ROOT/result['path'];assert sha(path)==result['sha256']
        destination=ROOT/'DEMO_VIDEOS/RULES_crowd_risk'/(role+'.mp4')
        shutil.copy2(path,destination);assert sha(destination)==result['sha256']
        trace=traces/('crowd-'+role+'.json');trace.write_text(json.dumps(result,indent=2))
        case=next(c for c in data['clips'] if c['id']=='crowd_risk-'+role)
        case.update(sha256=result['sha256'],expected_alarm_seconds=result['alarm_seconds'],
                    trace=trace.relative_to(ROOT).as_posix(),trace_sha256=sha(trace),original_path=result['path'],
                    model_settings=result['model_settings'],duration_seconds=result['duration_seconds'],
                    license='CC BY-NC-SA 3.0, MOTChallenge; original-source conditions apply',
                    source_page='https://motchallenge.net/data/MOT20/' if role=='incident' else 'https://motchallenge.net/data/MOT17/',
                    interpretation='Crowd motion proxy candidate; no verified surge/panic/stampede ground truth' if role=='incident' else 'Calmer street comparison; no crowd-rule alarm')
    status=next(s for s in data['statuses'] if s['kind']=='crowd_risk')
    status.update(incident_alarm_seconds=[11.6,36.0],normal_alarm_seconds=[],
                  notes='Dense MOT20-04 square movement vs calmer full35s MOT17-04 street. Unchanged count/occupancy/motion rule. Candidate alarms at11.6s/36.0s; no labelled surge or stampede proof. Selected development pair, not measured accuracy.',
                  additional_probes='work/demo_rules/clip_refresh/crowd-candidates.json')
    (ROOT/'DEMO_VIDEOS/RULES_DEMOS.json').write_text(json.dumps(data,indent=2))
    (ROOT/'work/demo_rules/final-status.json').write_text(json.dumps(data,indent=2))
    # New copied-source identity forces a fresh observation extraction, not reuse of the original-path probe cache.
    for role in choices:
        case='crowd_risk-'+role;result=run_case(case,recompute=True)
        matches=result['alarm_seconds']==result['recorded_alarm_seconds']
        if not matches:raise ValueError('Fresh packaged replay failed: '+case)
        (OUT/('fresh-'+case+'.json')).write_text(json.dumps(result,indent=2))
        fresh.append(dict(case=case,alarm_seconds=result['alarm_seconds'],matches=matches,sha256=result['sha256']))
        print(json.dumps(fresh[-1]),flush=True)
    (OUT/'fresh-crowd-verification.json').write_text(json.dumps(dict(clips=fresh,all_match=all(r['matches'] for r in fresh),
        rule_source_sha256=sha(ROOT/'edge/rules_demo.py'),threshold_changes=False,frozen_test_scoring=False),indent=2))


if __name__=='__main__':main()

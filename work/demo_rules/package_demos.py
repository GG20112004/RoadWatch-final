"""Publish byte-identical qualifying demo pairs; do not touch original verification."""
from pathlib import Path
import sys,json,shutil
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from shared.incidents import sha256_file
from edge.rules_demo import LABEL

def main():
    out=ROOT/'work/demo_rules';entries=[];statuses=[]
    fight=json.loads((out/'fight-summary.json').read_text());summaries=[dict(kind='fight',status='trained video model, demo replay; not remeasured',pair_passed=bool(fight[0]['alarm_seconds']) and not fight[1]['alarm_seconds'],results=fight)]
    summaries += [json.loads((out/(k+'-summary.json')).read_text()) for k in ['restricted_zone','stopped_vehicle','fall','crowd_risk','mugging']]
    for report in summaries:
        kind=report['kind'];status=report['status'];results=report['results'];passed=report['pair_passed'];pair=[]
        if passed:
            folder='OWN_MODEL_fight' if kind=='fight' else 'RULES_'+kind
            for role,result in zip(['incident','normal'],results[:2]):
                source=ROOT/result['path'];assert sha256_file(source)==result['sha256']
                target=ROOT/'DEMO_VIDEOS'/folder/(role+source.suffix)
                target.parent.mkdir(exist_ok=True)
                if target.exists():assert sha256_file(target)==result['sha256']
                else:shutil.copy2(source,target)
                assert sha256_file(target)==result['sha256']
                trace=out/'pack_traces'/f'{kind}-{role}.json';trace.parent.mkdir(exist_ok=True)
                trace.write_text(json.dumps(result,indent=2))
                alarm=result['alarm_seconds'];pair.append(dict(id=kind+'-'+role,kind=kind,role=role,file=target.relative_to(ROOT/'DEMO_VIDEOS').as_posix(),sha256=result['sha256'],expected_alarm_seconds=alarm,status=status,trace=trace.relative_to(ROOT).as_posix(),trace_sha256=sha256_file(trace),original_path=result['path'],model_settings=result.get('model_settings'),model=result.get('model'),threshold=.50 if kind=='fight' else None))
            entries.extend(pair)
        extras=[dict(id=r['id'],path=r['path'],alarm_seconds=r['alarm_seconds'],purpose=r['purpose']) for r in results[2:]]
        statuses.append(dict(kind=kind,status=status,demo_pair_passed=passed,incident_alarm_seconds=results[0]['alarm_seconds'],normal_alarm_seconds=results[1]['alarm_seconds'],extra_checks=extras,performance='not measured',notes={
            'fight':'Pinned run20261020T090129666898Z at0.50; two consecutive high causal2s windows. Demo timings are not frozen-test scores.',
            'restricted_zone':'Virtual demo boundary only; does not establish real restriction or permission. TUD pedestrian control enters the same virtual polygon and also alarms.',
            'stopped_vehicle':'MISSED target in low-resolution highway footage. Other normal traffic control alarms at8s; not a qualifying pair. Do not demo as working.',
            'fall':'Upright torso -> hip drop -> horizontal torso held0.6s; detector IDs/pose quality still limit transfer.',
            'crowd_risk':'Possible group surge: count/occupancy + 1.5x median motion held0.4s. NOT validated stampede prediction/probability.',
            'mugging':'WEAK sequence heuristic misses the bag-snatch clip; short/fragmented person tracks, rider occlusion. No qualifying pair; do not claim a theft detector.'}[kind]))
    manifest=dict(schema_version=1,client_date='2026-10-22',purpose='Demo replay only; all clips consumed in development, not independent evaluation',existing_verification_untouched=True,statuses=statuses,clips=entries,rule_source_sha256=sha256_file(ROOT/'edge/rules_demo.py'),fight_source_sha256=sha256_file(ROOT/'edge/rules_fight.py'),alarms_are_confirmed_incidents=False,emergency_services_connected=False)
    (ROOT/'DEMO_VIDEOS/RULES_DEMOS.json').write_text(json.dumps(manifest,indent=2))
    (out/'final-status.json').write_text(json.dumps(manifest,indent=2))
    print('PACK',len(entries),'clips',sum(s['demo_pair_passed'] for s in statuses),'qualifying pairs',flush=True)
if __name__=='__main__':main()

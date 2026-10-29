"""Opt-in original-model/rule replay for the NEW demo pack, separate from live policy.

Usage: python -m edge.rules_runner --case fall-incident [--recompute]
Default verifies and returns already recorded demo observations. --recompute
explicitly reruns demo inference, never frozen evaluation or model training.
Neither path writes existing databases or triggers audio/emergency requests.
"""
from pathlib import Path
import argparse,json,math,time
from shared.incidents import sha256_file
from edge.rules_demo import DemoRules

ROOT=Path(__file__).resolve().parents[1]


def read_case(case_id,root=ROOT):
    root=Path(root).resolve();data=json.loads((root/'DEMO_VIDEOS/RULES_DEMOS.json').read_text())
    case=next((c for c in data['clips'] if c['id']==case_id),None)
    if case is None:raise ValueError('Unknown/unqualified demo case.')
    source=(root/'DEMO_VIDEOS'/case['file']).resolve()
    if not source.is_relative_to(root/'DEMO_VIDEOS') or not source.is_file() or sha256_file(source)!=case['sha256']:
        raise ValueError('Demo source missing, escaped or changed.')
    trace=(root/case['trace']).resolve()
    if not trace.is_relative_to(root/'work/demo_rules') or not trace.is_file() or sha256_file(trace)!=case['trace_sha256']:
        raise ValueError('Demo trace missing, escaped or changed.')
    code='edge/rules_fight.py' if case['kind']=='fight' else 'edge/rules_demo.py'
    pinned=data['fight_source_sha256' if case['kind']=='fight' else 'rule_source_sha256']
    if sha256_file(root/code)!=pinned:raise ValueError('Demo rule implementation differs from its verification.')
    result=json.loads(trace.read_text())
    if result['sha256']!=case['sha256']:raise ValueError('Trace is for a different source.')
    actual=[r['seconds'] for r in result['samples'] if r['alarm']]
    if actual!=result['alarm_seconds'] or actual!=case['expected_alarm_seconds']:
        raise ValueError('Expected demo times disagree with the recorded detector trace.')
    if any(not math.isfinite(t) or t<0 for t in actual):raise ValueError('Invalid recorded alarm time.')
    if case['role']=='normal' and actual:raise ValueError('Normal comparison did not stay quiet.')
    if case['role']=='incident' and not actual:raise ValueError('Incident did not qualify.')
    return case,source,result


def run_case(case_id,*,root=ROOT,recompute=False):
    root=Path(root).resolve();case,source,result=read_case(case_id,root)
    if recompute:
        if case['kind']=='fight':
            import cv2
            from edge.rules_fight import FightDemoScorer
            model=FightDemoScorer();cap=cv2.VideoCapture(str(source));fps=cap.get(5);n=int(cap.get(7));i=0;rows=[]
            try:
                if not cap.isOpened() or not math.isfinite(fps) or fps<=0:raise ValueError('Unreadable demo source.')
                while True:
                    ok,frame=cap.read()
                    if not ok:break
                    row=model.update(frame,i/fps)
                    if row:rows.append(row)
                    i+=1
                if i<n-2 or not rows:raise ValueError('Incomplete fight replay; cannot verify pair.')
            finally:cap.release()
        else:
            from edge.rules_extract import DemoObservations
            settings=case['model_settings'];engine=DemoObservations();cache=engine.extract(source,
                pose=settings['pose'],imgsz=settings['imgsz'],fps=settings['sample_fps'],max_seconds=settings['max_seconds'],roi=settings.get('roi'))
            rule=DemoRules([case['kind']]);rows=[]
            for r in cache['observations']:rows.append(dict(seconds=r['seconds'],**rule.update(r['seconds'],r['objects'],cache['size'],r['camera_motion'])[0]))
        result={**result,'samples':rows,'alarm_seconds':[r['seconds'] for r in rows if r['alarm']]}
        if sha256_file(source)!=case['sha256']:raise ValueError('Demo source changed during replay.')
    return {**result,'case_id':case_id,'playback_file':str(source),'recomputed':recompute,
            'recorded_alarm_seconds':case['expected_alarm_seconds'],'status':case['status'],
            'read_only_replay':not recompute,'training_or_frozen_test_scoring':False}


def playback_alerts(case_id,player_seconds,*,root=ROOT):
    """Pure saved-timeline adapter for Claude: source time -> stable labelled alerts.

    These are recorded DEMO alarms, not current live detections. Supply the
    returned stable IDs to the existing latch; do not trigger on a risk index.
    """
    if not math.isfinite(player_seconds) or player_seconds<0:raise ValueError('Invalid player time.')
    case,_,result=read_case(case_id,root)
    return [dict(id=f'demo-rule:{case_id}:{t:.3f}',kind=case['kind'],seconds=t,
                 label=case['kind'].replace('_',' ')+' — recorded demo candidate',status=case['status'],recorded_demo=True)
            for t in result['alarm_seconds'] if player_seconds>=t]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--case',required=True);parser.add_argument('--recompute',action='store_true');args=parser.parse_args()
    result=run_case(args.case,recompute=args.recompute);out=ROOT/'work/demo_rules/replays';out.mkdir(exist_ok=True)
    target=out/(args.case+'-'+str(time.time_ns())+'.json');target.write_text(json.dumps(result,indent=2))
    print(json.dumps(dict(case=args.case,alarm_seconds=result['alarm_seconds'],recomputed=args.recompute,report=str(target))))
if __name__=='__main__':main()

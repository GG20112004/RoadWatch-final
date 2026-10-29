"""Verify exact packaged development files; never load a frozen test manifest."""
from pathlib import Path
import sys,json,gc
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from edge.rules_runner import run_case


def main():
    manifest=json.loads((ROOT/'DEMO_VIDEOS/RULES_DEMOS.json').read_text())
    output=ROOT/'work/demo_rules/pack_verification';output.mkdir(exist_ok=True)
    rows=[]
    for case in manifest['clips']:
        result=run_case(case['id'],recompute=True)
        (output/(case['id']+'.json')).write_text(json.dumps(result,indent=2))
        match=result['alarm_seconds']==case['expected_alarm_seconds']
        row=dict(id=case['id'],sha256=case['sha256'],alarm_seconds=result['alarm_seconds'],expected_alarm_seconds=case['expected_alarm_seconds'],matches=match)
        rows.append(row);print(json.dumps(row),flush=True)
        gc.collect()
        import torch
        if torch.cuda.is_available():torch.cuda.empty_cache()
    report=dict(purpose='Full packaged development replay only; no accuracy evaluation',clips=rows,
                all_match=all(r['matches'] for r in rows),frozen_tests_scored=False)
    (output/'summary.json').write_text(json.dumps(report,indent=2))
    if not report['all_match']:raise RuntimeError('A packaged demo did not reproduce; do not claim verification.')


if __name__=='__main__':main()

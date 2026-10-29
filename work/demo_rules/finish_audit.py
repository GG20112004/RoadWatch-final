"""Read-only invariant audit, writing only this task's completion report."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,re

ROOT=Path(__file__).resolve().parents[2]


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def main():
    backup=json.loads((ROOT/'work/demo_rules/backup.json').read_text())
    protected=json.loads(Path(backup['protected_baseline']).read_text())
    changed=[];missing=[]
    for name,expected in protected.items():
        path=ROOT/name
        if not path.is_file():missing.append(name)
        elif digest(path)!=expected:changed.append(name)
    before=json.loads((Path(backup['path'])/'sha256.json').read_text())
    old_changed=[name for name,sha in before.items() if name!='DEMO_VIDEOS/README.md' and '__pycache__' not in name
                 and (not (ROOT/name).is_file() or digest(ROOT/name)!=sha)]
    verification=json.loads((ROOT/'work/demo_rules/pack_verification/summary.json').read_text())
    log=(ROOT/'work/demo_rules/full-suite.log').read_text(encoding='utf-8-sig')
    tests=re.search(r'Ran (\d+) tests in ([\d.]+)s',log)
    report=dict(completed_utc=datetime.now(timezone.utc).isoformat(),backup=backup['path'],
                protected=dict(checked=len(protected),changed=changed,missing=missing),
                existing_backed_up_sources_changed_excluding_allowed_readme=old_changed,
                packaged_clips_verified=len(verification['clips']),all_packaged_alarm_times_match=verification['all_match'],
                software_tests=dict(count=int(tests[1]) if tests else None,seconds=float(tests[2]) if tests else None,
                                    passed=log.rstrip().endswith('OK'),log='work/demo_rules/full-suite.log'),
                new_sources={p.relative_to(ROOT).as_posix():digest(p) for pattern in ('edge/rules_*.py','tests/test_rules_*.py') for p in ROOT.glob(pattern)},
                new_manifest_sha256=digest(ROOT/'DEMO_VIDEOS/RULES_DEMOS.json'),
                qualifying_pairs=['fight','restricted_zone','fall','crowd_risk'],failed_pairs=['stopped_vehicle','mugging'],
                frozen_test_scoring=False,retraining=False,existing_model_or_threshold_edits=False,
                dashboard_or_shared_edits_by_codex=False,handover='work/demo_rules/HANDOVER.md')
    (ROOT/'work/demo_rules/completion.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    if changed or missing or not verification['all_match'] or not report['software_tests']['passed']:
        raise RuntimeError('Task invariants failed; inspect completion report.')


if __name__=='__main__':main()

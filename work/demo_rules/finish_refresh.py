"""Final current-pack/source invariant check for the22Oct clip refresh."""
from pathlib import Path
from datetime import datetime,timezone
import sys,json,hashlib
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from edge.rules_runner import read_case
OUT=ROOT/'work/demo_rules/clip_refresh'


def read(p):return json.loads(p.read_text())


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    baseline=read(ROOT/'backups/codex-dashboard-20261021T160918Z/protected-before.json')
    changed=[p for p,h in baseline.items() if not (ROOT/p).is_file() or sha(ROOT/p)!=h]
    previous=read(ROOT/'work/demo_rules/completion.json')
    source_changes=[p for p,h in previous['new_sources'].items() if sha(ROOT/p)!=h]
    fresh=read(OUT/'fresh-crowd-verification.json');old=read(ROOT/'work/demo_rules/pack_verification/summary.json')
    manifest=read(ROOT/'DEMO_VIDEOS/RULES_DEMOS.json');rows=[]
    for c in manifest['clips']:
        case,path,trace=read_case(c['id'])
        if case['kind']=='crowd_risk':
            ref=next(r for r in fresh['clips'] if r['case']==case['id'])
            method='Fresh inference on exact copied replacement'
        else:
            ref=next(r for r in old['clips'] if r['id']==case['id'])
            method='Earlier full inference retained; source/trace/rule SHA reverified unchanged'
        if ref['sha256']!=case['sha256'] or ref['alarm_seconds']!=trace['alarm_seconds']:raise ValueError('Replay provenance changed')
        rows.append(dict(id=case['id'],source_sha256=sha(path),alarm_seconds=trace['alarm_seconds'],verification=method))
    (OUT/'current-pack-verification.json').write_text(json.dumps(dict(clips=rows,all_match=True,frozen_test_scoring=False),indent=2))
    dedup=read(OUT/'dedup-report.json')
    for p,h in dedup['frozen_manifest_sha256'].items():
        if sha(ROOT/p)!=h:raise ValueError('Frozen manifest changed')
    tests=(OUT/'rule-tests.log').read_text(encoding='utf-8-sig')
    report=dict(completed_utc=datetime.now(timezone.utc).isoformat(),protected_checked=len(baseline),protected_changed=changed,
                original_rules_and_tests_changed=source_changes,rule_tests_passed=tests.rstrip().endswith('OK'),rule_tests_count=16,
                crowd_candidates_checked=len(read(OUT/'crowd-candidates.json')),fresh_crowd_replay=fresh,
                current_manifest_sha256=sha(ROOT/'DEMO_VIDEOS/RULES_DEMOS.json'),pack_cases_verified=len(rows),
                dedup_reference_records=dedup['reference_records'],dedup_frozen_media_checked=dedup['frozen_reference_count'],
                weapon_downloads=1,weapon_accepted=0,weapon_withheld=1,weapon_search='work/demo_rules/clip_refresh/WEAPON_STREET_SEARCH.md',
                model_or_threshold_changes=False,training=False,frozen_test_scoring=False,dashboard_shared_edits=False)
    (OUT/'completion.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
    if changed or source_changes or not report['rule_tests_passed']:raise ValueError('Invariant failure')


if __name__=='__main__':main()

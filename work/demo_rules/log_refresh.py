"""Append the final source/demo audit note; keep other agents' logs untouched."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'work/demo_rules/clip_refresh'


def main():
    receipt_path=OUT/'weapon_candidates/receipt.json';receipt=json.loads(receipt_path.read_text())
    receipt.update(disposition='WITHHELD: outdoor restaurant seating view does not clearly establish a street/road; handgun identity/visibility not adequately verified. Commons PD assertion retained, underlying camera-owner provenance not independently certified. Not a DEMO_VIDEOS source.',
                   dedup_report='work/demo_rules/clip_refresh/dedup-report.json',frozen_test_match=False)
    receipt_path.write_text(json.dumps(receipt,indent=2))
    (OUT/'weapon_candidates/withheld-receipt.json').write_text(json.dumps(dict(count=1,files=[receipt],accepted_count=0),indent=2))
    note='''

## 22 October 2026 — Denser crowd demo refresh and street-handgun search complete

Gowri requested better source footage with the existing group-motion rule. Ownership retained: no dashboard/shared/source/model/threshold edits; all helpers/results under work/demo_rules/, permitted DEMO_VIDEOS edits and this required log. Backed up previous new-pack manifest, README, crowd files and handover under work/demo_rules/clip_refresh/before/ before replacing anything. Old numeric traces and initial verification retained unchanged for audit.

**Crowd search:** ran the unchanged crowd rule at640px/5fps over14 complete existing sequences: five MOT20 outdoor/street, four MOT17 street, three TUD, PETS09-S2L1 and UHD Sc4 traffic. Full results: clip_refresh/crowd-candidates.json; not accuracy/test scoring. Several ordinary pedestrian recordings also alarm. In particular full MOT17-08 alarms14.6/15.4s (the prior12s probe was quiet), MOT17-09 alarms5.4s, PETS09 alarms25.29/83.29/84.57s. Preserve these limitations; pair selection is demo development, not validation.

**Installed crowd pair:** full MOT20-04 dense outdoor square83.2s -> alarms11.6/36.0s; full MOT17-04-DPM calmer street35.0s -> none. Both byte-identical source copies, no speed change/crop/re-encode. Model has at most37 detected people in MOT20-04, not an actual total-person accuracy claim. Visually inspected frames around11.6/36.0s and the normal sequence; crowded square is evident. These are ordinary unlabelled MOT scenes, NOT verified panic or a stampede. `incident.mp4` means rule candidate demonstration only. Declared source rights: CC BY-NC-SA3.0/MOTChallenge plus original-source conditions, preserved licence pages and receipts. Original model/rule/track thresholds unchanged.

**Fresh packaged replay:** both exact replacement files inferred again, reproduced11.6/36.0s and quiet normal. clip_refresh/fresh-crowd-verification.json + refresh-crowd-verification.log. Current pack's8 cases source/code/trace hashes verified, six other files/traces unchanged: clip_refresh/current-pack-verification.json. RULES_DEMOS.json, final-status.json, README and HANDOVER updated. Claude must invalidate any old cached crowd video/timeline/4.2s alarm; case IDs/filenames stay the same but SHAs change. No dashboard edit or automatic restart.

**Weapon search:** checked Commons street/police CCTV, CamNuvem author README, ACF author paper/repository, firearm-action dataset, and existing SCVD/Seville source evidence. No accepted genuine street/road CCTV handgun clip with sufficiently documented reusable rights. Indoor car-wash office/lobby, bodycam, taser, staged school/campus and existing shop examples were not substituted. NYPD gas-station candidate carries a licence-review-needed notice; not downloaded/installed. See clip_refresh/WEAPON_STREET_SEARCH.md for source URLs/terms/rejection reasons.

One bounded candidate download: Commons Karachi outdoor-eatery original WebM12,336,174bytes, SHA3021be5d2d496827aedf641edf13d4be214d6d7d60ae8b99c946329bba25af9b. Commons asserts automated-CCTV public domain, camera-owner rights/provenance not independently certified. Candidate is WITHHELD: reviewed image does not clearly establish a road/street or sufficient handgun identity/visibility. Kept only under work/demo_rules/clip_refresh/weapon_candidates/ with source/licence HTML, SHA receipt, withheld receipt and32-frame review sheet. No weapon model loaded; no detection/alarm claim. Existing protected experimental shop clip unchanged.

**Dedup:** selected crowd files and the downloaded weapon candidate screened by SHA and48 sampled full/border-trim aHash<=8 AND pHash<=12, against22,789 retained reference records/252,152 descriptors, including684 fresh-SHA-checked frozen-plan/test reference media. No frozen match for any candidate. MOT17-04 has a same-camera hit to non-frozen MOT17-03; disclosed, not treated as independent evidence. Weapon candidate has no exact/perceptual hit but still fails scene/rights qualification. Frozen media read ONLY for duplicate screening, never passed to detectors. Reference cache dated21Oct with fresh checking of frozen and potential-hit references; sparse hashes do not prove exhaustive independence. All frozen manifests unchanged.

**Final checks:**16 rule/replay tests PASS; no rule/test source edits relative to earlier completion;220 protected files checked,0 changed/missing. No retraining, frozen-test scoring, model replacement, threshold changes or dashboard/shared edits. All own inference/download/audit helpers finished. Follow-up completion record: work/demo_rules/clip_refresh/completion.json. Earlier298-test full-suite result and initial completion record remain historical; this follow-up reran the16 relevant tests because only demo assets/metadata/helpers/docs changed.
'''
    with (ROOT/'CODEX_WORKLOG.md').open('a',encoding='utf-8') as f:f.write(note)


if __name__=='__main__':main()

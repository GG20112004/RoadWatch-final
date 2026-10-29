"""Headless replay of every street-library clip through the full road-video check (Claude, 19 Oct 2026).

Runs exactly what the dashboard's "Start road video detection" runs (edge.road_video_check.RoadVideoCheck
with road_profile(clip) defaults: crowd + experimental pose fall on, teammate model off, direction/lane
only where a reviewed config exists, no restricted zone), but faster than real time and without a
browser. Each clip writes its own versioned run folder + report.json under
storage/integration/road-video-check/<UTC>/; this script adds replay-<UTC>.json/.md summaries there.
No thresholds, models or live settings are changed; no camera is opened; external alerts stay disabled.
The reference labels ("incident"/"normal") are reported beside the result but never used by the checks.
Usage: python scripts/run_road_replay.py [--video-accident] [clip_id ...]
  --video-accident  also run the offline 4 s R(2+1)D accident candidate (recorded, never alarms)
"""
from datetime import datetime, timezone
import json
import sys
import time

from edge.road_video_check import RoadVideoCheck, road_profile, DIRECTORY
from shared.street_video_library import street_videos


def peak(rows, key):
    values = [r[key] for r in rows if r.get(key) is not None]
    return round(max(values), 4) if values else None


def main(selected, video_accident=False):
    clips = street_videos()
    ids = selected or list(clips)
    models, scorer, results = None, None, []
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    for n, cid in enumerate(ids, 1):
        clip = clips[cid]
        check = RoadVideoCheck()
        check.models = models
        check.video_accident = scorer if video_accident else None
        started = time.time()
        row = {'clip': cid, 'anomaly': clip['anomaly'], 'reference_role': clip['role'],
               'source': clip.get('source_path'), 'sha256': clip['sha256']}
        try:
            profile = {**road_profile(clip), 'video_accident_enabled': video_accident}
            check.start_video(clip['absolute_path'], None, show_camera=False, realtime=False, profile=profile)
            models, scorer = check.models, check.video_accident
            while check.running():
                time.sleep(.5)
            worker = next(iter(check.workers.values()))
            path = check.save_report(alarm_state={'headless': True, 'browser_alarm': 'not run'})
            report = json.loads(path.read_text(encoding='utf-8'))
            rows = worker.score_rows()
            row.update(status=report['status'], verdict=report['verdict'], report=str(path.relative_to(DIRECTORY.parents[2])),
                       confirmations=[{'category': c.get('category'), 'clock': c.get('clock')} for c in report['confirmations']],
                       saved_candidates=report['saved_candidate_count'], rule_candidates=report['rule_candidate_count'],
                       peak_accident=peak(rows, 'accident'), peak_fight=peak(rows, 'fight'),
                       peak_stalled=peak(rows, 'stalled'), peak_wrong_way=peak(rows, 'wrong_way'), peak_crowd=peak(rows, 'crowd'),
                       peak_video_accident=report['video_accident']['peak'],
                       video_accident_candidates=report['video_accident']['candidates'],
                       samples=len(rows), coverage=report['coverage'], seconds=round(time.time() - started, 1))
        except Exception as error:  # report the failure for this clip and continue with the rest
            row.update(status='FAILED', error=f'{type(error).__name__}: {error}', seconds=round(time.time() - started, 1))
        results.append(row)
        print(f"[{n}/{len(ids)}] {cid}: {row['status']} — {row.get('verdict', row.get('error'))} "
              f"({len(row.get('confirmations', []))} confirmations, {row['seconds']} s)", flush=True)
    summary = {'run_utc': stamp, 'test': 'Headless replay of the 16 street-library clips through the unchanged road-video '
               'check; development demonstrations, not an accuracy benchmark (several pairs share source footage and '
               'all clips were consumed in development).', 'model_versions': dict(models.versions) if models else None,
               'clips': results}
    out = DIRECTORY / f'replay-{stamp}.json'
    out.write_text(json.dumps(summary, indent=2, allow_nan=False), encoding='utf-8')
    lines = [f'# Road-video replay {stamp}', '', summary['test'], '',
             '| Clip | Reference | Status | Confirmations | Peak acc. | Peak fight | Offline video acc. (peak / candidates) | Verdict |',
             '|---|---|---|---|---|---|---|---|']
    for r in results:
        conf = ', '.join(f"{c['category']} @{c['clock']}s" for c in r.get('confirmations', [])) or '—'
        video = ', '.join(f"@{c['clock']}s" for c in r.get('video_accident_candidates') or []) or '—'
        lines.append(f"| {r['clip']} | {r['reference_role']} | {r['status']} | {conf} | {r.get('peak_accident')} | "
                     f"{r.get('peak_fight')} | {r.get('peak_video_accident')} / {video} | {r.get('verdict', r.get('error'))} |")
    out.with_suffix('.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f'Summary: {out}')
    return 0 if all(r['status'] == 'Replay complete' for r in results) else 1


if __name__ == '__main__':
    args = sys.argv[1:]
    raise SystemExit(main([a for a in args if a != '--video-accident'], '--video-accident' in args))

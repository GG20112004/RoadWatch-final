"""Verify the DEMO_VIDEOS pack (Claude, 21 Oct 2026). Not an accuracy test: replays each demo file in full through the
unchanged road-video check (same worker, models, thresholds and per-clip camera profile as the dashboard's library
replay) and records when alarms fire. The experimental weapon clip runs with the possible-weapon option only to record
when its boxes appear; that option never alarms. Writes DEMO_VIDEOS/verification.json."""
from datetime import datetime, timezone
import json
import tempfile
import time
from pathlib import Path

from edge.live_monitor import LiveModels
from edge.road_video_check import CAMERA, RoadVideoWorker, road_profile
from shared.incidents import sha256_file
from shared.live_incidents import LiveIncidentRecorder
from shared.scene_events import SceneEventRecorder
from shared.street_video_library import street_videos, ROOT

DEMO = ROOT / 'DEMO_VIDEOS'
PAIRS = [('accident/accident_INCIDENT_t-bone.mp4', 'street-accident-incident', 'incident'),
         ('accident/accident_NORMAL_traffic.mp4', 'street-accident-normal', 'normal'),
         ('wrong_way/wrong_way_INCIDENT_roundabout.mp4', 'street-wrong_way-incident', 'incident'),
         ('wrong_way/wrong_way_NORMAL_traffic.mp4', 'street-wrong_way-normal', 'normal'),
         ('EXPERIMENTAL_possible_weapon/EXPERIMENTAL_handgun_shop_robbery.avi', None, 'experimental')]


def main():
    library, models, results = street_videos(), LiveModels(), []
    tmp = Path(tempfile.mkdtemp(dir=str(ROOT / 'storage/detrac/tmp')))
    for rel, clip_id, role in PAIRS:
        path = DEMO / rel
        profile = road_profile(library[clip_id]) if clip_id else road_profile({'source_path': ''})
        profile = {**profile, 'detection_source': None, 'weapon_enabled': role == 'experimental'}
        run = tmp / path.stem; db = run / 'incidents.sqlite3'; digest = sha256_file(path)
        rec = LiveIncidentRecorder(run, db, CAMERA, models.versions, mode='offline video replay', source=rel, source_sha256=digest)
        rules = SceneEventRecorder(run, db, CAMERA, models.versions, config=profile, mode='offline video replay')
        worker = RoadVideoWorker(path, digest, models, rec, False, False, profile=profile, rule_recorder=rules)
        if role == 'experimental':
            from edge.weapon_detector import PossibleWeaponDetector
            worker.weapon = PossibleWeaponDetector()
        worker.start()
        while worker.thread.is_alive():
            time.sleep(.3)
        report = worker.report()
        results.append({'file': rel, 'sha256': digest, 'role': role, 'status': report['status'],
                        'duration_seconds': report['duration_seconds'],
                        'alarms': [{'category': c.get('category'), 'seconds': round(c.get('clock'), 2)} for c in report['confirmations']],
                        'possible_weapon_candidates_seconds': [c['clock'] for c in report['possible_weapon']['candidates']]
                                                              if role == 'experimental' else None,
                        'profile': {k: profile['traffic'][k] for k in ('wrong_way_enabled', 'stalled_enabled', 'direction', 'lane')}})
        print(rel, report['status'], results[-1]['alarms'], results[-1]['possible_weapon_candidates_seconds'] or '')
    (DEMO / 'verification.json').write_text(json.dumps({
        'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'model_versions': dict(models.versions),
        'note': 'Full-file replay of each demo file through the unchanged road-video check. Development clips; not an accuracy test.',
        'results': results}, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()

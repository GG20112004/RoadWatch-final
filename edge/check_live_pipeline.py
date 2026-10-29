"""Replay saved numeric predictions through live grouping in an isolated store."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile

import cv2
from PIL import Image, ImageSequence

from shared.incidents import sha256_file
from shared.live_incidents import LiveIncidentRecorder, PALETTE
from shared.review import list_incidents

ROOT = Path(__file__).resolve().parents[1]


def main():
    candidate_counts = {}
    verified_hashes, palette_verified = 0, True
    reference = datetime(2000, 1, 1, tzinfo=timezone.utc)  # Explicitly synthetic test clock.
    with tempfile.TemporaryDirectory(prefix='road-pipeline-check-') as directory:
        test_root = Path(directory)
        database = test_root/'storage/incidents.sqlite3'
        for kind in ('accident', 'fight'):
            report = json.loads((ROOT/f'storage/evidence/{kind}_smoke.json').read_text(encoding='utf-8'))
            rows = report['frames'] if kind == 'accident' else report['windows']
            capture = cv2.VideoCapture(str(ROOT/Path(report['summary']['source'])))
            try:
                size = (int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
            finally:
                capture.release()
            if min(size) <= 0:
                raise RuntimeError('Source dimensions unavailable. Rerun the inference demo first.')
            recorder = LiveIncidentRecorder(test_root, database, f'CHECK-REPLAY-{kind.upper()}',
                {'accident': 'saved-accident-smoke', 'fight': 'saved-fight-smoke'}, session_id=f'check-{kind}')
            for row in rows:
                timestamp = row['time_seconds']
                boxes = [{'box': region['xyxyn'], 'kind': 'Accident region'} for region in row.get('boxes', []) if region['score'] >= 0.6]
                recorder.record(time_seconds=timestamp, observed_at_utc=(reference+timedelta(seconds=timestamp)).isoformat(),
                    accident_score=row['max_score'] if kind == 'accident' else None,
                    fight_score=row['fight_score'] if kind == 'fight' else None, boxes=boxes, source_size=size)
            recorder.flush('integration replay ended')
            candidate_counts[kind] = recorder.saved_count
        for event in list_incidents(database):
            path = test_root/event['evidence']['path']
            if sha256_file(path) != event['evidence']['sha256']:
                raise RuntimeError('Recorded evidence hash does not match.')
            verified_hashes += 1
            with Image.open(path) as image:
                for frame in ImageSequence.Iterator(image):
                    palette_verified &= set(frame.convert('RGB').get_flattened_data()) <= set(PALETTE.values())
        if not palette_verified:
            raise RuntimeError('Unexpected colors in private evidence.')
    result = {'test': 'Saved numeric-score integration replay; not live capture or accuracy evaluation',
              'policy': 'Two consecutive high-score samples; no threshold changes',
              'saved_test_candidates': candidate_counts, 'verified_evidence_hashes': verified_hashes,
              'blank_evidence_palette_verified': palette_verified,
              'production_database_modified': False, 'external_alerts': 'disabled',
              'limitations': 'Uses earlier smoke-test results and a synthetic test clock. This does not test current webcam detection, live sampling performance, or model accuracy.'}
    output = ROOT/'storage/live_pipeline_check.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
    print('Results:', output.relative_to(ROOT))


if __name__ == '__main__':
    main()

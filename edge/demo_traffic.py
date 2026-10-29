"""Generated-coordinate integration check; no cameras, inference or accuracy claim."""
from datetime import datetime, timezone
import json
from pathlib import Path

from PIL import Image

from shared.alert_policy import LiveAlertGate
from shared.incidents import sha256_file
from shared.review import acknowledge, list_incidents
from shared.scene_events import SceneEventRecorder
from shared.scene_rules import scene_context
from shared.simulated_response import (advance_simulation, create_simulated_request,
                                       list_simulated_requests, recommended_services)
from shared.traffic_rules import TrafficRules

ROOT = Path(__file__).resolve().parents[1]


def object_at(x=.5, y=.7, key='1:1', label='car'):
    return {'track_id': key, 'class_name': label, 'box': [x-.025, y-.08, x+.025, y],
            'score': .9, 'kind': 'Generated tracked object'}


def crowd_at(timestamp, conflict=False):
    return [object_at(.4 + ((1 if i % 2 else -1) if conflict else 1) * .006 * timestamp,
                      .3 + i * .03, f'p{i}', 'person') for i in range(8)]


def cases():
    times = [i*.3 for i in range(22)]
    common = {'fixed_camera': True, 'lane': [0, 0, 1, 1], 'crowd_zone': [0, 0, 1, 1]}
    return [
        ('stationary-in-lane', {**common, 'stalled_enabled': True, 'stalled_seconds': 5.},
         [(t, [object_at()]) for t in times], ['stalled']),
        ('moving-in-lane', {**common, 'stalled_enabled': True, 'stalled_seconds': 5.},
         [(t, [object_at(.15+i*.025)]) for i, t in enumerate(times)], []),
        ('opposite-direction', {**common, 'wrong_way_enabled': True, 'direction': 'Right'},
         [(t, [object_at(.8-i*.025)]) for i, t in enumerate(times)], ['wrong_way']),
        ('expected-direction', {**common, 'wrong_way_enabled': True, 'direction': 'Right'},
         [(t, [object_at(.15+i*.025)]) for i, t in enumerate(times)], []),
        ('conflicting-crowd', {**common, 'crowd_enabled': True},
         [(t, crowd_at(t, True)) for t in times], ['crowd']),
        ('orderly-crowd', {**common, 'crowd_enabled': True},
         [(t, crowd_at(t)) for t in times], []),
        ('interrupted-stationary-track', {**common, 'stalled_enabled': True, 'stalled_seconds': 5.},
         [(t, [object_at()]) for t in [i*.3 for i in range(16)] + [5.4+i*.3 for i in range(16)]], []),
        ('overlap-without-collision', {**common, 'stalled_enabled': True, 'wrong_way_enabled': True,
                                     'stalled_seconds': 5., 'direction': 'Right'},
         [(t, [object_at(.2+i*.02, key='car-a'), object_at(.21+i*.02, key='car-b')])
          for i, t in enumerate(times)], []),
    ]


def run_check(root):
    """All persistence is confined to the caller's separate check directory."""
    root = Path(root)
    database = root / 'storage/incidents.sqlite3'
    if database.resolve() == (ROOT / 'storage/incidents.sqlite3').resolve():
        raise ValueError('Use a separate check directory; the production database is not a test destination.')
    summaries, saved = [], []
    observed = datetime.now(timezone.utc).isoformat()
    for name, config, samples, expected in cases():
        rules, gate = TrafficRules(config), LiveAlertGate()
        recorder = SceneEventRecorder(root, database, 'Generated: '+name,
            {'objects': 'Generated coordinates; no detector loaded'}, {'label': 'Generated fixture location'},
            {'traffic': rules.config}, mode='generated numeric replay')
        candidates, peak_indices, overlapping_samples = [], {}, 0
        for timestamp, objects in samples:
            found, report = rules.update(timestamp, objects, (1920, 1080))
            candidates.extend(found)
            gate.update(timestamp, name, 0., 0., found)
            context = scene_context(objects)
            if context['collision_established']:
                raise RuntimeError('Overlap was incorrectly interpreted as collision.')
            overlapping_samples += bool(context['overlap_pairs'])
            for kind in ('stalled', 'wrong_way', 'crowd'):
                index = report[kind]['index']
                if index is not None:
                    peak_indices[kind] = max(peak_indices.get(kind, 0.), index)
            for candidate in found:
                event = recorder.save(candidate, observed, (1920, 1080))
                recorder.save(candidate, observed, (1920, 1080))  # Same observation must not duplicate.
                saved.append(event)
                try:
                    create_simulated_request(database, event['event_id'], 'Generated test reviewer', request_type='police')
                except ValueError:
                    pass
                else:
                    raise RuntimeError('Unreviewed candidate unlocked a response simulation.')
                acknowledge(database, event['event_id'], 'Generated test reviewer')
                medical = candidate['kind'] == 'crowd'
                for service in recommended_services(event['incident_type'], medical):
                    request_id, _ = create_simulated_request(database, event['event_id'], 'Generated test reviewer',
                        request_type=service, medical_needed=medical)
                    advance_simulation(database, request_id, 'accepted', 'Generated simulator')
                    advance_simulation(database, request_id, 'completed', 'Generated simulator')
        actual = [candidate['kind'] for candidate in candidates]
        if actual != expected or len(gate.alerts) != len(expected) or recorder.saved_count != len(expected):
            raise RuntimeError(f'{name}: expected {expected}, got {actual}; check confirmation, alarm messages or deduplication.')
        if name == 'overlap-without-collision' and not overlapping_samples:
            raise RuntimeError('Overlap fixture did not actually contain overlapping boxes.')
        summaries.append({'scenario': name, 'generated_observations': len(samples), 'expected_candidates': expected,
                          'actual_candidates': actual, 'backend_alarm_messages': len(gate.alerts),
                          'peak_prototype_indices': peak_indices, 'overlapping_observations': overlapping_samples,
                          'passed': True})

    # Interleave two independent cameras with the same local track ID.
    camera_a = TrafficRules({'fixed_camera': True, 'stalled_enabled': True, 'stalled_seconds': 5.})
    camera_b = TrafficRules({'fixed_camera': True, 'stalled_enabled': True, 'stalled_seconds': 5.})
    counts = [0, 0]
    for i in range(22):
        counts[0] += len(camera_a.update(i*.3, [object_at()], (1920, 1080))[0])
        counts[1] += len(camera_b.update(i*.3, [object_at(.15+i*.025)], (1920, 1080))[0])
    if counts != [1, 0]:
        raise RuntimeError('Independent camera states failed with a shared local track ID.')
    for event in saved:
        path = root / event['evidence']['path']
        if sha256_file(path) != event['evidence']['sha256']:
            raise RuntimeError('Evidence fingerprint mismatch.')
        with Image.open(path) as image:
            if not set(image.convert('RGB').get_flattened_data()) <= {(12, 16, 28), (84, 220, 182)}:
                raise RuntimeError('Evidence contains colors beyond the blank-canvas palette.')
    requests = list_simulated_requests(database)
    if len(list_incidents(database)) != 3 or len(requests) != 4 or any(
            r['external_contacted'] or r['state'] != 'completed' for r in requests):
        raise RuntimeError('Unexpected candidate count or incomplete/local response simulation.')
    return {'test': 'Generated numeric traffic-rule integration; no camera capture, model inference or accuracy evaluation',
            'scenarios': summaries, 'camera_state_isolation': {'same_local_track_id': True, 'camera_candidates': counts},
            'candidate_records': len(saved), 'verified_evidence_hashes': len(saved),
            'blank_evidence_palette_verified': True, 'completed_local_response_simulations': len(requests),
            'browser_sound_played': False, 'production_database_modified_by_this_check': False,
            'external_contacted': False, 'isolated_database': str(database),
            'evidence_examples': [{'incident_type': e['incident_type'], 'path': str(root / e['evidence']['path']),
                                   'sha256': e['evidence']['sha256']} for e in saved],
            'limitations': 'Artificial tracks with known IDs test implementation only. They do not evaluate detection/tracking errors, real multi-camera performance, collision recognition or crowd-crush probability.'}


def main():
    folder = ROOT / 'storage/traffic_checks' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True, exist_ok=False)
    report = run_check(folder)
    (folder / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    output = ROOT / 'storage/traffic_pipeline_check.json'
    output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    for row in report['scenarios']:
        print(f"PASS | {row['scenario']} | candidates: {', '.join(row['actual_candidates']) or 'none'}")
    print('3 candidate records; 3 evidence hashes verified; 4 local response simulations completed.')
    print('Generated coordinates only. No camera opened, browser sound played or emergency service contacted.')
    print('Report:', output)


if __name__ == '__main__':
    main()

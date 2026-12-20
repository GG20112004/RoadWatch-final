"""Import two saved detector results into one local incident list."""
import json
from pathlib import Path

from shared.incidents import make_events, persist_events, sha256_file


def evidence_reference(path, kind):
    return {'path': str(path), 'kind': kind, 'file_status': 'Finalized' if path.is_file() else 'Missing',
            'sha256': sha256_file(path) if path.is_file() else None,
            'hash_status': 'Local hash only; no ledger verification',
            'coverage': 'Whole smoke-test output, not a trimmed event clip'}


def main():
    events = []
    input_counts = {}
    for detector, file in [('accident', Path('storage/evidence/accident_smoke.json')),
                           ('fight', Path('storage/evidence/fight_smoke.json'))]:
        data = json.loads(file.read_text(encoding='utf-8'))
        summary = data['summary']
        source = Path(summary['source'])
        if not source.is_file():
            raise FileNotFoundError(f'Original offline sample unavailable for source identity: {source}')
        if detector == 'accident':
            samples = [{'time_seconds': row['time_seconds'], 'score': row['max_score']} for row in data['frames']]
            threshold = summary['threshold']
            interval = 1 / summary['sampling_fps']
            version = 'accident-sha256:' + summary['model_sha256']
            evidence = evidence_reference(file.with_suffix('.gif'), 'Boxes on blank canvas')
            incident_type = 'Suspected accident'
        else:
            samples = [{'time_seconds': row['time_seconds'], 'score': row['fight_score']} for row in data['windows']]
            threshold = summary.get('threshold', 0.8)
            interval = summary['sample_interval_frames'] / summary['source_fps']
            provenance = json.loads(Path('docs/fight-weight-provenance.json').read_text(encoding='utf-8'))
            version = summary.get('model_version', 'fight-' + provenance['tag'] + ':' + ':'.join(asset['sha256'] for asset in provenance['files']))
            evidence = evidence_reference(file, 'Numeric predictions only; no evidence clip yet')
            incident_type = 'Candidate physical altercation'
        groups = make_events(samples, incident_type=incident_type, source=str(source),
                             source_sha256=sha256_file(source), camera_id=f'REPLAY-{detector.upper()}',
                             model_version=version, threshold=threshold, expected_interval=interval,
                             evidence=evidence, strict=(detector == 'fight'))
        input_counts[detector] = {'above_threshold_samples': sum(row['score'] is not None and (row['score'] > threshold if detector == 'fight' else row['score'] >= threshold) for row in samples),
                                  'candidate_events': len(groups),
                                  'unknown_samples': sum(row['score'] is None for row in samples)}
        events.extend(groups)
    database = Path('storage/incidents.sqlite3')
    inserted, total = persist_events(database, events)
    report = {'mode': 'Saved-result integration replay; detectors were not rerun',
              'inputs': input_counts, 'events_in_this_replay': len(events),
              'new_database_rows': inserted, 'total_database_rows': total,
              'external_alerts': 'disabled', 'incidents': events}
    output = Path('storage/incidents.json')
    output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    for detector, count in input_counts.items():
        print(f"{detector}: {count['above_threshold_samples']} candidate samples -> {count['candidate_events']} candidate events")
    for event in events:
        print(f"{event['incident_type']} | {event['start_seconds']:.2f}-{event['end_seconds']:.2f}s | score {event['maximum_model_score']:.3f} | {event['status']}")
    print(f'New database rows: {inserted}; total: {total}')
    print(f'Incident list: {output}')
    print('Replay import only. No emergency requests sent. Check Evidence ledger for separately recorded blockchain receipts.')


if __name__ == '__main__':
    main()

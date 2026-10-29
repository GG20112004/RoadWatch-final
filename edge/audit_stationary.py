"""Offline audit of the publisher's broken-down vehicle and RoadWatch candidates."""
import json

from edge.prepare_detrac import write_json
from edge.prepare_traffic_positives import DIRECTORY, REVISION
from shared.evaluation import ROOT
from shared.incidents import sha256_file
from shared.source_vehicle_audit import audit_target
from shared.traffic_evaluation import REPORT, load_manifest, report_is_current, source_timestamps

IDENTIFIER = 'ota-stationary-01'
OUTPUT = ROOT/'storage/traffic_diagnostics/ota-stationary-01-object-audit.json'


def audit():
    manifest = load_manifest()
    report = json.loads(REPORT.read_text(encoding='utf-8'))
    if not report_is_current(report, manifest):
        raise ValueError('Refresh the source-verified video replay first.')
    clip = next(c for c in manifest['clips'] if c['id'] == IDENTIFIER)
    row = next(r for r in report['clips'] if r['id'] == IDENTIFIER)
    receipt_path = DIRECTORY/(IDENTIFIER+'-receipt.json')
    receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
    metadata_path = DIRECTORY/(IDENTIFIER+'-source-detections.json')
    metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
    provenance = receipt['clip']
    if (row['status'] != 'complete' or receipt['revision'] != REVISION or metadata['revision'] != REVISION or
            metadata['path'] != provenance['scene']+'/testdata/object_detections.json' or
            clip['source_sha256'] != provenance['sha256'] or
            clip['source_clock_sha256'] != provenance['timestamps_sha256']):
        raise ValueError('Stationary input, original clock or publisher revision is inconsistent.')
    source_timestamps(clip, ROOT, row['decoded_frames'])
    clock = json.loads((ROOT/clip['source_clock_path']).read_text(encoding='utf-8'))
    found = audit_target(row['samples'], [e for e in row['events'] if e['kind'] == 'stalled'],
                         metadata['frames'], clock['source_timestamps_ms'][0], provenance['object_id'],
                         provenance['annotation'])
    result = {'test': 'Publisher-target association for a development broken-down-vehicle excerpt',
              'id': IDENTIFIER, 'source_report_sha256': sha256_file(REPORT),
              'source_metadata_path': metadata_path.relative_to(ROOT).as_posix(),
              'source_metadata_sha256': sha256_file(metadata_path),
              'source_clip_sha256': clip['source_sha256'], 'source_clock_sha256': clip['source_clock_sha256'],
              'publisher_annotation': provenance['annotation'], 'lane': clip['config']['lane'],
              'stationary_wait_seconds': clip['config']['stalled_seconds'], **found,
              'code_sha256': {p:sha256_file(ROOT/p) for p in ('edge/audit_stationary.py','shared/source_vehicle_audit.py')},
              'live_models_modified': False, 'camera_settings_modified': False,
              'production_database_modified': False, 'external_alerts': 'disabled',
              'limitations': ['Publisher category 25 labels a broken-down vehicle, which may be moved by people.',
                             'A ten-second stationary timer is narrower than mechanical breakdown.',
                             'Missing detections and track switches can prevent continuous stationary confirmation.',
                             'This visually reviewed source excerpt is development footage, not a held-out test.']}
    write_json(OUTPUT, result)
    print(json.dumps(result['summary'], indent=2))
    return result


if __name__ == '__main__':
    audit()

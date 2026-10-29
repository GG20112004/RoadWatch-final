"""Cached pose-rule confirmations through isolated evidence, review and alarm code."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageSequence

from edge.compare_pose_falls import paired_replay, validate_pose_cache
from edge.prepare_detrac import write_json
from shared.alert_policy import LiveAlertGate
from shared.evaluation import ROOT
from shared.experimental_fall_rules import TorsoFallRules
from shared.incidents import persist_events, sha256_file
from shared.live_incidents import PALETTE
from shared.review import acknowledge, list_incidents
from shared.scene_events import SceneEventRecorder

INPUT = ROOT/'storage/teammate_evaluation/additional-falls.json'
DIRECTORY = ROOT/'storage/integration/fall-workflow'
OUTPUT = DIRECTORY/'latest.json'
CODE = ('edge/check_fall_workflow.py', 'edge/compare_pose_falls.py',
        'shared/scene_rules.py', 'shared/experimental_fall_rules.py',
        'shared/scene_events.py', 'shared/live_incidents.py', 'shared/incidents.py',
        'shared/review.py', 'shared/alert_policy.py',
        'dashboard/alarm_component/index.html', 'scripts/check_fall_workflow_alarm.cjs')


def local_asset(relative, directory=ROOT):
    path = (ROOT/relative).resolve()
    if not path.is_relative_to(Path(directory).resolve()):
        raise ValueError('Workflow asset escapes its allowed directory.')
    return path


def verify_fingerprints(dependencies):
    for name, digest in dependencies.items():
        if sha256_file(local_asset(name)) != digest:
            raise ValueError('Workflow dependency changed: '+name)


def validate_rows(result, manifest, numeric):
    """Refuse missing/duplicate clocks or a candidate claim not reproduced by poses."""
    if (not result['baseline_reproduced'] or any(result[name] for name in (
            'live_settings_modified', 'checkpoint_modified', 'training_performed',
            'camera_started', 'production_database_modified')) or result['external_alerts'] != 'disabled'):
        raise ValueError('Input must be an unchanged offline fall-rule check.')
    expected = {(c['id'], p) for c in manifest['clips'] for p in result['parameters']['sampling']}
    if not expected:
        raise ValueError('Empty fall workflow inputs.')
    for rows in (result['clips'], numeric['clips']):
        keys = [(r['id'], r['policy']) for r in rows]
        if len(keys) != len(set(keys)) or set(keys) != expected:
            raise ValueError('Missing or duplicate source/rate rows.')
    for raw in numeric['clips']:
        clip = next(c for c in manifest['clips'] if c['id'] == raw['id'])
        if raw['source_sha256'] != clip['source_sha256']:
            raise ValueError('Numeric poses belong to a different source.')
        validate_pose_cache(raw, clip)
        h, w = clip['size_hw']
        reproduced = paired_replay(raw, (w, h))
        saved = next(r for r in result['clips'] if (r['id'], r['policy']) == (raw['id'], raw['policy']))
        if (saved['source_sha256'] != raw['source_sha256'] or saved['fall_reference'] != raw['fall_reference']
                or saved['events'] != reproduced['events']):
            raise ValueError('Saved fall-rule decisions do not reproduce from numeric poses.')


def replay_candidate_packets(raw, source_size):
    rules, gate = TorsoFallRules(), LiveAlertGate()
    candidates, packets = [], []
    for sample in raw['samples']:
        people = [{'track_id':p['track_id'], 'box':p['box'], 'class_name':'person',
                   'keypoints':p.get('keypoints')} for p in sample['people']]
        timestamp = sample['time_seconds']
        confirmed = rules.update(timestamp, people, source_size)
        candidates.extend(confirmed)
        packets.append({'source_seconds':timestamp,
                        'alerts':gate.update(timestamp, 'OFFLINE-FALL-WORKFLOW', None, None, confirmed)})
    return candidates, packets


def verify_confirmation_evidence(run_root, event):
    evidence = (Path(run_root)/event['evidence']['path']).resolve()
    if not evidence.is_relative_to(Path(run_root).resolve()):
        raise ValueError('Confirmation evidence escapes its isolated run.')
    original = sha256_file(evidence)
    if original != event['evidence']['sha256']:
        raise ValueError('Confirmation evidence fingerprint differs.')
    visible, count = False, 0
    with Image.open(evidence) as animation:
        for frame in ImageSequence.Iterator(animation):
            colors = set(frame.convert('RGB').get_flattened_data())
            if not colors <= set(PALETTE.values()):
                raise ValueError('Evidence contains pixels outside the derived palette.')
            visible |= bool(colors-{PALETTE['background']})
            count += 1
    if not visible or count != 1:
        raise ValueError('Expected one visible coordinate-only confirmation observation.')
    altered = evidence.with_name(evidence.stem+'.tampered-copy.gif')
    altered.write_bytes(evidence.read_bytes()+b'changed-copy-for-offline-integrity-check')
    changed = sha256_file(altered)
    if changed == original or sha256_file(evidence) != original:
        raise ValueError('Changed-copy integrity check failed.')
    return {'event_id':event['event_id'], 'hash_verified':True, 'palette_verified':True,
            'derived_region_pixels_present':True, 'gif_frames':count,
            'tampered_copy_sha256':changed, 'tampered_copy_rejected':True}


def run_check():
    result = json.loads(INPUT.read_text(encoding='utf-8'))
    manifest_path = local_asset(result['manifest_path'])
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    cache_path = local_asset(result['numeric_cache_path'])
    numeric = json.loads(cache_path.read_text(encoding='utf-8'))
    dependencies = {INPUT.relative_to(ROOT).as_posix():sha256_file(INPUT),
        result['manifest_path']:result['manifest_sha256'],
        result['frozen_plan_path']:result['frozen_plan_sha256'],
        result['numeric_cache_path']:result['numeric_cache_sha256']}
    for collection in (result['model_file_hashes'], result['code_sha256'], manifest['file_sha256'],
                       {name:sha256_file(ROOT/name) for name in CODE}):
        for name, digest in collection.items():
            if name in dependencies and dependencies[name] != digest:
                raise ValueError('Conflicting workflow dependency fingerprints.')
            dependencies[name] = digest
    verify_fingerprints(dependencies)
    validate_rows(result, manifest, numeric)
    version = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run_root = DIRECTORY/version
    database = run_root/'storage/incidents.sqlite3'
    if not database.resolve().is_relative_to(DIRECTORY.resolve()):
        raise ValueError('Fall check requires its own isolated test database.')
    run_root.mkdir(parents=True)
    persist_events(database, [])
    rows, artifacts = [], [database]
    for raw in numeric['clips']:
        clip = next(c for c in manifest['clips'] if c['id'] == raw['id'])
        h, w = clip['size_hw']
        candidates, packets = replay_candidate_packets(raw, (w, h))
        reference = next(r for r in result['clips'] if (r['id'], r['policy']) == (raw['id'], raw['policy']))
        projection = [{key:c[key] for key in ('kind','track_id','start','end','reason')} for c in candidates]
        if projection != reference['events']['torso_experiment']:
            raise ValueError('Workflow replay differs from saved frozen rule decisions.')
        config = {'offline_experiment':'offline-torso-fall-v1', 'source_path':clip['path'],
                  'source_sha256':clip['source_sha256'], 'source_group':clip['source_group'],
                  'sampling_policy':raw['policy'], 'reference':clip['labels']['fall']}
        recorder = SceneEventRecorder(run_root, database, 'OFFLINE-FALL-WORKFLOW',
            {'objects':'Pinned cached YOLO object/track adapter',
             'pose':result['model_file_hashes']['artifacts/models/road_pose_yolov8n.pt']},
            config=config, mode='offline video replay')
        event_ids = []
        for candidate in candidates:
            observed = datetime.now(timezone.utc).isoformat()
            event = recorder.save(candidate, observed, (w, h))
            recorder.save(candidate, observed, (w, h))
            if recorder.saved_count != len(event_ids)+1:
                raise ValueError('Duplicate confirmation inserted another incident.')
            event_ids.append(event['event_id'])
        slug = raw['id']+'-'+raw['policy']
        alarm_input, alarm_output = run_root/(slug+'-alarm-input.json'), run_root/(slug+'-alarm-check.json')
        first = min((c['end'] for c in candidates), default=None)
        write_json(alarm_input, {'packets':packets, 'expected_first_confirmation':first})
        check = subprocess.run(['node',str(ROOT/'scripts/check_fall_workflow_alarm.cjs'),
            str(alarm_input),str(alarm_output)],cwd=ROOT,capture_output=True,text=True,timeout=30)
        if check.returncode:
            raise RuntimeError('Fall alarm-code check failed: '+check.stderr[-1000:])
        alarm = json.loads(alarm_output.read_text(encoding='utf-8'))
        if alarm['input_sha256'] != sha256_file(alarm_input):
            raise ValueError('Alarm report belongs to different replay packets.')
        artifacts.extend((alarm_input, alarm_output))
        rows.append({'id':raw['id'], 'policy':raw['policy'], 'fall_reference':raw['fall_reference'],
            'sampled_frames':raw['sampled_frames'], 'source_sha256':clip['source_sha256'],
            'candidate_times':[c['end'] for c in candidates], 'event_ids':event_ids,
            'reference_coverage':reference['reference_coverage'], 'alarm_logic':alarm})
    events = list_incidents(database)
    evidence_checks = []
    for event in events:
        if (event['mode'] != 'offline video replay' or event['emergency_request_status'] != 'Not submitted'
                or event['scene_config']['offline_experiment'] != 'offline-torso-fall-v1'):
            raise ValueError('Incorrect fall experiment provenance/request state.')
        evidence_checks.append(verify_confirmation_evidence(run_root, event))
        if not acknowledge(database, event['event_id'], 'Automated offline fall workflow check'):
            raise ValueError('Test fall event could not be acknowledged.')
        if acknowledge(database, event['event_id'], 'Duplicate automated reviewer'):
            raise ValueError('Test acknowledgement unexpectedly duplicated.')
        path = (run_root/event['evidence']['path']).resolve()
        artifacts.extend((path,path.with_name(path.stem+'.tampered-copy.gif')))
    reviewed = list_incidents(database)
    if not all(e['acknowledgement']['reviewer'] == 'Automated offline fall workflow check' for e in reviewed):
        raise ValueError('Automated fall acknowledgement did not persist.')
    verify_fingerprints(dependencies)
    report = {'test':'Cached frozen pose-rule replay through isolated evidence/review/alarm; not fresh inference or accuracy',
        'checked_at_utc':datetime.now(timezone.utc).isoformat(), 'run_root':run_root.relative_to(ROOT).as_posix(),
        'database':database.relative_to(ROOT).as_posix(), 'dependency_sha256':dependencies,
        'artifact_sha256':{p.relative_to(ROOT).as_posix():sha256_file(p) for p in artifacts},
        'rows':rows, 'events':reviewed, 'evidence_checks':evidence_checks,
        'saved_test_candidates':len(events), 'acknowledged_test_events':len(reviewed),
        'numeric_samples_replayed':sum(r['sampled_frames'] for r in rows), 'rule_decisions_reproduced':True,
        'model_inference_performed':False, 'decoded_frames':0, 'training_performed':False,
        'checkpoint_modified':False, 'live_settings_modified':False, 'camera_started':False,
        'production_database_modified':False, 'source_frames_saved':False, 'speakers_played':False,
        'external_alerts':'disabled', 'blockchain_recorded':False,
        'limitations':['The same consumed indoor research poses are replayed; no new detection/accuracy evaluation.',
            'The torso rule stays offline; fall-03 remains missed and both bed controls stay quiet at both rates.',
            'One-frame boxes at confirmation omit posture, scene context and pre/post movement; they are not a skeleton animation.',
            'Binary rule score 1.0 means gates satisfied, not 100% accuracy or probability.',
            'Automated acknowledgement is a persistence test, not human confirmation or response time.',
            'Actual browser alarm code uses mocked audio; physical speakers, autoplay and live timing are not tested.']}
    write_json(run_root/'report.json', report)
    write_json(OUTPUT, report)
    print(json.dumps({key:report[key] for key in ('saved_test_candidates','acknowledged_test_events',
        'numeric_samples_replayed','model_inference_performed','speakers_played','external_alerts')},indent=2),flush=True)
    print('Saved fall workflow: '+str(OUTPUT),flush=True)
    return report


if __name__ == '__main__':
    run_check()

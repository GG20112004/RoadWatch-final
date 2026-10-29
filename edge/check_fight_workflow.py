"""Fresh bounded video inference through isolated evidence/review/alarm software."""
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import subprocess
from time import perf_counter

import cv2
from PIL import Image, ImageSequence
import torch

from edge.evaluate_teammate_videos import model_hashes
from edge.live_monitor import LiveModels, TemporalWindow
from edge.prepare_detrac import write_json
from shared.alert_policy import LiveAlertGate
from shared.evaluation import ROOT, load_manifest, manifest_hash
from shared.incidents import sha256_file
from shared.live_incidents import LiveIncidentRecorder, PALETTE
from shared.review import acknowledge, list_incidents
from shared.scene_events import SceneEventRecorder

OUTPUT = ROOT/'storage/integration/fight-workflow/latest.json'
CODE = ('edge/check_fight_workflow.py', 'edge/live_monitor.py', 'edge/demo_fight.py',
        'third_party/fight-detection/ViolenceDetector/utilities.py',
        'edge/teammate_human_monitor.py', 'edge/teammate_pose_model.py', 'edge/scene_tracker.py',
        'scripts/teammate_movenet_worker.py', 'shared/live_incidents.py', 'shared/scene_events.py',
        'shared/incidents.py', 'shared/review.py', 'shared/alert_policy.py',
        'dashboard/alarm_panel.py', 'dashboard/alarm_component/index.html',
        'scripts/check_fight_workflow_alarm.cjs')


def safe_evidence_path(root, relative):
    target = (Path(root)/relative).resolve()
    if not target.is_relative_to(Path(root).resolve()):
        raise ValueError('Offline evidence path escapes its isolated run.')
    return target


def verify_event(root, event):
    path = safe_evidence_path(root, event['evidence']['path'])
    if sha256_file(path) != event['evidence']['sha256']:
        raise ValueError('Fight evidence fingerprint does not match.')
    visible, frames = False, 0
    with Image.open(path) as animation:
        for frame in ImageSequence.Iterator(animation):
            colors = set(frame.convert('RGB').get_flattened_data())
            if not colors <= set(PALETTE.values()):
                raise ValueError('Evidence contains colors outside the blank rendering palette.')
            visible |= bool(colors-{PALETTE['background']})
            frames += 1
    if not visible:
        raise ValueError('Evidence has no derived region pixels; no visual coverage claimed.')
    copy = path.with_name(path.stem+'.tampered-copy.gif')
    copy.write_bytes(path.read_bytes()+b'altered-copy-for-integrity-check')
    changed = sha256_file(copy)
    if changed == event['evidence']['sha256']:
        raise ValueError('Changed evidence copy incorrectly matches original bytes.')
    return {'event_id': event['event_id'], 'sha256': event['evidence']['sha256'], 'hash_verified': True,
            'palette_verified': True, 'derived_region_pixels_present': visible, 'gif_frames': frames,
            'tampered_copy_sha256': changed, 'tampered_copy_rejected': True}


def run_check():
    torch.set_num_threads(2)
    manifest = load_manifest()
    initial_manifest = manifest_hash(manifest)
    clip = next(c for c in manifest['clips'] if c['id'] == 'fight-demo-review')
    source = ROOT/clip['path']
    if sha256_file(source) != clip['source_sha256']:
        raise ValueError('Fight source bytes changed.')
    initial_models = model_hashes()
    initial_code = {p: sha256_file(ROOT/p) for p in CODE}
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run_root = ROOT/f'storage/integration/fight-workflow/{stamp}'
    database = run_root/'storage/incidents.sqlite3'
    if not database.resolve().is_relative_to((ROOT/'storage/integration/fight-workflow').resolve()):
        raise ValueError('Workflow database must remain inside its separate test directory.')
    run_root.mkdir(parents=True)
    models = LiveModels()
    window = TemporalWindow()
    window.teammate_enabled = True
    gate = LiveAlertGate()
    recorder = LiveIncidentRecorder(run_root, database, 'OFFLINE-FIGHT-WORKFLOW', models.versions,
                                    session_id=stamp, mode='offline video replay',
                                    source=clip['path'], source_sha256=clip['source_sha256'])
    capture = cv2.VideoCapture(str(source))
    rows, packets = [], []
    started, decoded = perf_counter(), 0
    try:
        models.prepare_teammate()
        scene = SceneEventRecorder(run_root, database, 'OFFLINE-FIGHT-WORKFLOW', models.versions,
                                   mode='offline video replay')
        fps = capture.get(cv2.CAP_PROP_FPS)
        count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if not capture.isOpened() or not math.isfinite(fps) or not 1 <= fps <= 240:
            raise ValueError('Valid source video/cadence required.')
        first, last = round(24*fps), round(42*fps)
        stride = max(1, round(fps/3.2))
        if not 0 <= first < last <= count or first % stride:
            raise ValueError('Planned 24–42s interval must fit and align to original sampling.')
        if not capture.set(cv2.CAP_PROP_POS_FRAMES, first) or abs(capture.get(cv2.CAP_PROP_POS_FRAMES)-first) > .5:
            raise ValueError('Cannot seek to the exact workflow interval.')
        for number in range(first, last):
            ok, image = capture.read()
            if not ok or abs(capture.get(cv2.CAP_PROP_POS_FRAMES)-(number+1)) > .5:
                raise ValueError('Workflow interval was not completely decoded.')
            decoded += 1
            if number % stride:
                continue
            timestamp = number/fps
            observed = datetime.now(timezone.utc).isoformat()
            _, fight, boxes = models.infer(image, window, timestamp)
            if window.human_failed:
                raise RuntimeError('Optional teammate worker failed; no successful integration claim.')
            source_size = (image.shape[1], image.shape[0])
            regions = [box for box in boxes if box['kind'] == 'Fight-model region' or box.get('track_id')]
            # Fight workflow only: the accident score is not routed into this check.
            recorder.record(time_seconds=timestamp, observed_at_utc=observed, accident_score=None,
                            fight_score=fight, boxes=regions, source_size=source_size)
            for candidate in window.human_candidates:
                scene.save(candidate, observed, source_size)
            alerts = gate.update(timestamp, 'OFFLINE-FIGHT-WORKFLOW', None, fight, window.human_candidates)
            packets.append({'source_seconds': timestamp, 'alerts': alerts})
            rows.append({'source_frame': number, 'source_seconds': timestamp, 'fight_score': fight,
                         'derived_regions': regions, 'source_size': source_size,
                         'teammate_people': window.human_report['people'],
                         'teammate_candidate_count': len(window.human_candidates)})
            del image
        if decoded != last-first:
            raise ValueError('Incomplete workflow interval.')
        recorder.flush('offline source interval ended')
    finally:
        capture.release()
        if models.teammate:
            models.teammate.close()
    if (sha256_file(source) != clip['source_sha256'] or manifest_hash(load_manifest()) != initial_manifest or
            model_hashes() != initial_models or any(sha256_file(ROOT/p) != digest for p, digest in initial_code.items())):
        raise ValueError('Workflow source, reviews, models or code changed.')
    events = list_incidents(database)
    fight_events = [e for e in events if e['incident_type'] == 'Suspected fight']
    confirmations = {a['id']: a for packet in packets for a in packet['alerts']}
    fight_alerts = [a for a in confirmations.values() if a['category'] == 'Suspected fight']
    if not fight_events or not fight_alerts:
        raise ValueError('Fresh bounded inference produced no confirmed fight workflow event.')
    checks = []
    for event in events:
        if event['mode'] != 'offline video replay' or event['emergency_request_status'] != 'Not submitted':
            raise ValueError('Incorrect offline workflow provenance or request state.')
        checks.append(verify_event(run_root, event))
        if not acknowledge(database, event['event_id'], 'Automated offline workflow check'):
            raise ValueError('Test event could not be acknowledged.')
        if acknowledge(database, event['event_id'], 'Duplicate test reviewer'):
            raise ValueError('Acknowledgement unexpectedly duplicated.')
    reviewed = list_incidents(database)
    if not all(e['acknowledgement']['reviewer'] == 'Automated offline workflow check' for e in reviewed):
        raise ValueError('Offline acknowledgement did not persist.')
    alarm_input = run_root/'alarm-input.json'
    alarm_output = run_root/'alarm-check.json'
    write_json(alarm_input, {'packets': packets, 'expected_first_confirmation': min(a['clock'] for a in confirmations.values())})
    node = subprocess.run(['node', str(ROOT/'scripts/check_fight_workflow_alarm.cjs'), str(alarm_input), str(alarm_output)],
                          cwd=ROOT, capture_output=True, text=True, timeout=30)
    if node.returncode:
        raise RuntimeError('Browser alarm-code workflow check failed: '+node.stderr[-1000:])
    alarm = json.loads(alarm_output.read_text(encoding='utf-8'))
    if alarm['input_sha256'] != sha256_file(alarm_input):
        raise ValueError('Alarm results belong to different confirmation packets.')
    artifacts = [database, alarm_input, alarm_output]
    for event in events:
        evidence = safe_evidence_path(run_root, event['evidence']['path'])
        artifacts.extend((evidence, evidence.with_name(evidence.stem+'.tampered-copy.gif')))
    result = {'test': 'Fresh bounded saved-video fight workflow in an isolated database; not live/accuracy evaluation',
              'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'run_root': run_root.relative_to(ROOT).as_posix(),
              'database': database.relative_to(ROOT).as_posix(), 'source_path': clip['path'],
              'source_sha256': clip['source_sha256'], 'source_group': clip['source_group'],
              'manifest_sha256': initial_manifest, 'model_file_hashes': initial_models, 'code_sha256': initial_code,
              'artifact_sha256': {path.relative_to(ROOT).as_posix():sha256_file(path) for path in artifacts},
              'source_interval_seconds': [24.,42.], 'decoded_frames': decoded, 'sampled_frames': len(rows),
              'sampling_fps': fps/stride, 'first_fight_confirmation_seconds': min(a['clock'] for a in fight_alerts),
              'fight_confirmation_packets': len(fight_alerts), 'saved_candidate_events': len(events),
              'acknowledged_test_events': len(reviewed), 'evidence_checks': checks, 'alarm_logic': alarm,
              'events': reviewed, 'samples': rows, 'workflow_seconds_including_teammate_startup': perf_counter()-started,
              'teammate_branch_enabled': True, 'teammate_scored_windows': sum(p.get('scores') is not None for r in rows for p in r['teammate_people']),
              'final_model_weights_modified': False, 'production_database_modified': False,
              'camera_started': False, 'source_frames_saved': False, 'speakers_played': False,
              'external_alerts': 'disabled', 'blockchain_recorded': False,
              'limitations': ['Interval chosen from earlier development scores, not an unseen detection/accuracy test.',
                              'Nominal source video time drives replay gates; this is not a live-clock or latency test.',
                              'Boxes show detected regions/objects, not verified fighting actors or incident truth.',
                              'Evidence includes above-threshold observations only; no pre/post source recording.',
                              'UTC processing times and automated test acknowledgement do not establish occurrence time or human confirmation.',
                              'Actual browser alarm source executes with a mock audio device; physical speakers/browser autoplay are not tested.',
                              'Changed-copy fingerprint is an integrity check, not a blockchain transaction.']}
    write_json(run_root/'report.json', result)
    write_json(OUTPUT, result)
    print(json.dumps({k: result[k] for k in ('first_fight_confirmation_seconds','saved_candidate_events',
                     'acknowledged_test_events','teammate_scored_windows','speakers_played','external_alerts')}, indent=2), flush=True)
    print('Saved fight workflow: '+str(OUTPUT), flush=True)
    return result


if __name__ == '__main__':
    run_check()

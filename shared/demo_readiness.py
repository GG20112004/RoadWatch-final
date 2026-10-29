"""Read-only demo availability and scope; never a detection accuracy estimate."""
import math
from pathlib import Path
import time

MODEL_GROUPS = (
    ('Accident detector', True, ('artifacts/models/accident.pt',)),
    ('Fight detector', True, ('artifacts/models/fight/violence_yolo.onnx',
                            'artifacts/models/fight/temporal_classifier.onnx',
                            'artifacts/models/fight/temporal_classifier.onnx.data')),
    ('People and vehicles', True, ('artifacts/models/road_objects_yolov8n.pt',)),
    ('Pose fall rule — optional', False, ('artifacts/models/road_pose_yolov8n.pt',)),
    ('Teammate human branch — optional', False, (
        'third_party/teammate-hads/public/models/cnn-lstm/model.json',
        'third_party/teammate-hads/public/models/cnn-lstm/class_names.json',
        'third_party/teammate-hads/public/models/cnn-lstm/group1-shard1of1.bin',
        '.venv-hads/Scripts/python.exe', 'scripts/teammate_movenet_worker.py',
        'artifacts/models/teammate_movenet_native/movenet.xml',
        'artifacts/models/teammate_movenet_native/movenet.bin')),
)

FEATURES = (
    ('Vehicle accidents','Available detector','Existing pretrained vehicle-accident model',
     'Current model missed four of five starter accidents. The offline alternative caught four but falsely warned on one of three normal clips.'),
    ('Physical fights','Available detector','Scene detector plus an eight-sample classifier',
     'Detected an author-supplied demo; limited controls. Fighting does not establish road-rage motive.'),
    ('People and vehicles','Available tracking','Separate object classes and per-camera track histories',
     'Identity switches and missed objects remain possible. Overlap alone never triggers a collision.'),
    ('Restricted-zone intrusion','Available rules','Configured area and two consecutive tracked entries',
     'Software checks pass; field detection accuracy is unmeasured.'),
    ('Human falls / teammate model','Optional and experimental','Final trained checkpoint and existing optional pose rule',
     'Sparse usable poses and real fall misses observed. Offline rule experiments are not installed live.'),
    ('Wrong-way vehicles','Experimental rules','Tracked movement opposite a configured lane direction',
     'One source-backed development target warned; broader turning/occlusion controls remain needed.'),
    ('Stalled vehicles','Experimental rules','Continuous low movement in a configured road lane',
     'No verified continuously stopped positive yet. Queues, parking and broken tracks need controls.'),
    ('Possible crowd danger','Experimental index','Tracked count, conflicting movement and count growth',
     'Current rule missed three staged escapes and warned on two normal controls. Index is not stampede probability.'),
    ('Mugging','Manual review only','Reviewer can assign a suspected-mugging category',
     'No automatic mugging detector is connected.'),
    ('Police / ambulance requests','Local simulation','Reviewed category-based routing and request timelines',
     'No real service contacted; an owned destination and authorised integration are needed.'),
    ('Evidence and blockchain','Available local workflow','Coordinate-only evidence, hashes and local Ethereum test ledger',
     'Hash agreement proves byte integrity, not incident truth. The test chain resets when its node restarts.'),
)


def model_file_status(root):
    root = Path(root).resolve()
    rows=[]
    for name,core,paths in MODEL_GROUPS:
        missing=[]
        for relative in paths:
            asset=(root/relative).resolve()
            try:
                available=asset.is_relative_to(root) and asset.is_file() and asset.stat().st_size>0
            except OSError:
                available=False
            if not available:missing.append(relative)
        rows.append({'name':name,'core':core,'files_present':not missing,'missing_files':missing,
                     'meaning':'Nonempty local files only; loading, GPU use and fingerprint integrity are not tested here.'})
    return rows


def camera_status(hub=None, now=None):
    now=time.monotonic() if now is None else now
    rows=[]
    for name,worker in getattr(hub,'workers',{}).items():
        snapshot=worker.snapshot()
        updated=snapshot.get('updated_at')
        recent=(type(updated) in (int,float) and math.isfinite(updated) and 0<=now-updated<=3)
        running=worker.thread.is_alive()
        fresh=running and snapshot.get('status')=='Monitoring' and recent
        fps=snapshot.get('fps')
        fps=fps if fresh and type(fps) in (int,float) and math.isfinite(fps) and fps>=0 else None
        config=getattr(worker,'scene_config',{})
        traffic=config.get('traffic') or {}
        rows.append({'name':name,'status':snapshot.get('status','Unavailable'),'worker_running':running,
            'fresh_frames':fresh,'processing_fps':fps,'storage_error':bool(snapshot.get('record_error')),
            'enabled_checks':[label for key,label in (('fall_enabled','Pose fall rule'),
                ('teammate_enabled','Teammate falls/fights')) if config.get(key)]
                +['Restricted zone']*bool(config.get('zone'))
                +[label for key,label in (('stalled_enabled','Stalled vehicle'),
                    ('wrong_way_enabled','Wrong way'),('crowd_enabled','Crowd index')) if traffic.get(key)]})
    return rows


def alarm_status(state=None):
    if (not isinstance(state,dict) or type(state.get('enabled')) is not bool
            or type(state.get('latched')) is not bool):
        return {'reported':False,'enabled':None,'latched':None,'label':'Not reported by browser'}
    return {'reported':True,'enabled':state['enabled'],'latched':state['latched'],
            'label':'Latched — browser report' if state['latched'] else
                    'Enabled — browser report' if state['enabled'] else 'Off — browser report'}


def collect_readiness(root, hub=None, alarm_state=None, now=None):
    files=model_file_status(root)
    cameras=camera_status(hub,now)
    return {'model_files':files,'core_groups_present':sum(r['core'] and r['files_present'] for r in files),
            'core_groups_required':sum(r['core'] for r in files),'cameras':cameras,
            'configured_cameras':len(cameras),'fresh_cameras':sum(r['fresh_frames'] for r in cameras),
            'alarm':alarm_status(alarm_state),'external_emergency_dispatch':'Local simulation only',
            'accuracy_target_achieved':None,
            'meaning':'Availability and current session state only; not an overall readiness percentage, live test or accuracy measurement.'}

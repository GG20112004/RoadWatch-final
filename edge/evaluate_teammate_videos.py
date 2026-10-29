"""Source-verified saved-video evaluation of the optional trained human branch."""
from datetime import datetime,timezone
import json
import math
from time import perf_counter

import cv2

from edge.live_monitor import LiveModels, TemporalWindow
from edge.prepare_detrac import write_json
from edge.teammate_pose_model import PINNED_FILES, MODEL_DIR
from shared.evaluation import ROOT, MANIFEST, load_manifest, manifest_hash, metrics, model_file_hashes
from shared.incidents import sha256_file
from shared.teammate_evaluation import human_clip_prediction

OUTPUT = ROOT/'storage/teammate_evaluation/latest.json'
CODE = ('edge/evaluate_teammate_videos.py','shared/teammate_evaluation.py',
        'edge/teammate_human_monitor.py','edge/teammate_pose_model.py','edge/live_monitor.py',
        'edge/scene_tracker.py','scripts/teammate_movenet_worker.py')
CLIPS = ('walking-review','traffic-review-01','traffic-review-02','fight-demo-review')


def model_hashes():
    files = model_file_hashes()
    files['artifacts/models/road_objects_yolov8n.pt'] = sha256_file(ROOT/'artifacts/models/road_objects_yolov8n.pt')
    for name,expected in PINNED_FILES.items():
        path = MODEL_DIR/name
        if sha256_file(path)!=expected:
            raise ValueError('Teammate checkpoint fingerprint differs.')
        files[path.relative_to(ROOT).as_posix()] = expected
    directory = ROOT/'artifacts/models/teammate_movenet_native'
    for name in ('source.json','openvino-source.json'):
        if (directory/name).exists():
            files[(directory/name).relative_to(ROOT).as_posix()] = sha256_file(directory/name)
    return files


def evaluate_clip(clip, models):
    path = ROOT/clip['path']
    if sha256_file(path)!=clip['source_sha256']:
        raise ValueError('Human evaluation video differs from its source fingerprint.')
    capture = cv2.VideoCapture(str(path))
    window = TemporalWindow()
    window.teammate_enabled = True
    frames = 0
    samples = []
    candidates = []
    started = perf_counter()
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        expected = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if not capture.isOpened() or not math.isfinite(fps) or not 1<=fps<=240 or expected<=0:
            raise ValueError('A readable human evaluation video and valid cadence are required.')
        stride = max(1,round(fps/3.2))
        while True:
            ok,image = capture.read()
            if not ok:
                break
            number = frames
            frames += 1
            if number%stride:
                continue
            timestamp = number/fps
            models.infer(image,window,timestamp+.001)
            if window.human_failed:
                raise RuntimeError(window.human_report['status'])
            report = window.human_report
            samples.append({'time_seconds':timestamp, 'people':report['people'],
                            'status':report['status'],'pose_inference_ms':report['pose_inference_ms']})
            candidates.extend({key:c[key] for key in ('kind','track_id','start','end','model_score','class_scores')}
                               for c in window.human_candidates)
            del image
        if frames!=expected or sha256_file(path)!=clip['source_sha256']:
            raise ValueError('Incomplete human-video decoding or source changed; no quiet result scored.')
    finally:
        capture.release()
    people = [p for s in samples for p in s['people']]
    labels = {'fight':clip['labels']['fight'],'fall':None}
    predictions = {kind:human_clip_prediction(samples,candidates,kind) for kind in labels}
    return {'id':clip['id'],'source_group':clip['source_group'],'source_sha256':clip['source_sha256'],
            'split':clip['split'],'status':'complete','labels':labels,'predictions':predictions,
            'label_basis':{'fight':clip['label_basis'],'fall':'Unknown: existing incident review did not supply a fall label.'},
            'decoded_frames':frames,'sampled_frames':len(samples),'source_fps':fps,'sampling_fps':fps/stride,
            'maximum_reliable_pose_run':max((p['frames'] for p in people),default=0),
            'scored_person_windows':sum(p.get('scores') is not None for p in people),
            'person_observations':len(people),
            'candidate_counts':{kind:sum(c['kind']==kind for c in candidates) for kind in labels},
            'operational_fight_missed':labels['fight'] is True and not predictions['fight'],
            'backend':report['backend'],'processing_seconds':perf_counter()-started,
            'samples':samples,'candidates':candidates}


def evaluate():
    manifest = load_manifest()
    initial_manifest = manifest_hash(manifest)
    initial_models = model_hashes()
    initial_code = {p:sha256_file(ROOT/p) for p in CODE}
    selected = [c for c in manifest['clips'] if c['id'] in CLIPS]
    if len(selected)!=len(CLIPS):
        raise ValueError('All four reviewed starter videos are required.')
    models = LiveModels()
    rows = []
    try:
        models.prepare_teammate()
        for clip in selected:
            print('Evaluating human branch: '+clip['id'],flush=True)
            try:
                row = evaluate_clip(clip,models)
            except (ValueError,RuntimeError,OSError) as error:
                row = {'id':clip['id'],'source_group':clip['source_group'],'split':clip['split'],
                       'status':'failed','labels':{'fight':clip['labels']['fight'],'fall':None},
                       'predictions':{'fight':None,'fall':None},'error':str(error)}
            rows.append(row)
            print(json.dumps({k:row.get(k) for k in ('id','status','maximum_reliable_pose_run',
                  'scored_person_windows','candidate_counts','predictions','error')}),flush=True)
    finally:
        if models.teammate:
            models.teammate.close()
    if manifest_hash(load_manifest())!=initial_manifest or model_hashes()!=initial_models:
        raise ValueError('Review list or model assets changed during human evaluation.')
    result = {'test':'Full saved-video human-branch development evaluation; not webcam or general accuracy',
              'run_at_utc':datetime.now(timezone.utc).isoformat(),'manifest_sha256':initial_manifest,
              'model_file_hashes':initial_models,'code_sha256':initial_code,
              'parameters':{'target_sampling_fps':3.2,'pose_window':30,'threshold':.8,'margin':.1,
                            'confirmation_windows':2,'tracking_policy':'Unchanged default SceneTracker'},
              'clips':rows,'metrics':{split:{kind:metrics(rows,kind,split) for kind in ('fight','fall')}
                                     for split in ('development','test')},
              'operational_summary':{'reviewed_fight_positives':sum(r['labels']['fight'] is True for r in rows),
                                     'fight_positives_without_candidate':sum(r['labels']['fight'] is True and r['predictions']['fight'] is not True for r in rows),
                                     'videos_without_usable_decision':sum(r['predictions']['fight'] is None for r in rows)},
              'training_performed':False,'production_database_modified':False,'camera_started':False,
              'browser_sound_played':False,'external_alerts':'disabled',
              'limitations':['All four inputs are previously reviewed development examples; training overlap is unknown.',
                             'The fight positive is an upstream demo rather than an independent held-out recording.',
                             'Fall reference labels are unknown; no fall accuracy or false-alarm claim is made.',
                             'No usable pose-window pair means unavailable analysis, not a correct quiet negative.',
                             'A positive without an alert is an operational miss even if unavailable for classifier metrics.',
                             'Checkpoint training cadence is unconfirmed; actual sampled rate and window duration are recorded.']}
    write_json(OUTPUT,result)
    print(json.dumps({'metrics':result['metrics'],'operational_summary':result['operational_summary']},indent=2))
    return result


if __name__=='__main__':
    evaluate()

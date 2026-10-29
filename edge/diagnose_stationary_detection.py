"""Offline input-size comparison for the reviewed source-labelled vehicle."""
from datetime import datetime, timezone
import json
import math
from time import perf_counter

import cv2
import torch
from ultralytics import YOLO

from edge.prepare_detrac import write_json
from edge.prepare_traffic_positives import DIRECTORY, REVISION
from edge.scene_tracker import CLASSES, SceneTracker
from edge.offline_scene_tracker import OfflineSceneTracker
from shared.evaluation import ROOT
from shared.incidents import sha256_file
from shared.source_vehicle_audit import audit_target, box_iou
from shared.traffic_evaluation import (REPORT, MODEL, MODEL_SHA256, load_manifest,
                                       report_is_current, source_timestamps)
from shared.traffic_rules import TrafficRules
from shared.traffic_rules import foot, in_area
from shared.scene_rules import VEHICLES


def normal_controls(model, device, manifest, reference):
    results = []
    for clip in manifest['clips']:
        if clip['id'] not in ('traffic-review-01','traffic-review-02'):
            continue
        baseline = next(r for r in reference['clips'] if r['id']==clip['id'])
        trackers = {'baseline':SceneTracker(), 'low_activation':OfflineSceneTracker(.15,True),
                    'iou_matching':OfflineSceneTracker(.25,False)}
        rules = {name:TrafficRules(clip['config']) for name in trackers}
        events = {name:[] for name in trackers}
        path = ROOT/clip['path']
        if sha256_file(path)!=clip['source_sha256'] or baseline['status']!='complete':
            raise ValueError('Normal control source or reference is invalid.')
        cap = cv2.VideoCapture(str(path))
        frames = 0
        samples = 0
        try:
            if not cap.isOpened():
                raise ValueError('Normal control cannot be read.')
            while True:
                ok,image = cap.read()
                if not ok:
                    break
                number = frames
                frames += 1
                if number % baseline['sampling_stride']:
                    continue
                timestamp = number/baseline['source_fps']
                height,width = image.shape[:2]
                prediction = model.predict(image, device=device, classes=list(CLASSES), conf=.1, iou=.7,
                                           imgsz=640,max_det=100,verbose=False,save=False,show=False,
                                           save_txt=False,save_crop=False)[0]
                for name,tracker in trackers.items():
                    objects = tracker.update(prediction.boxes,timestamp,(width,height))
                    found,_ = rules[name].update(timestamp,objects,(width,height))
                    events[name].extend({'kind':e['kind'],'confirmed_at':e['end'],'track_id':e['track_id']}
                                        for e in found)
                samples += 1
                model.predictor.results = model.predictor.batch = model.predictor.dataset = None
                del prediction
        finally:
            cap.release()
        if frames != baseline['decoded_frames'] or sha256_file(path)!=clip['source_sha256']:
            raise ValueError('Normal-control decoding is incomplete or source changed.')
        old = {kind:sum(e['kind']==kind for e in baseline['events']) for kind in ('stalled','wrong_way')}
        current = {kind:sum(e['kind']==kind for e in events['baseline']) for kind in old}
        if current != old:
            raise ValueError('Baseline normal-control candidate counts differ from the saved report.')
        results.append({'id':clip['id'],'source_group':clip['source_group'],'decoded_frames':frames,
                        'samples':samples,'labels':clip['labels'],'events':events,
                        'candidate_counts':{name:{kind:sum(e['kind']==kind for e in found)
                                                 for kind in ('stalled','wrong_way')}
                                            for name,found in events.items()}})
    if len(results)!=2:
        raise ValueError('Two reviewed normal road controls are required.')
    return results


def compare():
    manifest = load_manifest()
    reference = json.loads(REPORT.read_text(encoding='utf-8'))
    reference_digest = sha256_file(REPORT)
    if not report_is_current(reference, manifest):
        raise ValueError('Refresh the saved source-verified video report first.')
    clip = next(c for c in manifest['clips'] if c['id'] == 'ota-stationary-01')
    baseline = next(r for r in reference['clips'] if r['id'] == clip['id'])
    metadata_path = DIRECTORY/(clip['id']+'-source-detections.json')
    metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
    metadata_digest = sha256_file(metadata_path)
    provenance = json.loads((DIRECTORY/(clip['id']+'-receipt.json')).read_text(encoding='utf-8'))
    receipt = provenance['clip']
    if (metadata['revision'] != REVISION or provenance['revision'] != REVISION or
            metadata['path'] != receipt['scene']+'/testdata/object_detections.json' or
            receipt['sha256'] != clip['source_sha256'] or
            receipt['timestamps_sha256'] != clip['source_clock_sha256']):
        raise ValueError('Publisher revision, source input or capture clock is inconsistent.')
    if sha256_file(ROOT/MODEL) != MODEL_SHA256 or baseline['status'] != 'complete':
        raise ValueError('A complete baseline and unchanged multiclass model are required.')
    path = ROOT/clip['path']
    if sha256_file(path) != clip['source_sha256']:
        raise ValueError('Source video differs from its fingerprint.')
    times = source_timestamps(clip, ROOT, baseline['decoded_frames'])
    clock = json.loads((ROOT/clip['source_clock_path']).read_text(encoding='utf-8'))
    captures = {r['timestamp']:r for r in metadata['frames']}
    positions = {i for i in range(0, baseline['decoded_frames'], baseline['sampling_stride'])}
    settings = {'640':(640,.25,True),'1280':(1280,.25,True),
                '640_low_activation':(640,.15,True),'640_iou_matching':(640,.25,False)}
    variants = {}
    for name,(size,activation,fuse) in settings.items():
        tracker = SceneTracker() if activation==.25 and fuse else OfflineSceneTracker(activation,fuse)
        variants[name] = {'tracker':tracker, 'rules':TrafficRules(clip['config']),
                          'size':size, 'activation':activation, 'fuse_score':fuse,
                          'samples':[], 'raw':[], 'events':[], 'inference_seconds':0.}
    model = YOLO(str(ROOT/MODEL))
    device = 0 if torch.cuda.is_available() else 'cpu'
    cap = cv2.VideoCapture(str(path))
    frames = 0
    try:
        if not cap.isOpened():
            raise ValueError('Diagnostic source could not open.')
        while True:
            ok, image = cap.read()
            if not ok:
                break
            number = frames
            frames += 1
            if number not in positions:
                continue
            timestamp = times[number]
            source = captures.get(clock['source_timestamps_ms'][number])
            if source is None:
                raise ValueError('Exact publisher capture record is missing.')
            target = next((d for d in source['detections'] if d['object_id'] == receipt['object_id']), None)
            height, width = image.shape[:2]
            for name, variant in variants.items():
                tick = perf_counter()
                result = model.predict(image, device=device, classes=list(CLASSES), conf=.1, iou=.7,
                                       imgsz=variant['size'], max_det=100, verbose=False, save=False,
                                       save_txt=False, save_crop=False, show=False)[0]
                variant['inference_seconds'] += perf_counter()-tick
                raw = []
                for box, confidence, label in zip(result.boxes.xyxyn.cpu().tolist(),
                                                  result.boxes.conf.cpu().tolist(), result.boxes.cls.cpu().tolist()):
                    if int(label) == 2 and target:
                        raw.append((box_iou(box,target['boundingbox']),confidence))
                match = max(raw, default=(0.,None))
                objects = variant['tracker'].update(result.boxes,timestamp,(width,height))
                candidates, status = variant['rules'].update(timestamp,objects,(width,height))
                variant['samples'].append({'time_seconds':timestamp,'objects':objects,
                    'stalled_index':status['stalled']['index'],
                    'stationary_timer_by_track':{o['track_id']:min(100.,100*(timestamp-variant['rules'].tracks[o['track_id']]['first'])/clip['config']['stalled_seconds'])
                      for o in objects if o['class_name'] in VEHICLES and in_area(foot(o),clip['config']['lane'])}})
                variant['raw'].append({'time_seconds':timestamp,'source_target_present':target is not None,
                                       'best_target_iou':match[0], 'best_target_score':match[1],
                                       'target_match':target is not None and match[0]>=.5})
                variant['events'].extend({'track_id':c['track_id'],'start':c['start'],
                                           'confirmed_at':c['end'],'reason':c['reason']}
                                          for c in candidates if c['kind']=='stalled')
                model.predictor.results = model.predictor.batch = model.predictor.dataset = None
                del result
        if frames != baseline['decoded_frames'] or sha256_file(path) != clip['source_sha256']:
            raise ValueError('Incomplete diagnostic decoding or source changed.')
    finally:
        cap.release()
    comparisons = {}
    for name, variant in variants.items():
        audit = audit_target(variant['samples'],variant['events'],metadata['frames'],
                             clock['source_timestamps_ms'][0],receipt['object_id'],receipt['annotation'])
        matched_progress = [s['stationary_timer_by_track'].get(o['matched_track_id'],0.)
                            for s,o in zip(variant['samples'],audit['observations']) if o['matched_track_id']]
        comparisons[name] = {'summary':{**audit['summary'],
                                 'raw_target_matches':sum(s['target_match'] for s in variant['raw']),
                                 'raw_matches_below_track_start_threshold':sum(s['target_match'] and s['best_target_score']<.25 for s in variant['raw']),
                                 'maximum_stationary_timer_progress':max(s['stalled_index'] for s in variant['samples']),
                                 'maximum_target_stationary_seconds':max(matched_progress,default=0.)*clip['config']['stalled_seconds']/100,
                                 'inference_seconds':variant['inference_seconds']},
                                 'input_size':variant['size'],'track_activation_threshold':variant['activation'],
                                 'fuse_detection_score':variant['fuse_score'],
                                 'source_audit':audit, 'raw_samples':variant['raw'], 'samples':variant['samples']}
    baseline_reproduced = all(len(a['objects'])==len(b['objects']) and
                              all(x['track_id']==y['track_id'] and x['class_name']==y['class_name'] and
                                  all(math.isclose(p,q,abs_tol=1e-4) for p,q in zip(x['box'],y['box']))
                                  for x,y in zip(a['objects'],b['objects']))
                              for a,b in zip(variants['640']['samples'],baseline['samples']))
    if len(variants['640']['samples']) != len(baseline['samples']) or not baseline_reproduced:
        raise ValueError('Input-size diagnostic failed to reproduce baseline tracks.')
    if sha256_file(ROOT/MODEL)!=MODEL_SHA256:
        raise ValueError('Model changed during diagnostic.')
    controls = normal_controls(model,device,manifest,reference)
    if (sha256_file(ROOT/MODEL)!=MODEL_SHA256 or sha256_file(REPORT)!=reference_digest or
            sha256_file(metadata_path)!=metadata_digest or sha256_file(path)!=clip['source_sha256'] or
            not report_is_current(reference,load_manifest())):
        raise ValueError('Model, reference or source inputs changed during diagnostic.')
    output = {'test':'Offline same-weights vehicle input-size diagnostic; not accuracy evaluation',
              'run_at_utc':datetime.now(timezone.utc).isoformat(), 'source_report_sha256':reference_digest,
              'source_metadata_sha256':metadata_digest, 'model_sha256':MODEL_SHA256,
              'parameters':{'variants':{name:{'input_size':size,'track_activation_threshold':activation,
                                              'fuse_detection_score':fuse}
                                       for name,(size,activation,fuse) in settings.items()},'confidence':.1,'nms_iou':.7,
                            'stationary_wait_seconds':clip['config']['stalled_seconds'],
                            'stationary_tolerance':clip['config']['stationary_tolerance'],'lane':clip['config']['lane']},
              'baseline_tracks_reproduced':baseline_reproduced,'comparisons':comparisons,'normal_controls':controls,
              'code_sha256':{p:sha256_file(ROOT/p) for p in ('edge/diagnose_stationary_detection.py',
                              'edge/offline_scene_tracker.py','shared/source_vehicle_audit.py')},
              'decoded_frames':frames,'device':torch.cuda.get_device_name(0) if device==0 else 'cpu',
              'live_configuration_changed':False,'training_performed':False,'production_database_modified':False,
              'source_frames_saved':False,'external_alerts':'disabled',
              'limitations':['One source-assisted development excerpt with unknown pretrained overlap.',
                             'Two reused normal development controls cannot establish identity-switch rates or general false alarms.',
                             'Publisher detections are not manually verified vehicle box ground truth.',
                             'Better target box matching cannot establish breakdown cause or general accuracy.',
                             'Inference timing includes predictor warmup; not live end-to-end FPS.']}
    write_json(ROOT/'storage/traffic_diagnostics/stationary-detection-comparison.json',output)
    print(json.dumps({'target':{size:r['summary'] for size,r in comparisons.items()},
                      'normal_controls':{r['id']:r['candidate_counts'] for r in controls}},indent=2))
    return output


if __name__=='__main__':
    compare()

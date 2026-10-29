"""Controlled accident input-size comparison on the saved development samples."""
from datetime import datetime, timezone
import json
import math
import os
from time import perf_counter

import cv2
import torch

from shared.evaluation import ROOT, REPORT, ClipDecision, load_manifest, manifest_hash, metrics, model_file_hashes
from shared.incidents import sha256_file


def main():
    manifest = load_manifest()
    reference = json.loads(REPORT.read_text(encoding='utf-8'))
    if reference['manifest_sha256'] != manifest_hash(manifest) or reference.get('model_file_hashes') != model_file_hashes():
        raise RuntimeError('Run evaluation first; its labels and weights must match the current manifest.')
    by_id = {row['id']: row for row in reference['clips']}
    os.environ['YOLO_CONFIG_DIR'] = str(ROOT/'.ultralytics')
    os.environ['YOLO_AUTOINSTALL'] = 'false'
    from ultralytics import YOLO
    model = YOLO(str(ROOT/'artifacts/models/accident.pt'))
    if set(model.names.values()) != {'Accident'}:
        raise RuntimeError('Unexpected model classes.')
    default_size = model.overrides.get('imgsz',640)
    if default_size != 640:
        raise RuntimeError('The comparison expects the saved baseline input size of 640.')
    selected_args = {key:model.ckpt.get('train_args',{}).get(key) for key in ('model','epochs','imgsz','pretrained')}
    device = 0 if torch.cuda.is_available() else 'cpu'
    sizes = (640,1280)
    results = {size:[] for size in sizes}
    started = perf_counter()
    baseline_consistent = True
    for clip in manifest['clips']:
        if clip['split'] != 'development':
            continue
        previous = by_id.get(clip['id'])
        if not previous or previous['status'] != 'complete':
            raise RuntimeError('Diagnostic needs a complete saved development run.')
        file = ROOT/clip['path']
        if sha256_file(file) != clip['source_sha256']:
            raise RuntimeError('A source video changed after evaluation.')
        print('Comparing input sizes:',clip['id'],flush=True)
        samples = {round(row['video_time_seconds']*previous['source_fps']):row for row in previous['samples']}
        capture = cv2.VideoCapture(str(file))
        decisions = {size:ClipDecision('accident') for size in sizes}
        traces = {size:[] for size in sizes}
        seconds = {size:0 for size in sizes}
        source_size = None
        try:
            if not capture.isOpened():
                raise RuntimeError('Cannot read the diagnostic video.')
            if not math.isclose(capture.get(cv2.CAP_PROP_FPS),previous['source_fps'],rel_tol=1e-8):
                raise RuntimeError('Source metadata differs from the saved run.')
            for index in range(max(samples)+1):
                ok, frame = capture.read()
                if not ok:
                    raise RuntimeError('Video stopped before its saved sample positions.')
                if index not in samples:
                    del frame
                    continue
                source_size = [frame.shape[1],frame.shape[0]]
                timestamp = samples[index]['video_time_seconds']
                for size in sizes:
                    tick = perf_counter()
                    result = model.predict(frame,imgsz=size,device=device,conf=.1,verbose=False,
                        save=False,show=False,save_txt=False,save_crop=False)[0]
                    score = max(result.boxes.conf.cpu().tolist(),default=0.)
                    seconds[size] += perf_counter()-tick
                    decisions[size].append(timestamp,score)
                    traces[size].append({'video_time_seconds':timestamp,'score':score})
                    if size == 640 and not math.isclose(score,samples[index]['accident'],abs_tol=1e-4):
                        baseline_consistent = False
                    del result
                    model.predictor.results = None
                    model.predictor.batch = None
                del frame
        finally:
            capture.release()
        for size in sizes:
            decision = decisions[size]
            row = {**clip,'status':'complete','source_size':source_size,
                'predictions':{'accident':decision.prediction,'fight':None},
                'maximum_accident_score':decision.maximum_score,'samples':traces[size],
                'inference_seconds':seconds[size],
                'sampled_inference_throughput':len(traces[size])/seconds[size] if seconds[size] else None}
            results[size].append(row)
        baseline_consistent &= decisions[640].prediction == previous['predictions']['accident']
        print({size:{'candidate':decisions[size].prediction,'maximum_score':round(decisions[size].maximum_score or 0,4)} for size in sizes},flush=True)
    report = {'run_at_utc':datetime.now(timezone.utc).isoformat(),
        'experiment':'Same model, source frames, 0.6 threshold and two-sample rule; change only accident imgsz 640 to 1280.',
        'manifest_sha256':manifest_hash(manifest),'model_file_hashes':model_file_hashes(),
        'checkpoint_training_args':selected_args,'saved_baseline_reproduced':baseline_consistent,
        'comparisons':{str(size):{'metrics':metrics(rows,'accident','development'),'clips':rows} for size,rows in results.items()},
        'total_seconds':perf_counter()-started,'live_configuration_changed':False,'original_evaluation_overwritten':False,
        'production_database_modified':False,'source_frames_saved':False,'external_alerts':'disabled',
        'limitations':'Six small development clips with unknown pretrained training overlap; one reviewed negative. This is a diagnostic, not independent testing or evidence of deployment accuracy. Throughput excludes fight inference, decoding and other live overhead.'}
    output = ROOT/'storage/evaluation/accident_diagnostic.json'
    temporary = output.with_suffix('.json.part')
    temporary.write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    temporary.replace(output)
    print('Saved baseline reproduced:',baseline_consistent,flush=True)
    print(json.dumps({key:value['metrics'] for key,value in report['comparisons'].items()},indent=2),flush=True)
    print('Results:',output.relative_to(ROOT),flush=True)


if __name__ == '__main__':
    main()

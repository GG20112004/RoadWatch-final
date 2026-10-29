"""Fresh paired accident inference on all currently reviewed development clips."""
from datetime import datetime,timezone
import json
import math
import os
from time import perf_counter

import cv2
import torch

from edge.compare_accident import DIRECTORY,FILES,REPO,REVISION,load_candidate,verify_files
from edge.prepare_detrac import write_json
from shared.accident_recheck import reference_grid,score_summary,validate_paired_samples
from shared.evaluation import ROOT,MANIFEST,REPORT,load_manifest,manifest_hash,metrics,model_file_hashes
from shared.incidents import sha256_file
from shared.live_incidents import THRESHOLDS

OUTPUT_DIRECTORY=ROOT/'storage/evaluation/accident-recheck'
OUTPUT=OUTPUT_DIRECTORY/'latest.json'
CODE=('edge/recheck_accident.py','edge/compare_accident.py','shared/accident_recheck.py',
      'shared/evaluation.py','shared/live_incidents.py')


def verify_dependencies(dependencies):
    for name,digest in dependencies.items():
        asset=(ROOT/name).resolve()
        if not asset.is_relative_to(ROOT.resolve()) or sha256_file(asset)!=digest:
            raise ValueError('Paired accident dependency changed: '+name)


def run_check():
    torch.set_num_threads(2)
    os.environ['YOLO_CONFIG_DIR']=str(ROOT/'.ultralytics')
    os.environ['YOLO_AUTOINSTALL']='false'
    manifest=load_manifest()
    reference=json.loads(REPORT.read_text(encoding='utf-8'))
    if (THRESHOLDS['accident']!=(.6,False) or reference['minimum_consecutive_samples']!=2
            or reference['thresholds']['accident']!={'value':.6,'strict':False}):
        raise ValueError('This recheck requires the unchanged 0.6/two-sample accident policy.')
    if reference['manifest_sha256']!=manifest_hash(manifest) or reference['model_file_hashes']!=model_file_hashes():
        raise ValueError('Current saved evaluation/reviews/weights do not match.')
    selected=[c for c in manifest['clips'] if c['split']=='development' and c['labels']['accident'] is not None]
    excluded=[{'id':c['id'],'reason':'Unknown accident label; excluded without inference'} for c in manifest['clips']
              if c['split']=='development' and c['labels']['accident'] is None]
    if not selected or not any(c['labels']['accident'] for c in selected) or not any(not c['labels']['accident'] for c in selected):
        raise ValueError('Paired accident check needs reviewed positives and negatives.')
    by_id={r['id']:r for r in reference['clips']}
    if len(by_id)!=len(reference['clips']):raise ValueError('Duplicate baseline clip IDs.')
    grids={c['id']:reference_grid(c,by_id[c['id']]) for c in selected}
    verify_files()
    dependencies={MANIFEST.relative_to(ROOT).as_posix():sha256_file(MANIFEST),
                  REPORT.relative_to(ROOT).as_posix():sha256_file(REPORT),**reference['model_file_hashes'],
                  **{p:sha256_file(ROOT/p) for p in CODE},
                  **{(DIRECTORY/name).relative_to(ROOT).as_posix():digest for name,(_,digest) in FILES.items()},
                  **{c['path']:c['source_sha256'] for c in selected}}
    verify_dependencies(dependencies)
    version=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run_root=OUTPUT_DIRECTORY/version
    run_root.mkdir(parents=True)
    plan={'recorded_at_utc':datetime.now(timezone.utc).isoformat(),'selection':[c['id'] for c in selected],
          'excluded':excluded,'dependency_sha256':dependencies,'candidate_repository':REPO,'candidate_revision':REVISION,
          'parameters':{'threshold':.6,'minimum_consecutive_samples':2,'maximum_gap_seconds':.7,
              'extraction_floor':.1,'existing_yolo_imgsz':640,'candidate_shortest_edge':800,
              'candidate_longest_edge':1333,'baseline_score_tolerance':1e-4},
          'sample_grid':grids,'scope':'Consumed development clips; fixed-policy selection recorded before new inference.'}
    plan_path=run_root/'frozen-plan.json'
    write_json(plan_path,plan)
    plan_digest=sha256_file(plan_path)
    from ultralytics import YOLO
    started=perf_counter()
    existing=YOLO(str(ROOT/'artifacts/models/accident.pt'))
    if set(existing.names.values())!={'Accident'}:raise ValueError('Unexpected existing accident class mapping.')
    candidate,processor,device=load_candidate()
    loaded_seconds=perf_counter()-started
    rows=[]
    for clip in selected:
        grid=grids[clip['id']];saved=by_id[clip['id']]
        print('Paired accident check: '+clip['id'],flush=True)
        capture=cv2.VideoCapture(str(ROOT/clip['path']))
        traces={'existing':[],'candidate':[]}
        seconds={'existing':0.,'candidate':0.}
        decoded=0;sample_indices=set(grid['indices'])
        try:
            fps=capture.get(cv2.CAP_PROP_FPS)
            metadata_frames=capture.get(cv2.CAP_PROP_FRAME_COUNT)
            if (not capture.isOpened() or not math.isclose(fps,grid['fps'],rel_tol=1e-8)
                    or not math.isfinite(metadata_frames) or abs(metadata_frames-grid['frames'])>1):
                raise ValueError('Source metadata differs from the saved complete baseline.')
            while True:
                ok,frame=capture.read()
                if not ok:break
                index=decoded;decoded+=1
                if decoded>grid['frames']:raise ValueError('Source decoded beyond its saved complete baseline.')
                if index not in sample_indices:
                    del frame;continue
                timestamp=index/fps
                tick=perf_counter()
                detections=existing.predict(frame,imgsz=640,device=0 if device.startswith('cuda') else 'cpu',
                    conf=.1,verbose=False,save=False,show=False,save_txt=False,save_crop=False)[0]
                score=max(detections.boxes.conf.cpu().tolist(),default=0.)
                seconds['existing']+=perf_counter()-tick
                traces['existing'].append({'video_time_seconds':timestamp,'score':score})
                del detections
                existing.predictor.results=None;existing.predictor.batch=None
                tick=perf_counter()
                rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
                with torch.inference_mode():
                    inputs=processor(images=rgb,return_tensors='pt').to(device)
                    outputs=candidate(**inputs)
                    detections=processor.post_process_object_detection(outputs,threshold=.1,
                        target_sizes=torch.tensor([rgb.shape[:2]],device=device))[0]
                classes={label:max(detections['scores'][detections['labels']==label].cpu().tolist(),default=0.)
                         for label in (0,1,2)}
                seconds['candidate']+=perf_counter()-tick
                traces['candidate'].append({'video_time_seconds':timestamp,'score':max(classes[0],classes[1]),
                                            'scores_by_class_id':classes})
                del frame,rgb,inputs,outputs,detections
            if decoded!=grid['frames']:raise ValueError('Video ended before its saved complete decode count.')
        finally:capture.release()
        difference=validate_paired_samples(saved['samples'],traces['existing'],traces['candidate'])
        summaries={name:score_summary(samples) for name,samples in traces.items()}
        if summaries['existing']['prediction']!=saved['predictions']['accident']:
            raise ValueError('Fresh existing accident decision changed from saved evaluation.')
        row={**clip,'status':'complete','decoded_frames':decoded,'sampled_frames':len(traces['existing']),
             'source_fps':fps,'sampling_interval_frames':grid['stride'],'samples':traces,'summaries':summaries,
             'maximum_baseline_score_difference':difference,'offline_inference_seconds':seconds}
        rows.append(row)
        print(json.dumps({'id':clip['id'],'existing':summaries['existing'],'candidate':summaries['candidate']}),flush=True)
    verify_dependencies(dependencies)
    if sha256_file(plan_path)!=plan_digest:raise ValueError('Frozen plan changed during paired inference.')
    measured={}
    for branch in ('existing','candidate'):
        metric_rows=[{**r,'predictions':{'accident':r['summaries'][branch]['prediction'],'fight':None}} for r in rows]
        measured[branch]=metrics(metric_rows,'accident','development')
    report={'test':'Fresh paired accident development check; no live-model replacement or accuracy target claim',
        'checked_at_utc':datetime.now(timezone.utc).isoformat(),'run_root':run_root.relative_to(ROOT).as_posix(),
        'plan_path':plan_path.relative_to(ROOT).as_posix(),'plan_sha256':plan_digest,'dependency_sha256':dependencies,
        'manifest_sha256':manifest_hash(manifest),'candidate_repository':REPO,'candidate_revision':REVISION,
        'label_mapping':candidate.config.id2label,'accident_class_ids':[0,1],
        'parameters':plan['parameters'],'device':device,'model_load_seconds':loaded_seconds,
        'total_seconds_including_load':perf_counter()-started,'clips':rows,'excluded':excluded,'metrics':measured,
        'always_positive_baseline_accuracy':sum(c['labels']['accident'] for c in selected)/len(selected),
        'decoded_frames':sum(r['decoded_frames'] for r in rows),'sampled_frames_per_model':sum(r['sampled_frames'] for r in rows),
        'baseline_scores_and_decisions_reproduced':True,'training_performed':False,'live_model_replaced':False,
        'checkpoint_modified':False,'production_database_modified':False,'source_frames_saved':False,
        'camera_started':False,'external_alerts':'disabled','speakers_played':False,
        'decision':'Retain the current live detector; alternative remains offline pending independent controls and live load checks.',
        'limitations':['These are consumed development inputs, not independent held-out videos; training overlap is unknown.',
            'Five curated accidents and three normals are a small, imbalanced sample; scores are not calibrated probabilities.',
            'First confirmation uses source video time, not verified accident onset or real capture latency.',
            'Inference is alternating offline on saved frame positions, not concurrent camera performance or localization accuracy.',
            'The unknown-label fight compilation is excluded; no absent label is converted into a negative.',
            'The teammate human-anomaly checkpoint, live accident detector and earlier active report remain unchanged.']}
    write_json(run_root/'report.json',report);write_json(OUTPUT,report)
    print(json.dumps({'metrics':measured,'decision':report['decision'],'report':str(OUTPUT)},indent=2),flush=True)
    return report


if __name__=='__main__':run_check()

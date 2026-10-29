"""Reuse consumed UA-DETRAC blocks for an offline tracker development comparison."""
from datetime import datetime,timezone
import json

import cv2
import torch
from ultralytics import YOLO

from edge.evaluate_detrac_holdout import checked_manifest, track_summary
from edge.offline_scene_tracker import OfflineSceneTracker
from edge.prepare_detrac import write_json
from edge.scene_tracker import SceneTracker
from shared.detrac_data import COCO_VEHICLES, score_frame, summarize
from shared.detrac_holdout import TrackContinuity
from shared.evaluation import ROOT
from shared.incidents import sha256_file
from shared.tracker_comparison import COMPARISON_CODE, PairedIdentityCheck, difficult_targets

OUTPUT = ROOT/'storage/tracker_overlap_check'
CODE = COMPARISON_CODE


def compare():
    original_protocol_path = ROOT/'data/detrac-holdout/protocol.json'
    original_report_path = ROOT/'storage/detrac-holdout/report.json'
    original_manifest_path = ROOT/'data/detrac-holdout/manifest.json'
    original = json.loads(original_protocol_path.read_text(encoding='utf-8'))
    old_report = json.loads(original_report_path.read_text(encoding='utf-8'))
    hashes = {p.relative_to(ROOT).as_posix():sha256_file(p) for p in
              (original_protocol_path,original_report_path,original_manifest_path)}
    if (old_report['protocol_sha256']!=hashes[original_protocol_path.relative_to(ROOT).as_posix()] or
            old_report['manifest_sha256']!=hashes[original_manifest_path.relative_to(ROOT).as_posix()]):
        raise ValueError('Consumed-sample reference does not match its frozen sources.')
    model_spec = original['models']['baseline']
    if sha256_file(ROOT/model_spec['path']) != model_spec['sha256']:
        raise ValueError('The baseline model differs from the consumed-sample protocol.')
    run = OUTPUT/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    protocol = {'frozen_at_utc':datetime.now(timezone.utc).isoformat(),
                'scope':'Development comparison on eight already-consumed original-test recordings; not a new held-out test.',
                'source_hashes':hashes,'model':model_spec,
                'parameters':original['parameters'],
                'changed_parameter':{'baseline_fuse_score':True,'experiment_fuse_score':False},
                'overlap_iou_threshold':.1,
                'code_sha256':{name:sha256_file(ROOT/name) for name in CODE},
                'adoption_gate':'No automatic adoption. Compare recall with unmatched outputs and common-pair identity changes; regression on difficult scenes keeps the experiment offline.',
                'training_allowed':False,'threshold_search_allowed':False,'new_recordings_consumed':0}
    write_json(run/'protocol.json',protocol)
    manifest = checked_manifest(original)
    rows = [r for r in manifest['frames'] if r['tracking']]
    parameters = original['parameters']
    trackers = {name:{seq:SceneTracker() if name=='baseline' else OfflineSceneTracker(.25,False)
                      for seq in manifest['sequences']} for name in ('baseline','iou_matching')}
    continuity = {name:{seq:TrackContinuity() for seq in manifest['sequences']} for name in trackers}
    paired = {seq:PairedIdentityCheck(parameters['tracking_source_frame_stride']) for seq in manifest['sequences']}
    scores = {name:[] for name in trackers}
    model = YOLO(str(ROOT/model_spec['path']))
    device = 0 if torch.cuda.is_available() else 'cpu'
    for index,row in enumerate(rows,1):
        path = ROOT/row['path']
        if sha256_file(path)!=row['sha256']:
            raise ValueError('Cached original image changed.')
        image = cv2.imread(str(path))
        if image is None or image.shape!=(row['height'],row['width'],3):
            raise ValueError('Cached original image cannot be decoded at its recorded shape.')
        result = model.predict(image,device=device,classes=COCO_VEHICLES,
                               conf=parameters['prediction_floor'],iou=parameters['nms_iou'],
                               imgsz=parameters['input_size'],max_det=parameters['max_detections'],
                               verbose=False,save=False,save_txt=False,save_crop=False,show=False)[0]
        overlap,occluded = difficult_targets(row['targets'])
        matches = {}
        for name,states in trackers.items():
            objects = states[row['sequence']].update(result.boxes,
                         row['frame']/parameters['nominal_source_fps'],(row['width'],row['height']))
            predictions = [{'box':[o['box'][0]*row['width'],o['box'][1]*row['height'],
                                   o['box'][2]*row['width'],o['box'][3]*row['height']],
                            'score':o['score'],'track_id':o['track_id']} for o in objects]
            scored = score_frame(row['targets'],predictions,row['ignored_regions'])
            matches[name] = {p['track_id']:p['prediction']['track_id'] for p in scored.pop('pairs')}
            continuity[name][row['sequence']].update(row['frame'],
                [t['track_id'] for t in row['targets']],matches[name],parameters['tracking_source_frame_stride'])
            scores[name].append({'sequence':row['sequence'],'frame':row['frame'],
                **scored,'overlapping_boxes':len(overlap),'matched_overlapping_boxes':len(overlap & set(matches[name])),
                'gt_track_matches':list(matches[name].items())})
        paired[row['sequence']].update(row['frame'],row['targets'],matches)
        model.predictor.results = model.predictor.batch = model.predictor.dataset = None
        del result,image
        if index%80==0:
            print(f'Compared {index}/{len(rows)} cached tracking observations',flush=True)
    summaries = {}
    for name,entries in scores.items():
        summaries[name] = track_summary(entries,continuity[name])
        overlapping = sum(r['overlapping_boxes'] for r in entries)
        matched = sum(r['matched_overlapping_boxes'] for r in entries)
        summaries[name].update(overlapping_boxes=overlapping,matched_overlapping_boxes=matched,
                               overlapping_recall=matched/overlapping if overlapping else None)
    old_baseline = old_report['results']['baseline']['tracking']
    for key in ('tp','fp','fn','adjacent_matched_pairs','adjacent_id_changes','visible_missing_returns'):
        if summaries['baseline'][key] != old_baseline[key]:
            raise ValueError('Default tracker did not reproduce the original consumed-sample result: '+key)
    for path,digest in hashes.items():
        if sha256_file(ROOT/path)!=digest:
            raise ValueError('Source policy, report or data manifest changed during comparison.')
    if sha256_file(ROOT/model_spec['path'])!=model_spec['sha256']:
        raise ValueError('Model changed during comparison.')
    paired_summary = {group:{key:sum(c.summary()[group][key] for c in paired.values())
                            for key in ('common_adjacent_pairs','baseline_id_changes','iou_matching_id_changes')}
                      for group in ('all','overlap_or_occluded')}
    by_sequence = {}
    for seq in manifest['sequences']:
        by_sequence[seq] = {'weather':manifest['sequences'][seq],'paired':paired[seq].summary(),
                            **{name:{**summarize([r for r in scores[name] if r['sequence']==seq]),
                                      **continuity[name][seq].summary()} for name in scores}}
    result = {'test':'Already-consumed UA-DETRAC development tracker comparison; not new held-out accuracy',
              'run_at_utc':datetime.now(timezone.utc).isoformat(),'protocol_path':(run/'protocol.json').relative_to(ROOT).as_posix(),
              'protocol_sha256':sha256_file(run/'protocol.json'),'source_hashes':hashes,
              'code_sha256':protocol['code_sha256'],'model_sha256':model_spec['sha256'],
              'summary':summaries,'paired_identity':paired_summary,'by_sequence':by_sequence,'frames':scores,
              'device':torch.cuda.get_device_name(0) if device==0 else 'cpu',
              'baseline_reproduced':True,'new_recordings_consumed':0,'downloads_performed':False,
              'decision':'Keep default live tracker; overlap-only association remains an offline candidate.',
              'decision_basis':['Matching recall improves but unmatched outputs rise from 268 to 400.',
                                'Common difficult-pair ID changes worsen in one rainy and one night recording.',
                                'The two normal event controls and one suspected-breakdown example do not establish general incident reliability.'],
              'training_performed':False,'live_policy_modified':False,'production_database_modified':False,
              'external_alerts':'disabled','source_frames_saved':False,
              'limitations':['Eight original-test recordings were already consumed; this reuse is development evidence.',
                             'Adjacent identity comparisons exclude missed observations; read together with recall.',
                             'Common-pair checks condition on both branches matching the target twice.',
                             'Short sampled blocks do not measure official IDF1, MOTA, long-video tracking or anomaly accuracy.',
                             'Box overlap is context, not an accident label or collision trigger.']}
    write_json(run/'report.json',result)
    write_json(OUTPUT/'latest.json',result)
    print(json.dumps({'summary':summaries,'paired_identity':paired_summary},indent=2))
    return result


if __name__=='__main__':
    compare()

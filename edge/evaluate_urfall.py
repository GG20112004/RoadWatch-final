"""Fixed-checkpoint fall diagnostics on four predetermined publisher sequences."""
from collections import Counter
from datetime import datetime,timezone
import json
import statistics
from time import perf_counter
import zipfile

from edge.compare_teammate_cadence import DiagnosticHumanEngine, sampling_stride
from edge.evaluate_teammate_videos import model_hashes, CODE as HUMAN_CODE
from edge.live_monitor import LiveModels, TemporalWindow
from edge.prepare_detrac import write_json
from edge.prepare_urfall import MANIFEST, prepare, prepare_previews, image_entries, decode_image
from shared.evaluation import ROOT
from shared.incidents import sha256_file
from shared.teammate_evaluation import human_clip_prediction

OUTPUT = ROOT/'storage/teammate_evaluation/urfall.json'
POLICIES = ('current-3.2fps','script-default-stride3')
CODE = (*HUMAN_CODE,'edge/prepare_urfall.py','edge/evaluate_urfall.py',
        'edge/compare_teammate_cadence.py','third_party/teammate-hads/src/training/extract_poses.py')


def replay(clip,models,policy):
    times = clip['source_times_seconds']
    source_fps = 1/statistics.median(b-a for a,b in zip(times,times[1:]))
    stride = sampling_stride(source_fps,policy)
    window = TemporalWindow()
    window.teammate_enabled = True
    samples,candidates = [],[]
    gates,resets = Counter(),Counter()
    started = perf_counter()
    with zipfile.ZipFile(ROOT/clip['path']) as archive:
        entries = image_entries(archive,clip['sequence'])
        if len(entries) != clip['frame_count'] or len(times) != len(entries):
            raise ValueError('Prepared frame count changed.')
        for index,(number,entry) in enumerate(entries):
            # Decode every input to avoid a quiet decision on incomplete data.
            image = decode_image(archive,entry)
            if index%stride:
                continue
            timestamp = times[index]
            models.infer(image,window,timestamp)
            if window.human_failed:
                raise RuntimeError(window.human_report['status'])
            report = window.human_report
            gates.update(report['pose_gate_counts'])
            resets.update(report['history_reset_counts'])
            samples.append({'frame_number':number,'time_seconds':timestamp,'people':report['people'],
                            'status':report['status'],'pose_inference_ms':report['pose_inference_ms']})
            candidates.extend({key:c[key] for key in ('kind','track_id','start','end','model_score','class_scores')}
                              for c in window.human_candidates)
            del image
    people = [p for s in samples for p in s['people']]
    scored = [p for p in people if p.get('scores')]
    prediction = human_clip_prediction(samples,candidates,'fall')
    return {'id':clip['id'],'policy':policy,'source_group':clip['source_group'],
            'source_sha256':clip['source_sha256'],'split':'development', 'status':'complete',
            'fall_reference':clip['labels']['fall'],'fall_prediction':prediction,
            'positive_without_candidate':clip['labels']['fall'] and prediction is not True,
            'decoded_frames':len(entries),'sampled_frames':len(samples),'stride':stride,
            'source_fps_from_median_clock':source_fps,
            'sample_interval_seconds_range':[min(b['time_seconds']-a['time_seconds'] for a,b in zip(samples,samples[1:])),
                                             max(b['time_seconds']-a['time_seconds'] for a,b in zip(samples,samples[1:]))],
            'maximum_reliable_pose_run':max((p['frames'] for p in people),default=0),
            'scored_person_windows':len(scored),
            'maximum_class_scores':{kind:max((p['scores'][kind] for p in scored),default=None)
                                    for kind in ('normal','fighting','fall')},
            'highest_class_counts':dict(Counter(max(p['scores'],key=p['scores'].get) for p in scored)),
            'candidate_counts':{kind:sum(c['kind']==kind for c in candidates) for kind in ('fall','fight')},
            'pose_gate_counts':dict(gates),'history_reset_counts':dict(resets),
            'processing_seconds':perf_counter()-started,'samples':samples,'candidates':candidates}


def summarize(rows):
    # Unavailable predictions are never scored as correctly quiet negatives.
    return {'publisher_fall_sequences':sum(r['fall_reference'] for r in rows),
            'publisher_adl_sequences':sum(not r['fall_reference'] for r in rows),
            'fall_sequences_with_candidate':sum(r['fall_reference'] and r['fall_prediction'] is True for r in rows),
            'fall_sequences_without_candidate':sum(r['positive_without_candidate'] for r in rows),
            'adl_sequences_with_fall_candidate':sum(not r['fall_reference'] and r['fall_prediction'] is True for r in rows),
            'adl_sequences_with_usable_quiet_decision':sum(not r['fall_reference'] and r['fall_prediction'] is False for r in rows),
            'sequences_without_usable_decision':sum(r['fall_prediction'] is None for r in rows),
            'scored_person_windows':sum(r['scored_person_windows'] for r in rows)}


def evaluate():
    import torch
    torch.set_num_threads(2)
    manifest = prepare_previews(prepare())
    manifest_digest = sha256_file(MANIFEST)
    initial_models = model_hashes()
    initial_code = {name:sha256_file(ROOT/name) for name in CODE}
    print('Fixed final checkpoint; full-frame poses; no training or threshold changes.',flush=True)
    models = LiveModels()
    rows = []
    try:
        models.teammate = DiagnosticHumanEngine()
        for policy in POLICIES:
            for clip in manifest['clips']:
                print(f"Replaying {clip['id']} | {policy}",flush=True)
                row = replay(clip,models,policy)
                rows.append(row)
                print(json.dumps({key:row[key] for key in ('id','policy','maximum_reliable_pose_run',
                      'scored_person_windows','maximum_class_scores','fall_prediction','candidate_counts')}),flush=True)
    finally:
        if models.teammate:
            models.teammate.close()
    if sha256_file(MANIFEST) != manifest_digest or model_hashes() != initial_models:
        raise ValueError('URFD inputs or models changed during evaluation.')
    for name,digest in {**manifest['file_sha256'],**initial_code}.items():
        if sha256_file(ROOT/name) != digest:
            raise ValueError('Source or code changed during fall diagnostic.')
    summaries = {p:summarize([r for r in rows if r['policy']==p]) for p in POLICIES}
    result = {'test':'Four-sequence publisher-labelled fall development diagnostic; not road/street accuracy',
              'checked_at_utc':datetime.now(timezone.utc).isoformat(),
              'manifest_path':MANIFEST.relative_to(ROOT).as_posix(),'manifest_sha256':manifest_digest,
              'model_file_hashes':initial_models,'code_sha256':initial_code,
              'parameters':{'policies':list(POLICIES),'pose_window':30,'threshold':.8,'margin':.1,
                            'confirmation_windows':2,'tracking':'Unchanged default SceneTracker',
                            'pose_input':'Full-frame MoveNet; original lossless PNG pixels and publisher timestamps'},
              'clips':rows,'summary_by_policy':summaries,
              'decoded_frames':sum(r['decoded_frames'] for r in rows),
              'sampled_frames':sum(r['sampled_frames'] for r in rows),
              'training_performed':False,'live_models_modified':False,'camera_started':False,
              'production_database_modified':False,'browser_sound_played':False,'external_alerts':'disabled',
              'limitations':manifest['limitations']+[
                  'Short source clips cannot warm up 30 poses at the current target cadence; faster sampling remains offline.',
                  'Fall labels are publisher sequence categories; depth posture references do not establish exact RGB onset.',
                  'Fighting reference labels are unknown even if fighting is the highest model output.',
                  'Missing usable windows are unavailable; a fall without a candidate is an operational miss.',
                  'No model or live cadence was replaced. Scores are not calibrated incident probabilities.']}
    write_json(OUTPUT,result)
    print(json.dumps({'summary_by_policy':summaries,'report':str(OUTPUT)},indent=2),flush=True)
    return result


if __name__ == '__main__':
    evaluate()

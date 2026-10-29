"""Fresh pose inference and frozen-rule comparison on additional recordings."""
from datetime import datetime,timezone
import json

from edge.check_pose_falls import replay,POLICIES,CODE as POSE_CODE
from edge.compare_pose_falls import paired_replay,validate_pose_cache
from edge.evaluate_teammate_videos import model_hashes
from edge.live_monitor import LiveModels
from edge.prepare_additional_falls import MANIFEST,FREEZE,freeze_plan
from edge.prepare_detrac import write_json
from shared.evaluation import ROOT
from shared.incidents import sha256_file

OUTPUT = ROOT/'storage/teammate_evaluation/additional-falls.json'
CODE = (*POSE_CODE,'edge/check_additional_falls.py','edge/prepare_additional_falls.py',
        'edge/compare_pose_falls.py','shared/experimental_fall_rules.py')


def summarize(rows,branch):
    return {'fall_sequences':sum(r['fall_reference'] for r in rows),
            'daily_activity_sequences':sum(not r['fall_reference'] for r in rows),
            'falls_with_candidate':sum(r['fall_reference'] and bool(r['events'][branch]) for r in rows),
            'falls_without_candidate':sum(r['fall_reference'] and not r['events'][branch] for r in rows),
            'daily_activity_warnings':sum(not r['fall_reference'] and bool(r['events'][branch]) for r in rows),
            'samples_without_usable_pose':sum(r['no_usable_pose_samples'] for r in rows)}


def reference_coverage(row,clip):
    """Context only: depth frame references are not verified RGB onset labels."""
    lying={p['frame_number'] for p in clip['depth_posture_reference'] if p['depth_posture']==1}
    selected=[s for s in row['samples'] if s['frame_number'] in lying]
    return {'depth_lying_reference_samples':len(selected),
            'depth_lying_reference_samples_with_usable_pose':sum(any(p['usable_pose'] for p in s['people']) for s in selected),
            'scope':'Published depth-frame reference context; not independently verified RGB posture/onset annotation.'}


def check():
    import torch
    torch.set_num_threads(2)
    frozen=freeze_plan()
    manifest=json.loads(MANIFEST.read_text(encoding='utf-8'))
    initial_manifest=sha256_file(MANIFEST)
    initial_freeze=sha256_file(FREEZE)
    if manifest['frozen_plan_sha256']!=initial_freeze or manifest['plan']!=frozen['plan']:
        raise ValueError('Prepared inputs differ from the pre-inference selection.')
    for name,digest in manifest['file_sha256'].items():
        asset=(ROOT/name).resolve()
        if not asset.is_relative_to(MANIFEST.parent.resolve()) or sha256_file(asset)!=digest:
            raise ValueError('Additional source file differs or escapes its directory.')
    before=model_hashes()
    before['artifacts/models/road_pose_yolov8n.pt']=sha256_file(ROOT/'artifacts/models/road_pose_yolov8n.pt')
    code={p:sha256_file(ROOT/p) for p in CODE}
    version=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run=ROOT/'storage/teammate_evaluation/additional-falls'/version
    models=LiveModels()
    raw,rows=[],[]
    for policy in POLICIES:
        for clip in manifest['clips']:
            print('Frozen fall check: '+clip['id']+' | '+policy,flush=True)
            numeric=replay(clip,models,policy)
            validate_pose_cache(numeric,clip)
            height,width=clip['size_hw']
            row=paired_replay(numeric,(width,height))
            row['reference_coverage']=reference_coverage(numeric,clip)
            raw.append(numeric); rows.append(row)
            print(json.dumps({'id':row['id'],'rate':policy,'reference':row['fall_reference'],
                'baseline':row['events']['baseline'],'experiment':row['events']['torso_experiment']}),flush=True)
    for name,digest in {**before,**code,**manifest['file_sha256'],**frozen['rule_sha256']}.items():
        if sha256_file(ROOT/name)!=digest:
            raise ValueError('Frozen source/model/rule code changed during inference.')
    if sha256_file(MANIFEST)!=initial_manifest or sha256_file(FREEZE)!=initial_freeze:
        raise ValueError('Selection/manifest changed during inference.')
    cache=run/'numeric-poses.json'
    write_json(cache,{'clips':raw,'manifest_sha256':initial_manifest,'model_file_hashes':before,'code_sha256':code})
    result={'test':'Additional staged research sequences at frozen pose-rule settings; no tuning or training',
            'checked_at_utc':datetime.now(timezone.utc).isoformat(),
            'manifest_path':MANIFEST.relative_to(ROOT).as_posix(),'manifest_sha256':initial_manifest,
            'frozen_plan_path':FREEZE.relative_to(ROOT).as_posix(),'frozen_plan_sha256':initial_freeze,
            'model_file_hashes':before,'code_sha256':code,
            'numeric_cache_path':cache.relative_to(ROOT).as_posix(),'numeric_cache_sha256':sha256_file(cache),
            'clips':rows,'summary':{p:{branch:summarize([r for r in rows if r['policy']==p],branch)
                for branch in ('baseline','torso_experiment')} for p in POLICIES},
            'decoded_frames':sum(r['decoded_frames'] for r in raw),'sampled_frames':sum(r['sampled_frames'] for r in raw),
            'parameters':frozen['parameters'],'baseline_reproduced':True,
            'live_settings_modified':False,'checkpoint_modified':False,'training_performed':False,
            'camera_started':False,'production_database_modified':False,'external_alerts':'disabled',
            'limitations':['Different sequences from the same staged indoor research source; subject/training independence is unknown.',
                           'Two normal controls were chosen because publisher depth references include lying; visual review is separate.',
                           'Whole-sequence categories are references; no exact verified RGB fall-onset/latency claim.',
                           'A quiet rule with missing poses is not reliable normal classification.',
                           'The final CNN–LSTM classifier is unchanged and is not evaluated by this pose-rule-only check.',
                           'No road/street or calibrated risk/accuracy percentage is established.']}
    write_json(run/'report.json',result); write_json(OUTPUT,result)
    print(json.dumps({'summary':result['summary'],'report':str(OUTPUT)},indent=2),flush=True)
    return result


if __name__=='__main__':
    check()
